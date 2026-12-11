// ESG Partner – egyoldalas felület (vanilla JS, külső függőség nélkül)
"use strict";

const A = {
  sid: null, eredmeny: null, meta: null, metaIgeret: null, lepes: 1,
  valaszok: {}, nyers: {}, valaszHibak: {}, nyitott: new Set(),
  ful: "osszefoglalo", szuro: "mind", kereses: "",
  naplo: null, hozzajarulas: null, bench: null, navSzerver: undefined,
};
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ikon = (nev, osztaly = "") => `<svg class="ikon ${osztaly}" aria-hidden="true"><use href="#i-${nev}"/></svg>`;

// ---------------------------------------------------------------- segédek
function huSzam(x, d) {
  if (x === null || x === undefined) return "–";
  return new Intl.NumberFormat("hu-HU", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }).format(x);
}
function ertekSzoveg(m) {
  if (m.ertek === null || m.ertek === undefined) return "nincs adat";
  if (m.tipus === "logikai") return m.ertek ? "igen" : "nem";
  return huSzam(m.ertek, m.tizedes);
}
function hiba(uzenet) {
  const h = $("#hiba");
  if (!uzenet) { h.classList.add("hidden"); return; }
  h.innerHTML = `${ikon("hiba")}<span><b>Hiba:</b> ${esc(uzenet)}</span>`;
  h.classList.remove("hidden");
  h.scrollIntoView({ behavior: "smooth", block: "center" });
}
function tolt(be, szoveg) {
  $("#tolto").classList.toggle("hidden", !be);
  if (szoveg) $("#tolto-szoveg").textContent = szoveg;
}
async function api(url, opciok = {}, hiba413) {
  const r = await fetch(url, opciok);
  let adat = null;
  try { adat = await r.json(); } catch { /* nem JSON */ }
  if (!r.ok) {
    const e = new Error(adat?.hiba || (r.status === 413 && hiba413) || `A szerver hibát jelzett (${r.status}).`);
    if (adat?.mezok) e.mezok = adat.mezok;
    throw e;
  }
  return adat;
}
const postJson = (url, body) => api(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
function tarol(k, v) { try { v === null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch { /* privát mód */ } }
function olvas(k) { try { return localStorage.getItem(k); } catch { return null; } }
function toast(szoveg, hibas = false) {
  const el = document.createElement("div");
  el.className = `toast${hibas ? " toast-hiba" : ""}`;
  el.setAttribute("role", hibas ? "alert" : "status");
  el.textContent = szoveg;
  $("#toastok").append(el);
  setTimeout(() => { el.classList.add("ki"); setTimeout(() => el.remove(), 300); }, hibas ? 6000 : 2800);
}
function megerosit({ cim, szoveg, igen = "Igen", nem = "Mégse", veszely = false }) {
  const d = $("#megerosit");
  $("#megerosit-cim").textContent = cim;
  $("#megerosit-szoveg").textContent = szoveg;
  const g = $("#megerosit-igen"); g.textContent = igen; g.className = `gomb ${veszely ? "gomb-veszely" : "gomb-fo"}`;
  d.querySelector('button[value="nem"]').textContent = nem;
  d.returnValue = ""; d.showModal();
  return new Promise((ok) => d.addEventListener("close", () => ok(d.returnValue === "igen"), { once: true }));
}
const lapNyit = (d) => { if (!d.open) d.showModal(); };
const lapZar = (d) => { if (d.open) d.close(); };
function dialogusok() {
  document.querySelectorAll("dialog.lap").forEach((d) => {
    d.addEventListener("click", (e) => { if (e.target === d) lapZar(d); });
    d.querySelectorAll("[data-bezar]").forEach((b) => b.addEventListener("click", () => lapZar(d)));
  });
}
async function futtat(szoveg, fn) {
  hiba(null);
  try { tolt(true, szoveg); return await fn(); } catch (e) { hiba(e.message); return null; } finally { tolt(false); }
}
function postForm(url, mezok) {
  const fd = new FormData(); fd.append("sid", A.sid);
  for (const [k, v] of Object.entries(mezok)) fd.append(k, v);
  return api(url, { method: "POST", body: fd });
}
function ujraRajzol() { frissit(); if (A.lepes === 3) rajzolEllenorzes(); if (A.lepes === 4) rajzolLetoltes(); }
async function extraForm(url, mezok, szoveg, ok) {
  const r = await futtat(`${szoveg}…`, () => postForm(url, mezok));
  if (r) { A.eredmeny = r; ujraRajzol(); if (ok) toast(ok); }
  return r;
}
async function extraJson(url, body, szoveg, ok) {
  const r = await futtat(`${szoveg}…`, () => postJson(url, { sid: A.sid, ...body }));
  if (r) { A.eredmeny = r; ujraRajzol(); if (ok) toast(ok); }
  return r;
}
const fajlGomb = (felirat, acc, id) => `<label class="gomb gomb-masodlagos gomb-kicsi">${esc(felirat)}<input id="${id}" class="hidden" type="file" accept="${acc}"></label>`;
const mezoDb = (a) => (A.eredmeny?.mezok || []).filter((m) => m.allapot === a).length;
const atnezve = () => !!(A.sid && olvas(`esg_atnezve_${A.sid}`));
const letoltve = () => !!(A.sid && olvas(`esg_letoltve_${A.sid}`));
// 7. ötlet: a mintától eltérő mezők átnézése (a darabszámmal együtt tárolva: ha változik, újra jelez)
const elteresDb = () => (A.eredmeny?.referencia?.elteresek || []).length;
const elteresAtnezve = () => !!(A.sid && olvas(`esg_elteres_atnezve_${A.sid}`) === String(elteresDb()));
function elteresekEllenorzese() { ugras(3); fulValt("mutatok"); szuroBeallit("elteres"); $("#szurok").scrollIntoView({ behavior: "smooth", block: "center" }); }

const nyitottKerdesek = () => (A.eredmeny?.kerdesek || []).filter((k) => k.valasz === null || k.valasz === undefined);

// ---------------------------------------------------------------- AI-chip
function aiChip() {
  const ai = (A.eredmeny && A.eredmeny.ai) || (A.meta && A.meta.ai) || { szolgaltato: "nincs" };
  const beall = (A.eredmeny && A.eredmeny.ai_beallitas) || (A.meta && A.meta.ai) || {};
  const chip = $("#ai-chip");
  const nev = ai.nev || ai.modell || beall.modell || beall.host || "ismeretlen";
  let osztaly = "chip-zold", szoveg = "AI kikapcsolva – minden a gépen marad";
  if (ai.szolgaltato === "helyi") {
    osztaly = "chip-kek"; szoveg = `Helyi modell (${nev}) – az adatok nem hagyják el a gépet`;
  } else if (ai.szolgaltato === "kulso") {
    const szolg = [beall.host, ai.modell || beall.modell].filter(Boolean).join(", ") || nev;
    osztaly = "chip-piros"; szoveg = `Külső AI-szolgáltató: ${szolg} – a szkennelt dokumentum képe elhagyja a gépet`;
  }
  const hj = A.hozzajarulas || A.eredmeny?.ai_hozzajarulas;
  if (ai.szolgaltato === "kulso" && !hj) { osztaly = "chip-zold"; szoveg = "Külső AI csak az Ön engedélyével – most minden a gépen marad"; }
  if (A.eredmeny && ai.szolgaltato !== "nincs" && ai.hasznalt === false) szoveg += " (ennél a cégnél nem kellett)";
  chip.className = `chip ${osztaly}`;
  chip.dataset.rovid = osztaly === "chip-piros" ? "Külső AI" : osztaly === "chip-kek" ? "Helyi AI" : "Helyben";
  chip.setAttribute("aria-label", `${szoveg}. Adatvédelem`);
  chip.title = ai.leiras || "Hová kerülnek az adatok?";
  chip.textContent = szoveg;
}

// ---------------------------------------------------------------- lépések
function lepesElerheto(n) {
  if (n === 1) return true;
  return !!A.eredmeny;
}
// a bal oldali lépéslista egysoros állapotai
function lepesAllapotok() {
  const e = A.eredmeny;
  const nyitott = nyitottKerdesek().length;
  const jelzes = (e?.anomaliak || []).length;
  const allapot = {
    1: e ? `${(e.dokumentumok || []).length} dokumentum feldolgozva` : "Még nincs feltöltés",
    2: !e ? "Feltöltés után" : !(e.kerdesek || []).length ? "Nincs kérdés" : nyitott ? `${nyitott} nyitott kérdés` : "Mind megválaszolva",
    3: !e ? "Feldolgozás után" : jelzes ? `${jelzes} jelzés, 54 mutató` : "54 mutató, nincs jelzés",
    4: !e ? "Ellenőrzés után" : e.jovahagyas ? `Jóváhagyta: ${e.jovahagyas.nev}` : "Jóváhagyásra vár",
  };
  document.querySelectorAll("[data-allapot]").forEach((s) => { s.textContent = allapot[s.dataset.allapot]; });
}
function ugras(n) {
  if (!lepesElerheto(n)) return;
  A.lepes = n;
  hiba(null);
  for (let i = 1; i <= 4; i++) $(`#lepes-${i}`).classList.toggle("hidden", i !== n);
  document.querySelectorAll("#lepesek .lepes").forEach((b) => {
    const i = Number(b.dataset.lepes);
    b.classList.toggle("aktiv", i === n);
    b.classList.toggle("kesz", i < n && lepesElerheto(i + 1));
    b.disabled = !lepesElerheto(i);
    if (i === n) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
  });
  if (n === 2) rajzolKerdesek();
  if (n === 3) rajzolEllenorzes();
  if (n === 4) rajzolLetoltes();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

// ---------------------------------------------------------------- 1. feltöltés
const feltoltesTeendo = "Válasszon kevesebb fájlt vagy kisebb ZIP-csomagot.";

function feltoltesMeret(bajt) {
  const mib = 1024 * 1024;
  const pontos = `${huSzam(bajt)} bájt`;
  return bajt < mib ? pontos : `${huSzam(bajt / mib, bajt % mib ? 2 : 0)} MiB (${pontos})`;
}

async function bejarBejegyzes(entry, ut, ki) {
  if (entry.isFile) {
    await new Promise((ok) => entry.file((f) => { ki.push([f, ut + f.name]); ok(); }, ok));
  } else if (entry.isDirectory) {
    const olvaso = entry.createReader();
    let tetelek;
    do {
      tetelek = await new Promise((ok) => olvaso.readEntries(ok, () => ok([])));
      for (const e of tetelek) await bejarBejegyzes(e, ut + entry.name + "/", ki);
    } while (tetelek.length);
  }
}

async function feltolt(parok) {
  if (!parok.length) return hiba("Nem választott ki fájlt.");
  const meta = A.meta ?? await A.metaIgeret?.catch(() => null);
  hiba(null);
  const meret = parok.reduce((osszes, [f]) => osszes + f.size, 0);
  const hatar = meta?.feltoltes_max_bajt;
  const meretSzoveg = `A kiválasztott fájlok összmérete ${feltoltesMeret(meret)}.`;
  const hatarSzoveg = hatar ? ` Az alkalmazás feltöltési határa ${feltoltesMeret(hatar)}.` : "";
  if (hatar && meret > hatar) return hiba(`${meretSzoveg}${hatarSzoveg} ${feltoltesTeendo}`);
  const fd = new FormData();
  for (const [f, ut] of parok) { fd.append("files", f, f.name); fd.append("paths", ut); }
  const hiba413 = `A szerver elutasította a feltöltést a mérete miatt. ${meretSzoveg}${hatarSzoveg} ${feltoltesTeendo}`;
  await feltoltesKuldes(fd, `${parok.length} fájl feltöltése…`, false, hiba413);
}

// Feltöltés után a feldolgozás (OCR, számítás) csak megerősítésre indul; a mintacég gombja maga a megerősítés.
async function feltoltesKuldes(fd, szoveg, azonnal = false, hiba413) {
  try {
    tolt(true, szoveg);
    const r = await api("/api/ceg", { method: "POST", body: fd }, hiba413);
    A.sid = r.sid; tarol("esg_sid", r.sid);
    A.eredmeny = null; A.valaszok = {}; A.nyers = {}; A.valaszHibak = {}; A.nyitott.clear();
    A.ful = "osszefoglalo"; A.szuro = "mind"; A.kereses = ""; A.bench = null; A.hozzajarulas = null; A.naplo = null;
    frissit(); ugras(1);
    if (azonnal) { $("#feltoltott").classList.add("hidden"); tolt(false); await feldolgozasInditas(r.cegek.length === 1 ? r.cegek[0] : null); return; }
    rajzolMegerosites(r);
  } catch (e) { hiba(e.message); } finally { tolt(false); }
}

function rajzolMegerosites(r) {
  const cegek = r.cegek || [];
  const hol = (c) => (c.mappa === "." ? "a feltöltés gyökere" : c.mappa);
  let valaszto;
  if (cegek.length > 1) {
    valaszto = `<label class="halom-kicsi" style="display:block;margin-top:1rem">
        <span style="font-weight:600">${cegek.length} céget találtunk. Melyiket dolgozzuk fel?</span>
        <select id="ceg-valaszto" class="mezo" style="width:100%">
          <option value="">– Válasszon céget –</option>
          ${cegek.map((c, i) => `<option value="${i}">${esc(`${c.cegnev} – ${hol(c)} (${c.fajlok} fájl)`)}</option>`).join("")}</select></label>`;
  } else if (cegek.length === 1) {
    valaszto = `<dl class="cegkartya" style="box-shadow:none;margin-top:1rem;padding:.75rem 1rem;background:var(--felulet-2)">
        <dt>Cég</dt><dd>${esc(cegek[0].cegnev)}</dd>
        <dt>Mappa</dt><dd>${esc(hol(cegek[0]))}</dd></dl>`;
  } else {
    valaszto = `<div class="uzenet uzenet-figy" style="margin:1rem 0 0">${ikon("figy")}<span>${esc((r.figyelmeztetesek || [])[0] || "Nem találtunk cégadatokat, a feltöltés egészét dolgozzuk fel.")}</span></div>`;
  }
  const hely = $("#feltoltott");
  hely.classList.remove("hidden");
  hely.innerHTML = `<p class="megerosites-fej">${ikon("pipa")} ${r.osszes_fajl ?? r.fajlok.length} fájl megérkezett</p>
    ${valaszto}
    <div class="sor sor-ter" style="margin-top:1rem">
      <span class="halvany kicsi">A szövegfelismerés és a számítás cégenként egy-két percig is tarthat.</span>
      <button id="feldolgozas-gomb" type="button" class="gomb gomb-fo" ${cegek.length > 1 ? "disabled" : ""}>Feldolgozás indítása ${ikon("nyil")}</button>
    </div>`;
  const gomb = $("#feldolgozas-gomb");
  const sel = $("#ceg-valaszto");
  if (sel) sel.addEventListener("change", () => { gomb.disabled = sel.value === ""; });
  gomb.addEventListener("click", () => {
    if (sel && sel.value === "") return;
    feldolgozasInditas(sel ? cegek[Number(sel.value)] : cegek[0] || null);
  });
  hely.scrollIntoView({ behavior: "smooth", block: "center" });
}

async function feldolgozasInditas(ceg) {
  hiba(null);
  try {
    tolt(true, ceg ? `${ceg.cegnev} feldolgozása: dokumentumok olvasása, számítás…` : "Dokumentumok feldolgozása, számítás…");
    A.eredmeny = await postJson("/api/feldolgozas", ceg ? { sid: A.sid, ceg: ceg.mappa } : { sid: A.sid });
    $("#feltoltott").classList.add("hidden");
    frissit();
    ugras(nyitottKerdesek().length ? 2 : 3);
  } catch (e) { hiba(e.message); } finally { tolt(false); }
}

function feltoltesBeallit() {
  const dz = $("#dropzone");
  ["dragenter", "dragover"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("huzas"); }));
  dz.addEventListener("dragleave", () => dz.classList.remove("huzas"));
  dz.addEventListener("drop", async (e) => {
    e.preventDefault(); dz.classList.remove("huzas");
    const parok = [];
    const items = [...(e.dataTransfer.items || [])];
    const bejegyzesek = items.map((it) => it.webkitGetAsEntry && it.webkitGetAsEntry()).filter(Boolean);
    if (bejegyzesek.length) { for (const be of bejegyzesek) await bejarBejegyzes(be, "", parok); }
    else for (const f of e.dataTransfer.files) parok.push([f, f.name]);
    feltolt(parok);
  });
  $("#mappa-input").addEventListener("change", (e) => feltolt([...e.target.files].map((f) => [f, f.webkitRelativePath || f.name])));
  $("#fajl-input").addEventListener("change", (e) => feltolt([...e.target.files].map((f) => [f, f.name])));

}

// ---------------------------------------------------------------- 2. kérdések
// Számválasz ellenőrzése ugyanazzal a szabállyal, mint a szerveren (munkamenet.ertek_ertelmez).
function szamValasz(szoveg, tipus) {
  const s = String(szoveg ?? "").trim().replace(/[\s ]/g, "").replace(",", ".");
  if (s === "") return { ures: true };
  const pelda = tipus === "egesz" ? "12" : "12,5";
  if (!/^-?\d+(\.\d+)?$/.test(s)) return { hiba: `„${szoveg}” nem szám. Példa: ${pelda}` };
  const n = Number(s);
  if (n < 0) return { hiba: "Az érték nem lehet negatív." };
  if (tipus === "egesz" && !Number.isInteger(n)) return { hiba: "Ide egész számot írjon (pl. 0, 1, 2)." };
  return { ertek: n };
}
function valaszHibakFrissit() {
  const db = Object.keys(A.valaszHibak).length;
  const hely = $("#valasz-osszegzes");
  hely.classList.toggle("hidden", !db);
  $("#valasz-tipp").classList.toggle("hidden", !!db);
  hely.innerHTML = db ? `${ikon("hiba")}<span>${db} válasz javítandó – a megjelölt mezőket javítsa, utána továbbléphet.</span>` : "";
}
function kerdesHalado() {
  const kerdesek = A.eredmeny.kerdesek || [];
  const kesz = kerdesek.filter((k) => {
    const v = k.id in A.valaszok ? A.valaszok[k.id] : k.valasz;
    return v !== null && v !== undefined;
  }).length;
  $("#kerdes-halado").innerHTML = kerdesek.length ? `<p class="kicsi halvany" style="margin-bottom:.35rem;text-align:right">
      <b class="szam" style="color:var(--cim)">${kesz} / ${kerdesek.length}</b> megválaszolva</p>
    <div class="halado-sav"><span style="width:${(kesz / kerdesek.length) * 100}%"></span></div>` : "";
}

function rajzolKerdesek() {
  const kerdesek = A.eredmeny.kerdesek || [];
  const hely = $("#kerdesek");
  valaszHibakFrissit();
  kerdesHalado();
  if (!kerdesek.length) {
    hely.innerHTML = `<div class="ures">${ikon("pipa")} Minden adatot megtaláltunk a dokumentumokban, nincs kérdésünk.</div>`;
    return;
  }
  hely.innerHTML = kerdesek.map((k, i) => {
    const v = k.id in A.valaszok ? A.valaszok[k.id] : k.valasz;
    const hibaUz = A.valaszHibak[k.id];
    let bevitel;
    if (k.tipus === "igen_nem") {
      bevitel = `<div class="valaszto" role="group" aria-label="Válasz">
        <button type="button" data-k="${esc(k.id)}" data-v="igen" aria-pressed="${v === true}">Igen</button>
        <button type="button" data-k="${esc(k.id)}" data-v="nem" aria-pressed="${v === false}">Nem</button></div>`;
    } else {
      const beirt = k.id in A.nyers ? A.nyers[k.id] : (v ?? "");
      bevitel = `<div class="sor">
        <input type="text" inputmode="${k.tipus === "egesz" ? "numeric" : "decimal"}" data-szam="${esc(k.id)}" data-tipus="${esc(k.tipus)}" value="${esc(beirt)}"
          aria-label="${esc(k.kerdes)}" aria-describedby="valasz-hiba-${esc(k.id)}" ${hibaUz ? 'aria-invalid="true"' : ""}
          class="mezo szammezo ${hibaUz ? "mezo-hibas" : ""}" placeholder="pl. 0">
        <span class="halvany">${esc(k.mertekegyseg || "")}</span></div>`;
    }
    bevitel += `<p id="valasz-hiba-${esc(k.id)}" class="valasz-hiba ${hibaUz ? "" : "hidden"}">${ikon("hiba")}<span>${esc(hibaUz || "")}</span></p>`;
    const mezok = (k.mezok || []).map((id) => {
      const m = A.eredmeny.mezok.find((x) => x.id === id);
      return m ? `${esc(id)} ${esc(m.megnevezes)}` : esc(id);
    }).join(", ");
    const megvalaszolt = v !== null && v !== undefined;
    return `<div class="kerdes ${hibaUz ? "hibas" : megvalaszolt ? "megvalaszolt" : ""}">
      <span class="kerdes-szam" aria-hidden="true">${megvalaszolt && !hibaUz ? ikon("pipa") : i + 1}</span>
      <div>
        <p class="kerdes-szoveg">${esc(k.kerdes)}${fogalomJelek(k.kerdes)}</p>
        <div style="margin-top:.7rem">${bevitel}</div>
        <p class="kerdes-mezo">Mutató: ${mezok}</p>
      </div></div>`;
  }).join("");
  hely.querySelectorAll(".valaszto button").forEach((b) => b.addEventListener("click", () => {
    A.valaszok[b.dataset.k] = b.dataset.v === "igen";
    delete A.valaszHibak[b.dataset.k];
    rajzolKerdesek();
  }));
  hely.querySelectorAll("[data-szam]").forEach((inp) => inp.addEventListener("input", () => {
    const id = inp.dataset.szam;
    A.nyers[id] = inp.value;
    const e = szamValasz(inp.value, inp.dataset.tipus);
    if (e.ertek !== undefined) A.valaszok[id] = e.ertek; else delete A.valaszok[id];
    kerdesHalado();
    // a már megjelölt hiba gépelés közben eltűnik, ha a beírás jó lett
    if (A.valaszHibak[id] && !e.hiba) {
      delete A.valaszHibak[id];
      inp.classList.remove("mezo-hibas");
      inp.removeAttribute("aria-invalid");
      inp.closest(".kerdes").classList.remove("hibas");
      $(`#valasz-hiba-${id}`).classList.add("hidden");
      valaszHibakFrissit();
    }
  }));
}

function valaszHibakMutat(hibak) {
  A.valaszHibak = hibak;
  rajzolKerdesek();
  const elso = document.querySelector('#kerdesek [aria-invalid="true"]') || $(`#valasz-hiba-${Object.keys(hibak)[0]}`);
  if (elso) { elso.scrollIntoView({ behavior: "smooth", block: "center" }); if (elso.focus) elso.focus({ preventScroll: true }); }
}

async function valaszokKuld() {
  hiba(null);
  const kerdesek = A.eredmeny.kerdesek || [];
  // a számmezőket beküldéskor is ellenőrizzük; hibás beírásnál nem indul újraszámolás
  const hibak = {};
  document.querySelectorAll("#kerdesek [data-szam]").forEach((inp) => {
    const id = inp.dataset.szam;
    A.nyers[id] = inp.value;
    const e = szamValasz(inp.value, inp.dataset.tipus);
    if (e.hiba) { hibak[id] = e.hiba; delete A.valaszok[id]; } else if (e.ertek !== undefined) A.valaszok[id] = e.ertek;
    else delete A.valaszok[id];
  });
  if (Object.keys(hibak).length) return valaszHibakMutat(hibak);
  A.valaszHibak = {}; valaszHibakFrissit();
  const hianyzo = kerdesek.filter((k) => !(k.id in A.valaszok) && (k.valasz === null || k.valasz === undefined));
  if (hianyzo.length && !(await megerosit({ cim: `Még ${hianyzo.length} kérdés maradt`, szoveg: "Ezek a mezők üresen maradnak. Később is pótolhatja őket.", igen: "Továbblépek", nem: "Inkább válaszolok" }))) return;
  try {
    tolt(true, "Válaszok mentése, újraszámolás…");
    A.eredmeny = await postJson("/api/valaszok", { sid: A.sid, valaszok: A.valaszok });
    A.nyers = {};
    frissit(); ugras(3);
  } catch (e) {
    if (e.mezok) valaszHibakMutat(e.mezok);  // a szerver is ellenőriz – a hiba a mezőnél jelenik meg
    hiba(e.message);
  } finally { tolt(false); }
}

// ---------------------------------------------------------------- 3. ellenőrzés
function fogalomJelek(szoveg) {
  const f = (A.meta && A.meta.fogalmak) || {};
  return Object.keys(f).filter((k) => szoveg && szoveg.includes(k))
    .map((k) => `<span class="fogalom" title="${esc(k)}: ${esc(f[k])}" tabindex="0" aria-label="${esc(k)}: ${esc(f[k])}">?</span>`).join("");
}
const ALLAPOT = {
  ok: ["allapot-ok", "Rendben"],
  figyelmeztetes: ["allapot-figyelmeztetes", "Ellenőrizze"],
  kerdes: ["allapot-kerdes", "Hiányzik"],
  kezi: ["allapot-kezi", "Kézzel módosítva"],
};
const SZUROK = [
  ["mind", "Mind"], ["figyelmeztetes", "Ellenőrizendő"], ["kerdes", "Hiányzik"], ["kezi", "Kézzel módosítva"], ["elteres", "Eltér a mintától"],
];

// A fejlesztési referencia (mintaérték) csak megjelenik, az adatokba nem kerül át.
function elteresek() {
  return new Map(((A.eredmeny && A.eredmeny.referencia && A.eredmeny.referencia.elteresek) || []).map((x) => [x.id, x]));
}
function mintaSzoveg(m, ertek) {
  const v = ertekSzoveg({ ...m, ertek });
  return m.tipus === "logikai" || ertek === null || ertek === undefined ? v : `${v} ${m.mertekegyseg || ""}`.trim();
}
function kerdesbolJon(id) {
  return (A.eredmeny.kerdesek || []).some((k) => (k.mezok || [k.id]).includes(id));
}
const normal = (s) => String(s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");

function fulValt(ful) {
  A.ful = ful;
  document.querySelectorAll("[data-ful]").forEach((b) => {
    const be = b.dataset.ful === ful;
    b.setAttribute("aria-selected", String(be));
    b.tabIndex = be ? 0 : -1;
    $(`#ful-${b.dataset.ful}`).classList.toggle("hidden", !be);
  });
}
function szuroBeallit(szuro) {
  A.szuro = szuro;
  rajzolSzurok();
  rajzolMutatok();
}

function rajzolReferencia() {
  const ref = A.eredmeny.referencia;
  const jelzes = A.eredmeny.referencia_hiba;
  const hely = $("#referencia");
  hely.classList.toggle("hidden", !ref && !jelzes);
  if (!ref) {
    if (A.szuro === "elteres") A.szuro = "mind";
    hely.innerHTML = jelzes ? `<div class="sor" role="status" style="align-items:flex-start;flex-wrap:nowrap">
      <span style="color:var(--figy)">${ikon("figy")}</span>
      <div><p style="font-weight:650">Összevetés a mintával nem végezhető el</p>
      <p class="kicsi" style="margin-top:.2rem">${esc(jelzes.hiba)}</p>
      <p class="kicsi halvany">Ellenőrizze a <code>fejlesztesi_referencia</code> mappában a(z) ${esc(jelzes.fajl)} fájlt, majd javítás után dolgozza fel újra a céget.</p></div>
    </div>` : "";
    return;
  }
  const db = ref.elteresek.length;
  if (!db && A.szuro === "elteres") A.szuro = "mind";
  hely.innerHTML = `<div class="sor sor-ter">
      <div>
        <p style="font-weight:650">Összevetés a mintával: <span class="szam">${ref.egyezik} / ${ref.osszes}</span> mező egyezik · <span class="szam">${esc(huSzam(ref.pont, 2))} / 30</span> pont</p>
        <p class="kicsi halvany">Fejlesztési referencia: ${esc(ref.fajl)}. A mintaértéket csak összehasonlításra mutatjuk, az adatokba nem kerül át.</p>
      </div>
      ${db ? `<button type="button" id="elteresek-mutat" class="gomb gomb-masodlagos gomb-kicsi">${db} eltérő mező megtekintése</button>`
           : `<span class="allapot allapot-ok">${ikon("pipa")} Minden mező egyezik a mintával</span>`}
    </div>`;
  const gomb = $("#elteresek-mutat");
  if (gomb) gomb.addEventListener("click", () => { fulValt("mutatok"); szuroBeallit("elteres"); });
}

// „Mit jelent ez nekem?” – szabályalapú, közérthető összefoglaló (app/osszefoglalo.py)
const MJ_OSZTALY = { fo: "mj-fo", figyel: "mj-figyel", tipp: "mj-tipp", jo: "mj-jo", info: "" };
function mitJelentHtml(o) {
  if (!o || !(o.pontok || []).length) return "";
  return `<div class="kartya">
    <div class="kartya-fej"><h3 class="szakaszcim">${esc(o.cim)}</h3></div>
    <div class="kartya-test">
      <div class="mj-racs">${o.pontok.map((p) => `<div class="mj-pont ${MJ_OSZTALY[p.tipus] ?? ""}">
          <h4>${esc(p.cim)}</h4>
          <p>${esc(p.szoveg)}</p>
          ${(p.mezok || []).length ? `<p class="nagyon-kicsi halvany" style="margin-top:.45rem">Alapja: ${p.mezok.map(esc).join(", ")}</p>` : ""}
        </div>`).join("")}</div>
      <p class="nagyon-kicsi halvany" style="margin-top:.85rem">${esc(o.megjegyzes)}</p>
    </div></div>`;
}

// Ágazati benchmark – élő Eurostat-adat, jelzőlámpával (app/benchmark.py)
const LAMPA = { zold: ["bm-zold", "Átlag alatt"], sarga: ["bm-sarga", "Átlag körül"], piros: ["bm-piros", "Átlag felett"] };
function lampaHtml(aktiv) {
  return `<div class="lampa" role="img" aria-label="${esc(LAMPA[aktiv][1])}">${["piros", "sarga", "zold"].map((s) =>
    `<span class="${s === aktiv ? "be-" + s : ""}"></span>`).join("")}</div>`;
}
function savHtml(m) {
  // 0 … 2× ágazati átlag skála; a függőleges vonal az átlag
  const poz = Math.min(m.arany / 2, 1) * 100;
  return `<div class="skala"><span class="skala-atlag" title="ágazati átlag"></span><span class="skala-ceg" style="left:${poz}%" title="a cég"></span></div>
    <div class="skala-cimkek"><span>0</span><span>ágazati átlag</span><span>2× átlag</span></div>`;
}
function benchmarkHtml(b) {
  return `<div class="kartya">
    <div class="kartya-fej"><div><h3 class="szakaszcim">Hogyan áll az ágazatához képest?</h3>
      <p class="kicsi halvany">Ágazat: <b>${esc(b.agazat.kod)}</b> – ${esc(b.agazat.nev)} · fő tevékenység: ${esc(b.agazat.teaor)}</p></div></div>
    <div class="kartya-test">
      <div class="racs-2">${b.mutatok.map((m) => `
        <div class="bm-mutato">
          ${lampaHtml(m.lampa)}
          <div>
            <p style="font-weight:600">${esc(m.nev)}</p>
            <p class="bm-ertekeles ${LAMPA[m.lampa][0]}">${esc(LAMPA[m.lampa][1])}</p>
            <p class="kicsi" style="margin-top:.2rem">${esc(m.szoveg)}</p>
            ${savHtml(m)}
            <p class="nagyon-kicsi halvany" style="margin-top:.5rem">Forrás: ${esc(m.forras)}</p>
          </div>
        </div>`).join("")}</div>
      <p class="nagyon-kicsi halvany" style="margin-top:.85rem">${esc(b.megjegyzes)}</p>
    </div></div>`;
}
async function benchmarkBetolt() {
  const hely = $("#benchmark");
  if (!A.sid) { hely.innerHTML = ""; return; }
  // újra kell kérni, ha a kézi javítás a kibocsátást vagy a létszámot érinti
  const kulcs = A.sid + "|" + (A.eredmeny.mezok || []).filter((m) => m.id === "G01" || m.id === "M01").map((m) => m.ertek).join("|");
  if (A.bench && A.bench.kulcs === kulcs) { hely.innerHTML = A.bench.html; return; }
  hely.innerHTML = `<div class="kartya kartya-test halvany kicsi">Ágazati összevetés lekérése az Eurostattól…</div>`;
  const sid = A.sid;
  let html;
  try {
    html = benchmarkHtml(await api(`/api/benchmark?sid=${encodeURIComponent(sid)}`));
  } catch (e) {
    html = `<div class="uzenet uzenet-info" style="margin:0">${ikon("info")}<span>Ágazati összevetés most nem érhető el: ${esc(e.message)}</span></div>`;
  }
  if (A.sid !== sid) return;
  A.bench = { kulcs, html };
  hely.innerHTML = html;
}

function rajzolEllenorzes() {
  const e = A.eredmeny;
  const mezok = e.mezok || [];
  const an = e.anomaliak || [];
  rajzolReferencia();
  const db = (a) => mezok.filter((m) => m.allapot === a).length;
  const csempek = [
    ["csempe-ok", db("ok"), "érték rendben", "mind"],
    ["csempe-figy", db("figyelmeztetes"), "ellenőrizendő", "figyelmeztetes"],
    ["csempe-hiany", db("kerdes"), "hiányzik", "kerdes"],
    ["csempe-kezi", db("kezi"), "kézzel módosítva", "kezi"],
  ].filter(([, n], i) => i === 0 || n);
  $("#osszegzes").innerHTML = csempek.map(([o, n, nev, sz]) =>
    `<button type="button" class="csempe ${o}" data-csempe="${sz}">
      <div class="csempe-szam">${n}</div><div class="csempe-nev">${nev}</div></button>`).join("")
    + `<button type="button" class="csempe csempe-jelzes" data-csempe-ful="jelzesek">
      <div class="csempe-szam">${an.length}</div><div class="csempe-nev">jelzés a dokumentumokban</div></button>`;
  $("#osszegzes").querySelectorAll("[data-csempe]").forEach((b) => b.addEventListener("click", () => { fulValt("mutatok"); szuroBeallit(b.dataset.csempe); }));
  $("#osszegzes").querySelectorAll("[data-csempe-ful]").forEach((b) => b.addEventListener("click", () => fulValt(b.dataset.csempeFul)));

  $("#db-jelzesek").textContent = an.length;
  $("#db-mutatok").textContent = mezok.length;
  $("#db-dokumentumok").textContent = (e.dokumentumok || []).length;
  $("#db-javaslatok").textContent = (e.javaslatok || []).length;
  rajzolTeendok();
  rajzolAtnezes();
  rajzolFejlesztes();
  rajzolNav();

  $("#mit-jelent").innerHTML = mitJelentHtml(e.osszefoglalo);
  benchmarkBetolt();
  rajzolJelzesek();
  rajzolSzurok();
  rajzolMutatok();
  rajzolDokumentumok();
  fulValt(A.ful);
}

// Teendők: mindig megmondja, mi van még hátra, és egy kattintással odavisz
function teendok() {
  const e = A.eredmeny; if (!e) return [];
  const an = e.anomaliak || [], t = [];
  (e.feltoltes_figyelmeztetesek || []).forEach((f) => t.push({ szin: "hiba", cim: "Hiányos feltöltés", al: f, akcio: () => ugras(1) }));
  const ny = nyitottKerdesek().length;
  if (ny) t.push({ szin: "hiba", cim: `${ny} kérdés vár válaszra`, al: "A dokumentumokból nem derült ki – néhány másodperc kérdésenként", akcio: () => ugras(2) });
  if (an.length && !atnezve()) t.push({ szin: "figy", cim: `${an.length} jelzés a dokumentumokban`, al: an[0].leiras, akcio: () => { ugras(3); fulValt("jelzesek"); } });
  if (elteresDb() && !elteresAtnezve()) t.push({ szin: "elt", cim: `${elteresDb()} mező eltér a mintától`, al: "Nézze meg letöltés előtt – a beadandó JSON-ba a számolt érték kerül", akcio: elteresekEllenorzese });
  if (!e.jovahagyas) t.push({ szin: "semleges", cim: "Jóváhagyás", al: "A nevével igazolja, hogy átnézte a számokat", akcio: () => { ugras(4); setTimeout(() => { const n = $("#j-nev"); if (n) n.focus(); }, 300); } });
  else if (!letoltve()) t.push({ szin: "semleges", cim: "Jelentés letöltése", al: "PDF, kérdőív, gépi formátumok", akcio: () => ugras(4) });
  return t;
}
function rajzolTeendok() {
  const t = teendok(), hely = $("#teendok");
  hely.innerHTML = t.length ? `<div class="kartya teendok"><div class="kartya-fej"><h3 class="szakaszcim">Teendők</h3><span class="halvany nagyon-kicsi">${t.length} tétel</span></div>
    <ul>${t.map((x, i) => `<li><button type="button" class="teendo" data-t="${i}"><span class="teendo-pont tp-${x.szin}" aria-hidden="true"></span>
      <span><b>${esc(x.cim)}</b><br><span class="halvany kicsi">${esc(x.al)}</span></span>${ikon("nyil")}</button></li>`).join("")}</ul></div>` : "";
  hely.querySelectorAll("[data-t]").forEach((b) => b.addEventListener("click", () => t[Number(b.dataset.t)].akcio()));
}
function rajzolAtnezes() {
  const an = A.eredmeny.anomaliak || [], hely = $("#atnezes");
  if (!an.length) { hely.innerHTML = ""; return; }
  hely.innerHTML = `<div class="sor sor-ter atnezes-sav">${atnezve()
    ? `<span class="allapot allapot-ok">${ikon("pipa")} A jelzéseket átnézte</span><button type="button" class="gomb-szoveg kicsi" id="atnezes-vissza">Visszavonás</button>`
    : `<span class="halvany kicsi">Nézze át a jelzéseket, majd jelölje meg – a teendők közül is lekerül.</span><button type="button" class="gomb gomb-masodlagos gomb-kicsi" id="atneztem">${ikon("pipa")} Átnéztem</button>`}</div>`;
  const a = $("#atneztem"); if (a) a.addEventListener("click", () => { tarol(`esg_atnezve_${A.sid}`, "1"); rajzolEllenorzes(); lepesAllapotok(); toast("A jelzéseket átnézettnek jelölte."); });
  const v = $("#atnezes-vissza"); if (v) v.addEventListener("click", () => { tarol(`esg_atnezve_${A.sid}`, null); rajzolEllenorzes(); });
}

// Javaslatok, előző év, célok (esg/javaslatok.py, esg/elozo_ev.py)
const CEL = [["G03", "Összes kibocsátás"], ["G01", "Közvetlen kibocsátás (Scope 1)"], ["G02", "Vásárolt energia kibocsátása (Scope 2)"], ["E08", "Teljes energia"], ["E01", "Villamos energia"], ["V01", "Víz"], ["H01", "Hulladék"]];
function rajzolFejlesztes() {
  const e = A.eredmeny, js = e.javaslatok || [], ev = e.elozo_ev, celok = e.celok || [];
  const valt = (s) => s.valtozas_szazalek == null ? "–" : `${s.valtozas_szazalek > 0 ? "+" : ""}${huSzam(s.valtozas_szazalek, 1)} %`;
  $("#ful-fejlesztes").innerHTML = `
    <div class="kartya">
      <div class="kartya-fej"><h3 class="szakaszcim">Így csökkenthetik a kibocsátást</h3><span class="halvany nagyon-kicsi">becslés · a részletekért kattintson</span></div>
      ${js.length ? `<ul>${js.map((j, i) => `<li><button type="button" class="teendo" data-jav="${i}"><span class="teendo-pont tp-ok" aria-hidden="true"></span>
        <span><b>${esc(j.cim)}</b><br><span class="halvany kicsi">${esc(j.tamogatas ? "Támogatás: " + j.tamogatas : j.magyarazat)}</span></span>
        <span class="megtakaritas">${esc(j.becsult_megtakaritas_szoveg)}</span>${ikon("nyil")}</button></li>`).join("")}</ul>`
        : `<div class="ures">Ehhez a céghez most nincs javaslatunk.</div>`}
    </div>
    <div class="halom">
      <div class="kartya">
        <div class="kartya-fej"><h3 class="szakaszcim">Évről évre</h3></div>
        <div class="kartya-test">
          ${ev ? `<div style="overflow-x:auto"><table class="tabla" style="table-layout:auto"><thead><tr><th>Mutató</th><th class="jobbra">${esc(ev.ev || "Előző")}</th><th class="jobbra">2025</th><th class="jobbra">Változás</th></tr></thead><tbody>
            ${(ev.sorok || []).map((s) => `<tr><td>${esc(s.megnevezes)}</td><td class="jobbra szam">${s.elozo == null ? "–" : huSzam(s.elozo, 1)}</td><td class="jobbra szam">${s.ertek == null ? "–" : huSzam(s.ertek, 1)}</td>
              <td class="jobbra szam ${s.jo_irany === true ? "szoveg-ok" : s.jo_irany === false ? "szoveg-hiba" : ""}">${valt(s)}</td></tr>`).join("")}</tbody></table></div>
            ${ev.megjegyzes ? `<p class="kicsi halvany" style="margin-top:.6rem">${esc(ev.megjegyzes)}</p>` : ""}`
            : `<p class="halvany kicsi">Töltse fel a tavalyi MKIK-ESG-2026 JSON-t, és mutatónként összevetjük az idei értékekkel.</p>`}
          <div class="sor" style="margin-top:.9rem">${fajlGomb("Tavalyi JSON feltöltése", ".json", "x-elozo")}<button type="button" class="gomb gomb-masodlagos gomb-kicsi" id="x-demo">Kitalált tavalyi év</button></div>
        </div>
      </div>
      <div class="kartya">
        <div class="kartya-fej"><h3 class="szakaszcim">Célok</h3><span class="halvany nagyon-kicsi">a PDF-jelentésbe is bekerülnek</span></div>
        <div class="kartya-test">
          ${celok.length ? `<ul class="pipalista">${celok.map((c) => `<li>${ikon("pipa")}<span>${esc(c.szoveg)}</span></li>`).join("")}</ul>` : `<p class="halvany kicsi">Még nincs cél.</p>`}
          <div class="cel-urlap">
            <label><span class="nagyon-kicsi halvany">Mutató</span><select id="x-cel-mezo" class="mezo">${CEL.map(([k, n]) => `<option value="${k}">${esc(n)}</option>`).join("")}</select></label>
            <label><span class="nagyon-kicsi halvany">Változás (%)</span><input id="x-cel-pct" class="mezo" value="-10" inputmode="decimal"></label>
            <label><span class="nagyon-kicsi halvany">Céldátum (év)</span><input id="x-cel-ev" class="mezo" value="2027" inputmode="numeric"></label>
          </div>
          <div class="sor" style="margin-top:.75rem"><button type="button" class="gomb gomb-masodlagos gomb-kicsi" id="x-cel">Cél hozzáadása</button>${celok.length ? `<button type="button" class="gomb-szoveg kicsi" id="x-cel-torol">Célok törlése</button>` : ""}</div>
        </div>
      </div>
    </div>`;
  document.querySelectorAll("[data-jav]").forEach((b) => b.addEventListener("click", () => javaslatLap(js[Number(b.dataset.jav)])));
  const f1 = $("#x-elozo"); f1.addEventListener("change", () => f1.files[0] && extraForm("/api/elozo_ev", { file: f1.files[0] }, "Tavalyi adatok beolvasása", "Tavalyi év betöltve."));
  $("#x-demo").addEventListener("click", () => extraForm("/api/elozo_ev", { demo: "1" }, "Kitalált tavalyi év betöltése", "Betöltve a kitalált tavalyi év."));
  $("#x-cel").addEventListener("click", () => {
    const uj = { mezo: $("#x-cel-mezo").value, valtozas_szazalek: $("#x-cel-pct").value, bazis_ev: 2025, cel_ev: $("#x-cel-ev").value };
    extraJson("/api/celok", { celok: [...celok.map((c) => ({ mezo: c.mezo, valtozas_szazalek: c.valtozas_szazalek, bazis_ev: c.bazis_ev, cel_ev: c.cel_ev })), uj] }, "Cél mentése", "Cél hozzáadva.");
  });
  const ct = $("#x-cel-torol"); if (ct) ct.addEventListener("click", () => extraJson("/api/celok", { celok: [] }, "Célok törlése", "Célok törölve."));
}
function javaslatLap(j) {
  $("#reszlet-felcim").textContent = "Javaslat";
  $("#reszlet-cim").textContent = j.cim;
  $("#reszlet-tartalom").innerHTML = `<p class="ertek-nagy szoveg-ok">${esc(j.becsult_megtakaritas_szoveg)}</p><p style="margin-top:.75rem">${esc(j.magyarazat)}</p>
    ${j.tamogatas ? `<h4 class="lap-alcim">Kapcsolódó támogatás</h4><p>${esc(j.tamogatas)}</p><p class="kicsi halvany" style="margin-top:.3rem">${esc(A.eredmeny.tamogatas_figyelmeztetes || "")}</p>` : ""}
    <h4 class="lap-alcim">Hogyan becsültük</h4><p class="keplet">${esc(j.keplet)}</p>
    ${(j.feltetelezesek || []).length ? `<h4 class="lap-alcim">Feltételezések</h4><ul class="pontlista">${j.feltetelezesek.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>` : ""}`;
  lapNyit($("#reszlet"));
}

// NAV Online Számla: XML-export feltöltése vagy élő lekérdezés (esg/nav.py)
function rajzolNav() {
  const n = A.eredmeny.nav_import;
  $("#nav-import").innerHTML = `<div class="kartya">
    <div class="kartya-fej"><h3 class="szakaszcim">NAV Online Számla</h3>${n ? `<span class="allapot allapot-ok">${ikon("pipa")} ${n.elo ? `${esc(n.szamlak)} számla, ` : ""}${esc(n.energia_tetelek)} energiatétel beolvasva</span>` : ""}</div>
    <div class="kartya-test halom">
      <div><p class="kicsi">Ha letölti a NAV-ból a számlák XML-exportját, az energiaszámlákat hozzáadjuk. Amit PDF-ben is feltöltött, azt nem számoljuk kétszer.</p>
        <div class="sor" style="margin-top:.6rem">${fajlGomb("NAV XML feltöltése", ".xml", "x-nav")}</div></div>
      <div><h4 class="lap-alcim" style="margin-top:0">Élő lekérdezés a NAV-ból</h4>
        <p class="kicsi halvany">A cég NAV technikai felhasználójával közvetlenül lekérjük a számlákat (csak olvasás, a belépési adatokat nem mentjük).</p>
        <div class="cel-urlap" style="margin-top:.6rem">
          <label><span class="nagyon-kicsi halvany">Irány</span><select id="x-nav-irany" class="mezo"><option value="INBOUND">Bejövő számlák</option><option value="INBOUND,OUTBOUND">Bejövő és kimenő</option><option value="OUTBOUND">Kimenő számlák</option></select></label>
          <label><span class="nagyon-kicsi halvany">Ettől</span><input id="x-nav-tol" class="mezo" type="date" value="2025-01-01"></label>
          <label><span class="nagyon-kicsi halvany">Eddig</span><input id="x-nav-ig" class="mezo" type="date" value="2025-12-31"></label>
        </div>
        <details id="x-nav-belepes" class="lenyilo"${A.navSzerver ? "" : " open"}><summary>Technikai felhasználó${A.navSzerver ? " (a szerveren beállítva)" : ""}</summary>
          <div class="cel-urlap" style="margin-top:.6rem">
            <label><span class="nagyon-kicsi halvany">Login</span><input id="x-nav-login" class="mezo" autocomplete="off"></label>
            <label><span class="nagyon-kicsi halvany">Jelszó</span><input id="x-nav-jelszo" class="mezo" type="password" autocomplete="new-password"></label>
            <label><span class="nagyon-kicsi halvany">XML aláírókulcs</span><input id="x-nav-kulcs" class="mezo" type="password" autocomplete="off"></label>
            <label><span class="nagyon-kicsi halvany">Adószám (8 jegy)</span><input id="x-nav-adoszam" class="mezo" inputmode="numeric"></label>
            <label><span class="nagyon-kicsi halvany">Környezet</span><select id="x-nav-env" class="mezo"><option value="prod">Éles NAV</option><option value="test">NAV teszt</option><option value="mock">Demó NAV (fiktív számlák)</option></select></label>
          </div></details>
        <div class="sor" style="margin-top:.75rem"><button type="button" class="gomb gomb-masodlagos gomb-kicsi" id="x-nav-lekeres">Lekérés a NAV-ból</button><button type="button" class="gomb-szoveg kicsi" id="x-nav-demo">Kipróbálás demó NAV-fiókkal</button></div></div>
    </div></div>`;
  const nf = $("#x-nav"); nf.addEventListener("change", () => nf.files[0] && extraForm("/api/nav", { file: nf.files[0] }, "NAV-számlák beolvasása", "NAV-számlák beolvasva."));
  if (A.navSzerver === undefined) api("/api/nav/beallitas").then((r) => { A.navSzerver = !!(r && r.beallitva); const d = $("#x-nav-belepes"); if (d && A.navSzerver) d.open = false; }).catch(() => { A.navSzerver = false; });
  $("#x-nav-lekeres").addEventListener("click", () => {
    const m = { tol: $("#x-nav-tol").value, ig: $("#x-nav-ig").value, irany: $("#x-nav-irany").value };
    const login = $("#x-nav-login").value.trim();
    if (login) Object.assign(m, { login, password: $("#x-nav-jelszo").value, sign_key: $("#x-nav-kulcs").value, tax_number: $("#x-nav-adoszam").value, env: $("#x-nav-env").value });
    extraForm("/api/nav/lekeres", m, "Számlák lekérése a NAV-ból", "NAV-számlák beolvasva.");
  });
  $("#x-nav-demo").addEventListener("click", () => extraForm("/api/nav/lekeres", { tol: $("#x-nav-tol").value, ig: $("#x-nav-ig").value, irany: "INBOUND,OUTBOUND", env: "mock" }, "Számlák lekérése a demó NAV-ból", "Demó NAV-számlák beolvasva."));
}

function rajzolJelzesek() {
  const mezok = A.eredmeny.mezok || [];
  const an = A.eredmeny.anomaliak || [];
  // több érintett dokumentum (pl. ütköző Excel-táblák) soronként, egyébként egy sor
  const dokumentumSorok = (s) => {
    const sorok = String(s || "").split("; ").map((x) => x.trim()).filter(Boolean);
    if (!sorok.length) return "";
    if (sorok.length === 1) return `<div class="jelzes-dok">Dokumentum: ${esc(sorok[0])}</div>`;
    return `<div class="jelzes-dok"><ul>${sorok.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>`;
  };
  const nev = (id) => (mezok.find((m) => m.id === id) || {}).megnevezes || "";
  $("#anomaliak").innerHTML = an.length ? an.map((a, i) =>
    `<div id="jelzes-${i}" class="kartya kartya-test jelzes">
      <p class="jelzes-cim">${ikon("figy")}<span>${esc(a.leiras)}</span></p>
      ${dokumentumSorok(a.dokumentum)}
      ${(a.mezok || []).length
        ? `<div class="jelzes-mutatok"><span class="halvany">Érintett mutató:</span>${a.mezok.map((id) =>
            `<button type="button" data-mutat="${esc(id)}" class="gomb gomb-masodlagos gomb-kicsi" title="A mutató megnyitása a forrásokkal">${esc(id)} ${esc(nev(id))} ${ikon("nyil")}</button>`).join("")}</div>`
        : `<p class="jelzes-dok">Ehhez a jelzéshez nem tartozik egyértelműen egy mutató. Nézze át a megnevezett dokumentumot vagy adatot.</p>`}
      <p class="jelzes-dok kod">Kód: ${esc(a.kod)}</p></div>`).join("")
    : `<div class="kartya ures">${ikon("pipa")} Nem találtunk szokatlan tételt a dokumentumokban.</div>`;
  $("#anomaliak").querySelectorAll("[data-mutat]").forEach((b) => b.addEventListener("click", () => mutatMegnyit(b.dataset.mutat)));
}

function szurtMezok() {
  const elteres = elteresek();
  const q = normal(A.kereses.trim());
  return (A.eredmeny.mezok || []).filter((m) =>
    (A.szuro === "mind" || (A.szuro === "elteres" ? elteres.has(m.id) : m.allapot === A.szuro))
    && (!q || normal(`${m.id} ${m.megnevezes}`).includes(q)));
}
function rajzolSzurok() {
  const mezok = A.eredmeny.mezok || [];
  const elteres = elteresek();
  const db = (sz) => sz === "mind" ? mezok.length : sz === "elteres" ? elteres.size : mezok.filter((m) => m.allapot === sz).length;
  $("#szurok").innerHTML = SZUROK.filter(([sz]) => sz === "mind" || sz === A.szuro || db(sz)).map(([sz, nev]) =>
    `<button type="button" class="szuro" data-szuro="${sz}" aria-pressed="${A.szuro === sz}">${nev} <span class="szam">(${db(sz)})</span></button>`).join("");
  $("#szurok").querySelectorAll("[data-szuro]").forEach((b) => b.addEventListener("click", () => szuroBeallit(b.dataset.szuro)));
}
function rajzolMutatok() {
  const elteres = elteresek();
  const lathato = new Set(szurtMezok().map((m) => m.id));
  const mezok = A.eredmeny.mezok || [];
  const temak = (A.meta && A.meta.temak) || [];
  const html = temak.map((t) => {
    const sajat = mezok.filter((m) => m.id.startsWith(t.elotag) && lathato.has(m.id));
    if (!sajat.length) return "";
    return `<div class="kartya tema">
      <div class="tema-fej"><h3>${esc(t.nev)}</h3><span class="nagyon-kicsi halvany">VSME ${esc(t.vsme)} · ${sajat.length} mutató</span></div>
      <table class="tabla"><colgroup><col><col style="width:10rem"><col class="oszlop-egyseg" style="width:8rem"><col style="width:10.5rem"><col style="width:8.5rem"></colgroup>
      <thead><tr><th>Mutató</th><th class="jobbra">Érték</th><th class="oszlop-egyseg">Egység</th><th>Állapot</th><th><span class="sr-only">Részletek</span></th></tr></thead>
      <tbody>${sajat.map((m) => sorHtml(m, elteres.get(m.id))).join("")}</tbody></table></div>`;
  }).join("");
  const t = $("#temak");
  t.innerHTML = html || `<div class="kartya ures">Nincs a szűrésnek megfelelő mutató.
    <div style="margin-top:.75rem"><button type="button" class="gomb gomb-masodlagos gomb-kicsi" id="szuro-torles">Szűrés törlése</button></div></div>`;
  const torles = $("#szuro-torles");
  if (torles) torles.addEventListener("click", () => { A.kereses = ""; $("#kereses").value = ""; szuroBeallit("mind"); });
  t.querySelectorAll("[data-nyit]").forEach((b) => b.addEventListener("click", () => {
    const id = b.dataset.nyit;
    A.nyitott.has(id) ? A.nyitott.delete(id) : A.nyitott.add(id);
    rajzolMutatok();
  }));
  t.querySelectorAll("[data-jelzes]").forEach((b) => b.addEventListener("click", () => {
    fulValt("jelzesek");
    const cel = $(`#jelzes-${b.dataset.jelzes}`);
    if (cel) { cel.scrollIntoView({ behavior: "smooth", block: "center" }); kiemel(cel); }
  }));
  t.querySelectorAll("[data-ugras]").forEach((b) => b.addEventListener("click", () => ugras(Number(b.dataset.ugras))));
  t.querySelectorAll("form[data-modosit]").forEach((f) => f.addEventListener("submit", modosit));
  t.querySelectorAll("[data-visszaallit]").forEach((b) => b.addEventListener("click", () => visszaallit(b.dataset.visszaallit)));
}
function rajzolDokumentumok() {
  const MOD = { json: "cégadatok", pdf_szoveg: "PDF-szöveg", ocr: "szkennelt kép – szövegfelismerés (OCR)", llm: "AI-modell olvasta", excel: "Excel", "kihagyva (másolat)": "tartalmilag azonos másolat – kihagytuk" };
  $("#doklista").innerHTML = (A.eredmeny.dokumentumok || []).map((d) => {
    const mod = MOD[d.feldolgozas] || d.feldolgozas || "";
    const tabla = d.feldolgozas === "excel" || d.feldolgozas === "kihagyva (másolat)";
    return `<li>${ikon(tabla ? "tabla" : "fajl")}<span class="dok-nev">${esc(d.dokumentum)}</span>
      <span class="halvany nagyon-kicsi" style="text-align:right">${esc(mod)}${d.szkennelt ? " · szkennelt" : ""}</span></li>`;
  }).join("") || `<li class="ures" style="display:block">Nincs feldolgozott dokumentum.</li>`;
}

function mintaHtml(m, elt) {
  if (!elt) return "";
  if (!elt.osszevetheto) return `<div class="minta-sor">A mintában nincs érvényes érték – nem vethető össze</div>`;
  let s = `<div class="minta-sor">Minta: ${esc(mintaSzoveg(m, elt.minta))}</div>`;
  if (typeof m.ertek === "number" && typeof elt.minta === "number") {
    const kul = m.ertek - elt.minta;
    s += `<div class="minta-sor">Különbség: ${kul > 0 ? "+" : ""}${esc(mintaSzoveg(m, kul))}</div>`;
  }
  return s;
}

// Jelzés → mutató: a Mutatók fül, a sor megnyitása (a szűrés törlésével, ha elrejtené), görgetés, kiemelés
function kiemel(el) {
  el.classList.add("kiemelt");
  setTimeout(() => el.classList.remove("kiemelt"), 2200);
}
function mutatMegnyit(id) {
  fulValt("mutatok");
  if (!szurtMezok().some((m) => m.id === id)) { A.szuro = "mind"; A.kereses = ""; $("#kereses").value = ""; rajzolSzurok(); }
  A.nyitott.add(id);
  rajzolMutatok();
  const sor = $(`#sor-${id}`);
  if (!sor) return;
  sor.scrollIntoView({ behavior: "smooth", block: "center" });
  kiemel(sor);
}

function sorHtml(m, elt) {
  const [ao, as] = ALLAPOT[m.allapot] || ALLAPOT.ok;
  const nyitott = A.nyitott.has(m.id);
  const egyseg = m.tipus === "logikai" ? "" : m.mertekegyseg;
  const eltJel = !elt ? "" : elt.osszevetheto
    ? `<span class="allapot allapot-elteres">≠ Eltér a mintától</span>`
    : `<span class="allapot allapot-kerdes">Nem összevethető</span>`;
  const jelzesek = (A.eredmeny.anomaliak || []).map((a, i) => [a, i]).filter(([a]) => (a.mezok || []).includes(m.id));
  const jelzesJel = jelzesek.map(([a, i]) =>
    `<button type="button" data-jelzes="${i}" class="allapot allapot-figyelmeztetes" title="${esc(a.leiras)}">${ikon("figy")} Jelzés</button>`).join("");
  let sor = `<tr id="sor-${esc(m.id)}" class="${m.allapot === "figyelmeztetes" ? "sor-figy" : ""}">
    <td><span class="mutato-azon">${esc(m.id)}</span><span class="mutato-nev">${esc(m.megnevezes)}</span>${fogalomJelek(m.megnevezes)}
      ${m.megjegyzes ? `<div class="mutato-megj">${esc(m.megjegyzes)}</div>` : ""}</td>
    <td class="jobbra"><span class="mutato-ertek">${esc(ertekSzoveg(m))}</span>${mintaHtml(m, elt)}</td>
    <td class="oszlop-egyseg halvany kicsi">${esc(egyseg)}</td>
    <td><div class="jelek"><span class="allapot ${ao}">${esc(as)}</span>${eltJel}${jelzesJel}</div></td>
    <td class="jobbra"><button data-nyit="${esc(m.id)}" class="gomb gomb-masodlagos gomb-kicsi" aria-expanded="${nyitott}">${nyitott ? "Bezár" : "Honnan jön?"}</button></td></tr>`;
  if (nyitott) sor += `<tr class="reszlet-sor"><td colspan="5">${elteresTeendo(m, elt)}${reszletHtml(m)}</td></tr>`;
  return sor;
}

function elteresTeendo(m, elt) {
  if (!elt || !elt.osszevetheto) return "";
  const teendo = kerdesbolJon(m.id)
    ? `Az érték a cégvezető válaszából származik. Ha a válasz hibás, módosítsa a 2. lépésben, és mentse újra – az összevetés frissül.
       <button type="button" data-ugras="2" class="gomb gomb-masodlagos gomb-kicsi" style="margin-left:.5rem">${ikon("vissza")} Vissza a kérdésekhez</button>`
    : `Ellenőrizze a forrásdokumentumokat és a számítást lent. Ha a dokumentum alapján az érték hibás, javítsa kézzel, indoklással.`;
  return `<div class="elteres-doboz">
    <p style="font-weight:650">Számolt érték: ${esc(mintaSzoveg(m, m.ertek))} · Minta: ${esc(mintaSzoveg(m, elt.minta))}</p>
    <p style="margin-top:.25rem">${teendo}</p>
    <p class="nagyon-kicsi" style="margin-top:.35rem">Az eltérés önmagában nem bizonyít hibát, a mintaértéket ne vegye át ellenőrzés nélkül.</p></div>`;
}

function reszletHtml(m) {
  const forr = m.forrasok || [];
  const lista = forr.length ? forr.map((f) => `<li><div class="forras-dok">${ikon("fajl")}<span>${esc(f.dokumentum)}</span></div>
      ${f.reszlet ? `<div class="forras-reszlet">${esc(f.reszlet)}</div>` : ""}
      ${f.ertek !== null && f.ertek !== undefined && f.ertek !== "" ? `<div class="nagyon-kicsi halvany" style="margin-top:.2rem">→ ${esc(typeof f.ertek === "number" ? huSzam(f.ertek, 3).replace(/,?0+$/, "") : f.ertek)} ${esc(f.egyseg || "")}</div>` : ""}</li>`).join("")
    : `<li class="halvany">Nincs dokumentumforrás${m.allapot === "kerdes" ? " – válaszoljon a 2. lépés kérdésére" : ""}.</li>`;
  const bevitel = m.tipus === "logikai"
    ? `<select name="ertek" class="mezo"><option value="igen" ${m.ertek === true ? "selected" : ""}>igen</option><option value="nem" ${m.ertek === false ? "selected" : ""}>nem</option></select>`
    : `<input name="ertek" inputmode="decimal" class="mezo szam" style="width:10rem" aria-label="Új érték" value="${m.ertek === null || m.ertek === undefined ? "" : String(m.ertek).replace(".", ",")}"> <span class="halvany">${esc(m.mertekegyseg)}</span>`;
  return `<div class="reszlet">
    <div>
      <h4>Hogyan számoltuk?</h4>
      <p class="keplet">${esc(m.keplet || "–")}</p>
      <h4 style="margin-top:1rem">Forrásdokumentumok (${forr.length})</h4>
      <ul class="forraslista">${lista}</ul>
      <p class="nagyon-kicsi halvany" style="margin-top:.6rem">Pontos (kerekítetlen) érték: ${esc(m.ertek === null || m.ertek === undefined ? "–" : String(m.ertek).replace(".", ","))} · Jelentésben: ${esc(m.hivatkozas || "")}</p>
    </div>
    <form data-modosit="${esc(m.id)}" class="javitas">
      <h4>${ikon("ceruza")} Javítás kézzel</h4>
      <p class="nagyon-kicsi halvany" style="margin-bottom:.6rem">A javítás a forrásnál „kézzel módosítva” jelöléssel, az Ön indoklásával jelenik meg. Az ebből számolt összesítők automatikusan újraszámolódnak.</p>
      <div class="sor">${bevitel}</div>
      <input name="megjegyzes" required class="mezo" style="width:100%;margin-top:.5rem" placeholder="Miért módosítja? (kötelező)" aria-label="A módosítás indoklása">
      <div class="sor" style="margin-top:.6rem"><button class="gomb gomb-fo gomb-kicsi">Mentés</button>
      ${m.kezi ? `<button type="button" data-visszaallit="${esc(m.id)}" class="gomb gomb-masodlagos gomb-kicsi">Eredeti visszaállítása</button>` : ""}</div>
    </form></div>`;
}

async function modosit(ev) {
  ev.preventDefault();
  const f = ev.target;
  hiba(null);
  try {
    tolt(true, "Mentés…");
    A.eredmeny = await postJson("/api/felulbiralas", { sid: A.sid, mezo: f.dataset.modosit, ertek: f.ertek.value, megjegyzes: f.megjegyzes.value });
    frissit(); rajzolEllenorzes();
  } catch (e) { hiba(e.message); } finally { tolt(false); }
}
async function visszaallit(id) {
  try {
    tolt(true, "Visszaállítás…");
    A.eredmeny = await postJson("/api/felulbiralas", { sid: A.sid, mezo: id, torles: true });
    frissit(); rajzolEllenorzes();
  } catch (e) { hiba(e.message); } finally { tolt(false); }
}

// ---------------------------------------------------------------- 4. jóváhagyás, letöltés
// 7. ötlet: letöltés előtt látszódjon, ha a számolt értékek eltérnek a fejlesztési referenciától.
// A letöltést nem tiltjuk (az eltérés nem bizonyít hibát), de átnézés nélkül nem marad csendben.
function rajzElteresFigyelmeztetes() {
  const hely = $("#elteres-figyelmeztetes"), ref = A.eredmeny.referencia, db = elteresDb();
  if (!ref || !db) { hely.innerHTML = ""; return; }
  const mezok = A.eredmeny.mezok || [];
  const sorok = ref.elteresek.slice(0, 4).map((x) => {
    const m = mezok.find((f) => f.id === x.id) || { id: x.id, megnevezes: x.id };
    const sajat = m.ertek == null ? `hiányzik, a beadandóban: ${mintaSzoveg(m, x.ertek)}` : mintaSzoveg(m, x.ertek);
    return `<li><span class="mutato-azon">${esc(m.id)}</span>${esc(m.megnevezes)}: ${x.osszevetheto ? `<b>${esc(sajat)}</b> <span class="halvany">(minta: ${esc(mintaSzoveg(m, x.minta))})</span>` : `<span class="halvany">a mintában nincs érvényes érték</span>`}</li>`;
  }).join("") + (db > 4 ? `<li class="halvany">és további ${db - 4} mező</li>` : "");
  if (elteresAtnezve()) {
    hely.innerHTML = `<div class="uzenet uzenet-info">${ikon("pipa")}<span><b>${db} mintától eltérő mező átnézve.</b> A számolt értékek kerülnek a letöltésekbe.
      <button type="button" class="gomb-szoveg kicsi" id="elt-ujra">Újra megnézem</button></span></div>`;
    $("#elt-ujra").addEventListener("click", elteresekEllenorzese);
    return;
  }
  hely.innerHTML = `<div class="kartya kartya-test elteres-kartya" role="status">
    <p class="jelzes-cim">${ikon("figy")}<span>${db} mező eltér a mintától</span></p>
    <p class="kicsi" style="margin-top:.35rem">Összevetés a fejlesztési referenciával (${ref.egyezik} / ${ref.osszes} mező egyezik, ${esc(huSzam(ref.pont, 2))} / 30 pont). A letöltésekbe a számolt érték kerül – nézze meg, mielőtt beadja.</p>
    <ul class="elteres-lista">${sorok}</ul>
    <div class="sor" style="margin-top:.9rem"><button type="button" class="gomb gomb-fo gomb-kicsi" id="elt-ellenoriz">Eltérők ellenőrzése</button>
      <button type="button" class="gomb gomb-masodlagos gomb-kicsi" id="elt-atnezve">Átnéztem, így töltöm le</button></div></div>`;
  $("#elt-ellenoriz").addEventListener("click", elteresekEllenorzese);
  $("#elt-atnezve").addEventListener("click", () => { tarol(`esg_elteres_atnezve_${A.sid}`, String(db)); rajzolLetoltes(); lepesAllapotok(); toast("Rendben, az eltéréseket átnézte."); });
}
function rajzolJovahagyas() {
  const e = A.eredmeny, j = e.jovahagyas, h = mezoDb("kerdes");
  $("#jovahagyas").innerHTML = j
    ? `<div class="kartya kartya-test jovahagy jovahagy-kesz"><span class="pipa-kor">${ikon("pipa")}</span>
        <div><p style="font-weight:650;color:var(--cim)">Jóváhagyva</p><p class="kicsi halvany">${esc(j.nev)} · ${esc(String(j.ido).replace("T", " "))}</p></div>
        <button type="button" class="gomb-szoveg kicsi" id="j-vissza" style="margin-left:auto">Visszavonás</button></div>`
    : `<form class="kartya kartya-test jovahagy" id="j-urlap">
        <p style="font-weight:650;color:var(--cim);font-size:1.05rem">Átnézte a számokat?</p>
        <p class="kicsi halvany">${h ? `${h} adat még hiányzik, ezek üresen maradnak.` : "Minden adat megvan."} A jóváhagyó neve és az időpont a PDF-be is bekerül.</p>
        <div class="sor" style="margin-top:.75rem"><label class="sr-only" for="j-nev">A jóváhagyó neve</label>
          <input id="j-nev" class="mezo" style="flex:1 1 14rem" required autocomplete="name" placeholder="Az Ön neve" value="${esc(olvas("esg_jovahagyo") || "")}">
          <button class="gomb gomb-fo" type="submit">${ikon("pipa")} Jóváhagyom</button></div></form>`;
  const ju = $("#j-urlap");
  if (ju) ju.addEventListener("submit", async (ev) => {
    ev.preventDefault(); const nev = $("#j-nev").value.trim(); if (!nev) { $("#j-nev").focus(); return; }
    tarol("esg_jovahagyo", nev);
    await extraJson("/api/jovahagyas", { nev }, "Jóváhagyás", "Jóváhagyva.");
  });
  const jv = $("#j-vissza"); if (jv) jv.addEventListener("click", () => extraJson("/api/jovahagyas", { visszavon: true }, "Visszavonás", "Jóváhagyás visszavonva."));
}
const LET_FO = [
  ["pdf", "/api/export/pdf", "PDF", "ft-pdf", "Fenntarthatósági jelentés", "VSME alapmodul, forrásokkal és számítással", true],
  ["kerdoiv", "/api/export/kerdoiv?formatum=pdf", "PDF", "ft-pdf", "Kitöltött beszállítói kérdőív", "a megrendelőnek, partnernek, banknak", true],
  ["kerdoiv-xlsx", "/api/export/kerdoiv?formatum=xlsx", "XLSX", "ft-xlsx", "Kitöltött kérdőív Excelben", "ha a partner táblázatban kéri"],
];
const LET_GEP = [
  ["json", "/api/export/json", "JSON", "ft-json", "MKIK-ESG-2026", "a beadandó gépi formátum"],
  ["csv", "/api/export/csv", "CSV", "ft-csv", "MKIK-ESG-2026", "pontosvesszővel tagolt"],
  ["vsme-efrag", "/api/export/vsme_efrag", "XLSX", "ft-xlsx", "EFRAG VS Excel 2.0.1", "előkitöltött hivatalos sablon"],
  ["vsme-efrag-xbrl", "/api/export/vsme_efrag_xbrl", "HTML", "ft-json", "Hivatalos EFRAG Inline XBRL", "helyi konvertálással és ellenőrzéssel"],
  ["vsme", "/api/export/vsme_xlsx", "XLSX", "ft-xlsx", "EFRAG VSME-sablon", "egyszerűsített"],
  ["xbrl", "/api/export/xbrl", "XBRL", "ft-json", "xBRL", "JSON, egyszerűsített"],
];
// A hivatalos EFRAG Inline XBRL helyben készül és ellenőrződik: hibánál üzenet, siker esetén fájl.
async function efragXbrlLetoltes(ev) {
  ev.preventDefault();
  const link = ev.currentTarget;
  if (link.dataset.pending) return;
  link.dataset.pending = "1";
  hiba(null);
  tolt(true, "XBRL készítése és ellenőrzése…");
  try {
    const response = await fetch(link.href, { credentials: "same-origin" });
    if (!response.ok) {
      const adat = await response.json().catch(() => ({}));
      throw new Error(adat.hiba || "A hivatalos XBRL-export sikertelen.");
    }
    if ((response.headers.get("Content-Type") || "").includes("json")) throw new Error("Az export nem adott letölthető XBRL-fájlt.");
    const nev = /filename="([^"]+)"/i.exec(response.headers.get("Content-Disposition") || "")?.[1];
    const url = URL.createObjectURL(await response.blob());
    const a = document.createElement("a");
    a.href = url; a.download = nev || "EFRAG-inline-xbrl.html";
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    toast("Letöltés indul.");
  } catch (e) {
    hiba(e.message);
  } finally {
    delete link.dataset.pending;
    tolt(false);
  }
}
function rajzolLetoltes() {
  const e = A.eredmeny, j = e.jovahagyas, s = encodeURIComponent(A.sid);
  rajzElteresFigyelmeztetes();
  rajzolJovahagyas();
  const cimke = (k, terv) => (terv && !j ? `<span class="cimke">tervezet</span>` : "")
    + ((k === "json" || k === "csv") && elteresDb() ? `<span class="cimke cimke-elt">${elteresDb()} eltér a mintától</span>` : "");
  const sor = ([k, u, tipus, ft, cim, al, terv], i) => `<a data-export="${k}" class="letolt ${i === 0 && terv ? "letolt-fo" : ""}" href="${u}${u.includes("?") ? "&" : "?"}sid=${s}" download>
    <span class="fajltipus ${ft}">${tipus}</span><span><span class="letolt-cim">${esc(cim)}</span>${cimke(k, terv)}<br><span class="halvany kicsi">${esc(al)}</span></span>${ikon("letolt")}</a>`;
  $("#letoltes-fo").innerHTML = LET_FO.map(sor).join("");
  $("#letoltes-gep").innerHTML = LET_GEP.map(sor).join("");
  document.querySelectorAll("[data-export]").forEach((a) => a.addEventListener("click", (ev) => {
    tarol(`esg_letoltve_${A.sid}`, "1");
    if (a.dataset.export === "vsme-efrag-xbrl") efragXbrlLetoltes(ev); else toast("Letöltés indul.");
  }));
  $("#kerdoiv-elonezet").innerHTML = (e.kerdoiv || []).map((q) => `<tr>
    <td class="mutato-azon">${esc(q.id)}</td><td>${esc(q.kerdes)}</td>
    <td class="mutato-ertek" style="font-size:.95rem">${esc(q.valasz)} ${q.valasz !== "nincs adat" && !["igen", "nem"].includes(q.valasz) ? esc(q.mertekegyseg || "") : ""}${q.kezi ? ` <span class="allapot allapot-kezi" title="Kézzel módosítva">${ikon("ceruza")}</span>` : ""}</td>
    <td class="nagyon-kicsi halvany">${esc(q.forras)}</td></tr>`).join("");
  const sablon = e.kerdoiv_sablon_nev || (A.meta && A.meta.kerdoiv_sablon) || "alap";
  $("#sablon-nev").textContent = sablon;
  $("#sablon").innerHTML = `<div class="sor sor-ter"><div><p style="font-weight:650;color:var(--cim)">Más kérdőívet kér a partnere?</p>
      <p class="kicsi halvany">Töltse fel a partner kérdőívét JSON-ban, és azzal töltjük ki. Most: <b>${esc(sablon)}</b></p></div>
    <div class="sor">${fajlGomb("Kérdőív feltöltése", ".json", "x-sablon")}${e.kerdoiv_sablon_nev ? `<button type="button" class="gomb-szoveg kicsi" id="x-sablon-torol">Vissza az alapra</button>` : ""}</div></div>`;
  const sf = $("#x-sablon"); sf.addEventListener("change", () => sf.files[0] && extraForm("/api/kerdoiv_sablon", { file: sf.files[0] }, "Sablon betöltése", "Kitöltve az új sablonnal."));
  const st = $("#x-sablon-torol"); if (st) st.addEventListener("click", () => extraForm("/api/kerdoiv_sablon", { torles: "1" }, "Alap sablon visszaállítása", "Visszaállítva az alap sablonra."));
}

// ---------------------------------------------------------------- adatvédelem, ügyfelek, kalauz
async function naploBetolt() {
  if (!A.sid) return;
  try { const r = await api(`/api/naplo?sid=${encodeURIComponent(A.sid)}`); A.naplo = r.adatkezelesi_naplo || []; A.hozzajarulas = r.ai_hozzajarulas; } catch { /* nincs napló */ }
}
async function adatLap() {
  await naploBetolt();
  const ai = (A.meta && A.meta.ai) || { szolgaltato: "nincs" }, hj = A.hozzajarulas, ora = (A.meta && A.meta.megorzes_ora) || 24;
  const naplo = (A.naplo || []).filter((x) => x.kuldve || x.mi);
  const tilt = ai.szolgaltato === "nincs" || !A.sid;
  $("#adat-tartalom").innerHTML = `
    <ul class="pipalista">
      <li>${ikon("pipa")}<span><b>Minden a gépén marad</b><br><span class="halvany kicsi">Fájlok, táblák, béradatok, válaszok – titkosítva tárolva.</span></span></li>
      <li>${ikon("pipa")}<span><b>Szkennelt számlák helyben</b><br><span class="halvany kicsi">A gépen futó szövegfelismerés olvassa ki őket.</span></span></li>
      <li>${ikon("pipa")}<span><b>${esc(huSzam(ora))} óra után törlődik</b><br><span class="halvany kicsi">Magától, vagy most, lent.</span></span></li>
    </ul>
    <h4 class="lap-alcim">AI a nehezen olvasható szkennekhez</h4>
    <div class="kartya kartya-test">
      <div class="sor sor-ter"><b id="ai-k-cim">${hj ? "Bekapcsolva" : "Kikapcsolva"}</b>
        <button type="button" class="kapcsolo" role="switch" id="ai-kapcsolo" aria-checked="${!!hj}" aria-labelledby="ai-k-cim" aria-describedby="ai-k-le" ${tilt ? "disabled" : ""}></button></div>
      <p id="ai-k-le" class="kicsi halvany" style="margin-top:.4rem">${ai.szolgaltato === "nincs" ? "Nincs beállított AI-szolgáltató." : !A.sid ? "Előbb töltse fel a dokumentumokat." : `Csak a helyben ki nem olvasható oldalak képe megy át, a nevek, címek, adó- és számlaszámok kitakarásával. Ide: ${esc(ai.host || "")}.`}</p>
      ${hj && A.eredmeny ? `<button type="button" class="gomb gomb-masodlagos gomb-kicsi" id="ujra" style="margin-top:.75rem">Újrafeldolgozás AI-jal</button>` : ""}
    </div>
    <h4 class="lap-alcim">Adatkezelési napló</h4>
    ${naplo.length ? `<ul class="forraslista">${naplo.map((x) => `<li><b>${esc(x.mi)}</b><div class="nagyon-kicsi halvany">${esc(String(x.ido).replace("T", " "))} · ${esc(x.host || "–")}${x.bajt ? " · " + esc(huSzam(x.bajt)) + " bájt" : ""}</div></li>`).join("")}</ul>`
      : `<p class="kicsi halvany">Semmi nem került harmadik félhez.</p>`}
    <button type="button" class="gomb gomb-veszely" style="width:100%;margin-top:1.25rem" id="torles" ${A.sid ? "" : "disabled"}>Adataim végleges törlése</button>`;
  $("#ai-kapcsolo").addEventListener("click", async () => {
    const be = $("#ai-kapcsolo").getAttribute("aria-checked") !== "true";
    if (be && !(await megerosit({ cim: "Bekapcsolja az AI-t?", szoveg: `A helyben ki nem olvasható oldalak kitakart képe ide kerülhet: ${ai.host || "AI-szolgáltató"}.`, igen: "Bekapcsolom" }))) return;
    try {
      const r = await postJson("/api/ai-hozzajarulas", { sid: A.sid, engedely: be });
      A.hozzajarulas = r.ai_hozzajarulas; A.naplo = r.adatkezelesi_naplo;
      if (A.eredmeny) A.eredmeny.ai_hozzajarulas = r.ai_hozzajarulas;
      aiChip(); adatLap();
    } catch (e) { toast(e.message, true); }
  });
  const u = $("#ujra");
  if (u) u.addEventListener("click", async () => {
    lapZar($("#adat-panel"));
    const r = await futtat("Újrafeldolgozás AI-jal…", () => postJson("/api/feldolgozas", { sid: A.sid, valaszok: A.valaszok }));
    if (r) { A.eredmeny = r; frissit(); ugras(A.lepes === 1 ? 3 : A.lepes); toast("Újrafeldolgozva."); }
  });
  $("#torles").addEventListener("click", async () => {
    if (!(await megerosit({ cim: "Végleg törli?", szoveg: "Minden feltöltött fájl, eredmény és napló azonnal törlődik. Nem vonható vissza.", igen: "Törlés", veszely: true }))) return;
    try { await postJson("/api/torles", { sid: A.sid }); } catch { /* már törölve */ }
    ujKezdes("Az adatai törölve.");
  });
  lapNyit($("#adat-panel"));
}
function ujKezdes(uzenet) {
  tarol("esg_sid", null);
  Object.assign(A, { sid: null, eredmeny: null, valaszok: {}, nyers: {}, valaszHibak: {}, hozzajarulas: null, naplo: null, bench: null, ful: "osszefoglalo", szuro: "mind", kereses: "" });
  A.nyitott.clear();
  document.querySelectorAll("dialog[open]").forEach((d) => d.close());
  $("#feltoltott").classList.add("hidden");
  frissit(); ugras(1);
  if (uzenet) toast(uzenet);
}
async function ugyfelLap() {
  let l; try { l = await api("/api/ugyfelek"); } catch (e) { toast(e.message, true); return; }
  $("#ugyfel-tartalom").innerHTML = `<p class="kicsi halvany">Könyvelőknek, tanácsadóknak: minden cég, amit ezen a gépen elkezdett.</p>
    ${l.length ? `<ul class="valasztolista" style="margin-top:1rem">${l.map((u) => `<li class="ugyfel-sor"><button type="button" class="valasztosor" data-nyit-ceg="${esc(u.sid)}">
      <span class="betujel" aria-hidden="true">${esc((u.cegnev || "?").slice(0, 1))}</span>
      <span><b>${esc(u.cegnev)}</b>${u.sid === A.sid ? ` <span class="allapot allapot-ok">megnyitva</span>` : ""}<br>
        <span class="halvany kicsi">${u.keszultseg}% kész · ${u.nyitott_kerdesek ? `${u.nyitott_kerdesek} nyitott kérdés` : "nincs nyitott kérdés"} · ${u.jovahagyva ? "jóváhagyva" : "nincs jóváhagyva"}</span></span>${ikon("nyil")}</button>
      <button type="button" class="kor-gomb kor-gomb-veszely" data-torol-ceg="${esc(u.sid)}" aria-label="${esc(u.cegnev)} törlése" title="Törlés">${ikon("x")}</button></li>`).join("")}</ul>`
      : `<div class="ures">Még nincs cég ezen a gépen.</div>`}
    <button type="button" class="gomb gomb-fo" style="width:100%;margin-top:1.25rem" id="uj-ceg-lap">Új cég feltöltése</button>`;
  $("#uj-ceg-lap").addEventListener("click", () => ujKezdes());
  document.querySelectorAll("[data-nyit-ceg]").forEach((b) => b.addEventListener("click", async () => {
    try {
      A.eredmeny = await api(`/api/eredmeny?sid=${encodeURIComponent(b.dataset.nyitCeg)}`);
      A.sid = b.dataset.nyitCeg; tarol("esg_sid", A.sid);
      Object.assign(A, { valaszok: {}, nyers: {}, valaszHibak: {}, bench: null, ful: "osszefoglalo", szuro: "mind", kereses: "" }); A.nyitott.clear();
      await naploBetolt(); lapZar($("#ugyfel-panel")); frissit(); ugras(nyitottKerdesek().length ? 2 : 3);
    } catch (e) { toast(e.message, true); }
  }));
  document.querySelectorAll("[data-torol-ceg]").forEach((b) => b.addEventListener("click", async () => {
    if (!(await megerosit({ cim: "Törli ezt a céget?", szoveg: "A munkamenet és a feltöltött dokumentumok véglegesen törlődnek.", igen: "Törlés", veszely: true }))) return;
    try { await api(`/api/ugyfelek/${encodeURIComponent(b.dataset.torolCeg)}`, { method: "DELETE" }); } catch (e) { toast(e.message, true); return; }
    if (b.dataset.torolCeg === A.sid) ujKezdes();
    toast("Törölve."); ugyfelLap();
  }));
  lapNyit($("#ugyfel-panel"));
}
const KALAUZ = [
  ["Fenntarthatósági jelentés, szakértelem nélkül.", "A cég saját számláiból és tábláiból elkészítjük a VSME-jelentést és a beszállítói kérdőívet."],
  ["Feltölti a dokumentumokat.", "Áram-, gáz-, vízszámlák, tankolások, bérszámfejtés – az egész mappát egyszerre. Minden a gépén marad."],
  ["Válaszol pár kérdésre.", "Amit a papírokból nem látunk, rövid igen/nem vagy szám kérdésekkel pótoljuk."],
  ["Ellenőrzi, honnan jön minden szám.", "A Teendők megmondják, mi van hátra; a „Honnan jön?” gomb megmutatja a forrást és a számítást."],
  ["Jóváhagyja, letölti.", "PDF-jelentés, kitöltött kérdőív, gépi formátumok – a nevével jóváhagyva."],
];
let kIdx = 0;
function kalauzRajz() {
  const [cim, sz] = KALAUZ[kIdx], utolso = kIdx === KALAUZ.length - 1;
  $("#kalauz-tartalom").innerHTML = `<p class="felcim">${kIdx + 1} / ${KALAUZ.length}</p><h2 id="kalauz-cim" class="oldalcim" style="font-size:1.4rem">${esc(cim)}</h2><p class="halvany" style="margin-top:.5rem">${esc(sz)}</p>
    <div class="potyok" aria-hidden="true">${KALAUZ.map((_, i) => `<i class="${i === kIdx ? "most" : i < kIdx ? "kesz" : ""}"></i>`).join("")}</div>
    <div class="sor sor-ter">${kIdx ? `<button type="button" class="gomb gomb-masodlagos" id="k-vissza">Vissza</button>` : `<button type="button" class="gomb gomb-masodlagos" id="k-kihagy">Kihagyom</button>`}
      <button type="button" class="gomb gomb-fo" id="k-tovabb">${utolso ? "Kezdjük" : "Tovább"} ${ikon("nyil")}</button></div>`;
  $("#k-tovabb").addEventListener("click", () => { if (utolso) kalauzZar(); else { kIdx++; kalauzRajz(); } });
  const v = $("#k-vissza"); if (v) v.addEventListener("click", () => { kIdx--; kalauzRajz(); });
  const kh = $("#k-kihagy"); if (kh) kh.addEventListener("click", kalauzZar);
  $("#k-tovabb").focus();
}
function kalauzNyit() { kIdx = 0; kalauzRajz(); $("#kalauz").showModal(); $("#k-tovabb").focus(); }
function kalauzZar() { tarol("esg_kalauz", "1"); $("#kalauz").close(); }

// ---------------------------------------------------------------- fejléc, cégkártya, indulás
// Személyre szabott fejléc: melyik cég ESG Partnere vagyok (a számlák vevő-neve alapján)
function fejlec() {
  const ceg = A.eredmeny && A.eredmeny.ceg;
  const nev = ceg && ceg.cegnev;
  const sz = (ceg && ceg.szamlak_szerint) || {};
  if (!nev) {
    $("#fejlec-cim").textContent = "ESG Partner";
    $("#fejlec-alcim").textContent = "Fenntarthatósági jelentés és beszállítói kérdőív a cég saját dokumentumaiból";
    document.title = "ESG Partner – fenntarthatósági jelentés KKV-knak";
    return;
  }
  $("#fejlec-cim").textContent = `ESG Partner · ${nev}`;
  $("#fejlec-alcim").textContent = sz.szamlak
    ? `${sz.szamlak} számla és kivonat vevőjeként azonosítottam` +
      (sz.cegnev && sz.cegnev !== nev ? ` (a számlákon: ${sz.cegnev})` : "") +
      " · VSME-jelentés és beszállítói kérdőív"
    : "VSME-jelentés és beszállítói kérdőív a cég saját dokumentumaiból";
  document.title = `${nev} – ESG Partner`;
}
function cegkartya() {
  const hely = $("#cegkartya");
  const e = A.eredmeny;
  hely.classList.toggle("hidden", !e);
  if (!e) { hely.innerHTML = ""; return; }
  const ceg = e.ceg || {};
  const adat = ceg.adatok || {};
  const sorok = [
    ["Azonosító", ceg.azonosito],
    ["Árbevétel", ceg.arbevetel_mft !== null && ceg.arbevetel_mft !== undefined ? `${huSzam(ceg.arbevetel_mft, 1)} M Ft` : null],
    ["TEÁOR", adat.fo_tevekenyseg_teaor08],
    ["Dokumentum", (e.dokumentumok || []).length],
  ].filter(([, v]) => v !== null && v !== undefined && v !== "");
  hely.innerHTML = `<h2>Feldolgozott cég</h2>
    <p class="cegnev">${esc(ceg.cegnev || "Ismeretlen cég")}</p>
    <dl>${sorok.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>
    <button type="button" class="gomb-szoveg kicsi" id="uj-ceg" style="margin-top:.6rem">Másik cég feltöltése</button>`;
  $("#uj-ceg").addEventListener("click", () => ujKezdes());
}

function frissit() {
  fejlec();
  cegkartya();
  lepesAllapotok();
  $("#demo").classList.toggle("hidden", !(A.eredmeny && A.eredmeny._demo));
  const figy = (A.eredmeny && A.eredmeny.feltoltes_figyelmeztetesek) || [];
  const hely = $("#feltoltes-figyelem");
  hely.classList.toggle("hidden", !figy.length);
  hely.innerHTML = figy.length ? `${ikon("figy")}<div>${figy.map((f) => `<p><b>Hiányos feltöltés:</b> ${esc(f)}</p>`).join("")}
    <button type="button" data-ugras="1" class="gomb gomb-masodlagos gomb-kicsi" style="margin-top:.5rem">Új feltöltés</button></div>` : "";
  hely.querySelectorAll("[data-ugras]").forEach((b) => b.addEventListener("click", () => ugras(1)));
  aiChip();
  document.querySelectorAll("#lepesek .lepes").forEach((b) => { b.disabled = !lepesElerheto(Number(b.dataset.lepes)); });
}

async function indul() {
  A.metaIgeret = api("/api/meta");
  dialogusok();
  feltoltesBeallit();
  $("#ai-chip").addEventListener("click", adatLap);
  $("#ugyfel-gomb").addEventListener("click", ugyfelLap);
  $("#kalauz-gomb").addEventListener("click", kalauzNyit);
  $("#kalauz").addEventListener("close", () => tarol("esg_kalauz", "1"));
  document.querySelectorAll("#lepesek .lepes").forEach((b) => b.addEventListener("click", () => ugras(Number(b.dataset.lepes))));
  document.querySelectorAll("[data-ugras]").forEach((b) => b.addEventListener("click", () => ugras(Number(b.dataset.ugras))));
  document.querySelectorAll("[data-ful]").forEach((b) => b.addEventListener("click", () => fulValt(b.dataset.ful)));
  $("#kereses").addEventListener("input", (e) => { A.kereses = e.target.value; rajzolMutatok(); });
  $("#valasz-gomb").addEventListener("click", valaszokKuld);
  try {
    A.meta = await A.metaIgeret;
    $("#mintacegek").innerHTML = A.meta.mintacegek.map((c) => `<li><button type="button" class="valasztosor" data-minta="${esc(c.mappa)}">
      <span class="betujel" aria-hidden="true">${esc(c.cegnev.slice(0, 1))}</span><span><b>${esc(c.cegnev)}</b><br><span class="halvany kicsi">Kitalált adatokkal</span></span>${ikon("nyil")}</button></li>`).join("");
    document.querySelectorAll("[data-minta]").forEach((b) => b.addEventListener("click", () => {
      const fd = new FormData(); fd.append("mintaceg", b.dataset.minta);
      feltoltesKuldes(fd, `${b.querySelector("b").textContent} betöltése és feldolgozása…`, true);
    }));
  } catch (e) { hiba(e.message); }
  // korábbi munkamenet folytatása
  const sid = olvas("esg_sid");
  if (sid) {
    try { A.eredmeny = await api(`/api/eredmeny?sid=${encodeURIComponent(sid)}`); A.sid = sid; await naploBetolt(); } catch { tarol("esg_sid", null); }
  }
  frissit();
  ugras(!A.eredmeny ? 1 : nyitottKerdesek().length ? 2 : 3);
  if (!olvas("esg_kalauz")) setTimeout(kalauzNyit, 300);
}
indul();
