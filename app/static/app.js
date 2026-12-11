// ESG-asszisztens – egyoldalas felület (vanilla JS)
"use strict";

const A = { sid: null, eredmeny: null, meta: null, metaIgeret: null, lepes: 1, valaszok: {}, nyers: {}, valaszHibak: {}, nyitott: new Set(), csakElteres: false };
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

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
  h.innerHTML = `<b>Hiba:</b> ${esc(uzenet)}`;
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
  if (A.eredmeny && ai.szolgaltato !== "nincs" && ai.hasznalt === false) szoveg += " (ennél a cégnél nem kellett)";
  chip.className = `chip ${osztaly}`;
  chip.title = ai.leiras || "Hová kerülnek az adatok?";
  chip.textContent = szoveg;
}

// ---------------------------------------------------------------- lépések
function lepesElerheto(n) {
  if (n === 1) return true;
  return !!A.eredmeny;
}
function ugras(n) {
  if (!lepesElerheto(n)) return;
  A.lepes = n;
  for (let i = 1; i <= 4; i++) $(`#lepes-${i}`).classList.toggle("hidden", i !== n);
  document.querySelectorAll("#lepesek .lepes").forEach((b) => {
    const i = Number(b.dataset.lepes);
    b.classList.toggle("aktiv", i === n);
    b.classList.toggle("kesz", i < n);
    b.disabled = !lepesElerheto(i);
  });
  $("#halado").style.width = `${n * 25}%`;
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
    A.eredmeny = null; A.valaszok = {}; A.nyers = {}; A.valaszHibak = {}; A.nyitott.clear(); A.csakElteres = false;
    frissit();
    if (azonnal) { $("#feltoltott").classList.add("hidden"); tolt(false); await feldolgozasInditas(r.cegek.length === 1 ? r.cegek[0] : null); return; }
    rajzolMegerosites(r);
  } catch (e) { hiba(e.message); } finally { tolt(false); }
}

function rajzolMegerosites(r) {
  const cegek = r.cegek || [];
  const leiras = (c) => `${c.cegnev} – ${c.mappa === "." ? "a feltöltés gyökere" : c.mappa} (${c.fajlok} fájl)`;
  let valaszto;
  if (cegek.length > 1) {
    valaszto = `<p class="mt-3 font-semibold">${cegek.length} céget találtunk. Válassza ki, melyiket dolgozzuk fel:</p>
      <select id="ceg-valaszto" class="mt-2 w-full border-2 border-slate-300 rounded-xl px-3 py-2 text-lg">
        <option value="">– Válasszon céget –</option>
        ${cegek.map((c, i) => `<option value="${i}">${esc(leiras(c))}</option>`).join("")}</select>`;
  } else if (cegek.length === 1) {
    valaszto = `<p class="mt-3">Cég: <b>${esc(cegek[0].cegnev)}</b> <span class="text-slate-500">(${esc(cegek[0].mappa === "." ? "a feltöltés gyökere" : cegek[0].mappa)})</span></p>`;
  } else {
    valaszto = `<p class="mt-3 text-amber-900">${esc((r.figyelmeztetesek || [])[0] || "Nem találtunk cégadatokat, a feltöltés egészét dolgozzuk fel.")}</p>`;
  }
  const hely = $("#feltoltott");
  hely.classList.remove("hidden");
  hely.innerHTML = `<p class="font-semibold">✓ ${r.osszes_fajl ?? r.fajlok.length} fájl megérkezett.</p>${valaszto}
    <p class="text-sm text-slate-500 mt-3">A feldolgozás (szövegfelismerés, számítás) cégenként akár egy-két percig is tarthat.</p>
    <button id="feldolgozas-gomb" type="button" class="gomb gomb-fo mt-3" ${cegek.length > 1 ? "disabled" : ""}>Feldolgozás indítása</button>`;
  const gomb = $("#feldolgozas-gomb");
  const sel = $("#ceg-valaszto");
  if (sel) sel.addEventListener("change", () => { gomb.disabled = sel.value === ""; gomb.classList.toggle("opacity-50", gomb.disabled); });
  gomb.classList.toggle("opacity-50", gomb.disabled);
  gomb.addEventListener("click", () => {
    const ceg = sel ? cegek[Number(sel.value)] : cegek[0] || null;
    if (sel && sel.value === "") return;
    feldolgozasInditas(ceg);
  });
  hely.scrollIntoView({ behavior: "smooth", block: "center" });
}

async function feldolgozasInditas(ceg) {
  hiba(null);
  try {
    tolt(true, ceg ? `${ceg.cegnev} feldolgozása: dokumentumok olvasása, számítás…` : "Dokumentumok feldolgozása, számítás…");
    A.eredmeny = await postJson("/api/feldolgozas", ceg ? { sid: A.sid, ceg: ceg.mappa } : { sid: A.sid });
    frissit();
    const nyitott = (A.eredmeny.kerdesek || []).filter((k) => k.valasz === null || k.valasz === undefined);
    ugras(nyitott.length ? 2 : 3);
  } catch (e) { hiba(e.message); } finally { tolt(false); }
}

function feltoltesBeallit() {
  const dz = $("#dropzone");
  ["dragenter", "dragover"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("bg-emerald-100"); }));
  dz.addEventListener("dragleave", () => dz.classList.remove("bg-emerald-100"));
  dz.addEventListener("drop", async (e) => {
    e.preventDefault(); dz.classList.remove("bg-emerald-100");
    const parok = [];
    const items = [...(e.dataTransfer.items || [])];
    const bejegyzesek = items.map((it) => it.webkitGetAsEntry && it.webkitGetAsEntry()).filter(Boolean);
    if (bejegyzesek.length) { for (const be of bejegyzesek) await bejarBejegyzes(be, "", parok); }
    else for (const f of e.dataTransfer.files) parok.push([f, f.name]);
    feltolt(parok);
  });
  $("#mappa-input").addEventListener("change", (e) => feltolt([...e.target.files].map((f) => [f, f.webkitRelativePath || f.name])));
  $("#fajl-input").addEventListener("change", (e) => feltolt([...e.target.files].map((f) => [f, f.name])));
  $("#mintaceg-gomb").addEventListener("click", () => {
    const fd = new FormData(); fd.append("mintaceg", $("#mintaceg").value);
    feltoltesKuldes(fd, "Mintacég betöltése…", true);
  });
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
  hely.textContent = db ? `${db} válasz javítandó – a megjelölt mezőket javítsa, utána továbbléphet.` : "";
}

function rajzolKerdesek() {
  const kerdesek = A.eredmeny.kerdesek || [];
  const hely = $("#kerdesek");
  valaszHibakFrissit();
  if (!kerdesek.length) { hely.innerHTML = `<div class="p-5 bg-white rounded-2xl border">Minden adatot megtaláltunk a dokumentumokban, nincs kérdésünk. 🎉</div>`; return; }
  hely.innerHTML = kerdesek.map((k, i) => {
    const v = k.id in A.valaszok ? A.valaszok[k.id] : k.valasz;
    let bevitel;
    if (k.tipus === "igen_nem") {
      bevitel = `<div class="flex gap-3 mt-3">
        <button type="button" class="igen-nem ${v === true ? "valasztott-igen" : ""}" data-k="${esc(k.id)}" data-v="igen">Igen</button>
        <button type="button" class="igen-nem ${v === false ? "valasztott-nem" : ""}" data-k="${esc(k.id)}" data-v="nem">Nem</button></div>`;
    } else {
      const beirt = k.id in A.nyers ? A.nyers[k.id] : (v ?? "");
      bevitel = `<div class="flex items-center gap-3 mt-3">
        <input type="text" inputmode="${k.tipus === "egesz" ? "numeric" : "decimal"}" data-szam="${esc(k.id)}" data-tipus="${esc(k.tipus)}" value="${esc(beirt)}"
          aria-describedby="valasz-hiba-${esc(k.id)}" ${A.valaszHibak[k.id] ? 'aria-invalid="true"' : ""}
          class="text-xl w-48 border-2 ${A.valaszHibak[k.id] ? "border-red-500 bg-red-50" : "border-slate-300"} rounded-xl px-3 py-2" placeholder="pl. 0">
        <span class="text-lg text-slate-600">${esc(k.mertekegyseg || "")}</span></div>`;
    }
    bevitel += `<p id="valasz-hiba-${esc(k.id)}" class="valasz-hiba ${A.valaszHibak[k.id] ? "" : "hidden"}">${esc(A.valaszHibak[k.id] || "")}</p>`;
    const mezok = (k.mezok || []).map((id) => {
      const m = A.eredmeny.mezok.find((x) => x.id === id);
      return m ? `${esc(id)} ${esc(m.megnevezes)}` : esc(id);
    }).join(", ");
    return `<div class="p-5 bg-white rounded-2xl border border-slate-200">
      <p class="text-sm text-slate-500">${i + 1}. kérdés / ${kerdesek.length}</p>
      <p class="text-lg font-semibold">${esc(k.kerdes)}${fogalomJelek(k.kerdes)}</p>
      ${bevitel}
      <p class="text-xs text-slate-500 mt-2">Erre a mezőre kell: ${mezok}</p></div>`;
  }).join("");
  hely.querySelectorAll(".igen-nem").forEach((b) => b.addEventListener("click", () => {
    A.valaszok[b.dataset.k] = b.dataset.v === "igen";
    delete A.valaszHibak[b.dataset.k];
    rajzolKerdesek();
  }));
  hely.querySelectorAll("[data-szam]").forEach((inp) => inp.addEventListener("input", () => {
    const id = inp.dataset.szam;
    A.nyers[id] = inp.value;
    const e = szamValasz(inp.value, inp.dataset.tipus);
    if (e.ertek !== undefined) A.valaszok[id] = e.ertek; else delete A.valaszok[id];
    // a már megjelölt hiba gépelés közben eltűnik, ha a beírás jó lett
    if (A.valaszHibak[id] && !e.hiba) {
      delete A.valaszHibak[id];
      inp.classList.remove("border-red-500", "bg-red-50"); inp.classList.add("border-slate-300");
      inp.removeAttribute("aria-invalid");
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
  if (hianyzo.length && !confirm(`${hianyzo.length} kérdésre még nem válaszolt. Ezek a mezők üresen maradnak. Továbblép?`)) return;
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
  ok: ["allapot-ok", "✓ Rendben"],
  figyelmeztetes: ["allapot-figyelmeztetes", "⚠ Ellenőrizze"],
  kerdes: ["allapot-kerdes", "? Hiányzik"],
  kezi: ["allapot-kezi", "✎ Kézzel módosítva"],
};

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

function rajzolReferencia() {
  const ref = A.eredmeny.referencia;
  const jelzes = A.eredmeny.referencia_hiba;
  const hely = $("#referencia");
  hely.classList.toggle("hidden", !ref && !jelzes);
  if (!ref) {
    A.csakElteres = false;
    hely.innerHTML = jelzes ? `<div role="status">
      <p class="font-semibold text-amber-900">Összevetés a mintával nem végezhető el</p>
      <p class="mt-1 text-sm text-slate-700">${esc(jelzes.hiba)}</p>
      <p class="text-sm text-slate-700">Ellenőrizze a <code>fejlesztesi_referencia</code> mappában a(z) ${esc(jelzes.fajl)} fájlt, majd javítás után dolgozza fel újra a céget.</p>
    </div>` : "";
    return;
  }
  const db = ref.elteresek.length;
  if (!db) A.csakElteres = false;
  hely.innerHTML = `<div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <p class="font-semibold">Összevetés a mintával: ${ref.egyezik} / ${ref.osszes} mező egyezik · ${esc(huSzam(ref.pont, 2))} / 30 pont</p>
        <p class="text-sm text-slate-500">Fejlesztési referencia: ${esc(ref.fajl)}. A mintaértéket csak összehasonlításra mutatjuk, az adatokba nem kerül át.</p>
      </div>
      ${db ? `<label class="flex items-center gap-2 font-semibold cursor-pointer">
        <input type="checkbox" id="csak-elteres" class="w-5 h-5" ${A.csakElteres ? "checked" : ""}>
        Csak a mintától eltérők (${db})</label>` : `<span class="allapot allapot-ok">✓ Minden mező egyezik a mintával</span>`}
    </div>`;
  const kapcsolo = $("#csak-elteres");
  if (kapcsolo) kapcsolo.addEventListener("change", () => { A.csakElteres = kapcsolo.checked; rajzolEllenorzes(); });
}

// „Mit jelent ez nekem?” – szabályalapú, közérthető összefoglaló (app/osszefoglalo.py)
const MJ_STILUS = {
  fo: ["bg-emerald-50 border-emerald-400", "🎯"],
  figyel: ["bg-amber-50 border-amber-300", "⚠"],
  tipp: ["bg-sky-50 border-sky-300", "💡"],
  jo: ["bg-white border-emerald-200", "✓"],
  info: ["bg-white border-slate-200", "ⓘ"],
};
function mitJelentHtml(o) {
  if (!o || !(o.pontok || []).length) return "";
  return `<div class="bg-white rounded-2xl border-2 border-emerald-600 p-5 shadow-sm">
    <h3 class="text-xl font-bold text-emerald-800 mb-3">${esc(o.cim)}</h3>
    <div class="grid md:grid-cols-2 gap-3">${o.pontok.map((p) => {
      const [osztaly, ikon] = MJ_STILUS[p.tipus] || MJ_STILUS.info;
      return `<div class="p-4 rounded-xl border-2 ${osztaly} ${p.tipus === "fo" ? "md:col-span-2" : ""}">
        <p class="font-semibold">${ikon} ${esc(p.cim)}</p>
        <p class="mt-1 ${p.tipus === "fo" ? "text-lg" : ""}">${esc(p.szoveg)}</p>
        ${(p.mezok || []).length ? `<p class="text-xs text-slate-500 mt-2">Alapja: ${p.mezok.map(esc).join(", ")}</p>` : ""}
      </div>`;
    }).join("")}</div>
    <p class="text-xs text-slate-500 mt-3">${esc(o.megjegyzes)}</p></div>`;
}

// Ágazati benchmark – élő Eurostat-adat, jelzőlámpával (app/benchmark.py)
const LAMPA = {
  zold: ["bg-emerald-500", "text-emerald-800", "Átlag alatt"],
  sarga: ["bg-amber-400", "text-amber-800", "Átlag körül"],
  piros: ["bg-red-500", "text-red-800", "Átlag felett"],
};
function lampaHtml(aktiv) {
  return `<div class="flex flex-col gap-1 bg-slate-800 rounded-xl p-2" aria-label="${esc(LAMPA[aktiv][2])}">${["piros", "sarga", "zold"].map((s) =>
    `<span class="block w-5 h-5 rounded-full ${s === aktiv ? LAMPA[s][0] + " ring-2 ring-white" : "bg-slate-600"}"></span>`).join("")}</div>`;
}
function savHtml(m) {
  // 0 … 2× ágazati átlag skála; a függőleges vonal az átlag
  const poz = Math.min(m.arany / 2, 1) * 100;
  return `<div class="relative h-3 rounded-full mt-3" style="background:linear-gradient(90deg,#10b981 0%,#10b981 40%,#fbbf24 40%,#fbbf24 60%,#ef4444 60%,#ef4444 100%)">
      <span class="absolute top-[-4px] h-5 w-0.5 bg-slate-900" style="left:50%" title="ágazati átlag"></span>
      <span class="absolute top-[-6px] w-6 h-6 -ml-3 rounded-full bg-white border-4 border-slate-900" style="left:${poz}%" title="a cég"></span>
    </div>
    <div class="flex justify-between text-xs text-slate-500 mt-1"><span>0</span><span>ágazati átlag</span><span>2× átlag</span></div>`;
}
function benchmarkHtml(b) {
  return `<div class="bg-white rounded-2xl border-2 border-slate-300 p-5 shadow-sm">
    <h3 class="text-xl font-bold mb-1">Hogyan áll az ágazatához képest?</h3>
    <p class="text-sm text-slate-600 mb-4">Ágazat: <b>${esc(b.agazat.kod)}</b> – ${esc(b.agazat.nev)} · a cég fő tevékenysége: ${esc(b.agazat.teaor)}</p>
    <div class="grid md:grid-cols-2 gap-4">${b.mutatok.map((m) => `
      <div class="p-4 rounded-xl border-2 border-slate-200 flex gap-4 items-start">
        ${lampaHtml(m.lampa)}
        <div class="flex-1">
          <p class="font-semibold">${esc(m.nev)}</p>
          <p class="text-2xl font-bold ${LAMPA[m.lampa][1]}">${esc(LAMPA[m.lampa][2])}</p>
          <p class="mt-1">${esc(m.szoveg)}</p>
          ${savHtml(m)}
          <p class="text-xs text-slate-500 mt-2">Forrás: ${esc(m.forras)}</p>
        </div>
      </div>`).join("")}</div>
    <p class="text-xs text-slate-500 mt-3">${esc(b.megjegyzes)}</p></div>`;
}
async function benchmarkBetolt() {
  const hely = $("#benchmark");
  if (!A.sid) { hely.innerHTML = ""; return; }
  // újra kell kérni, ha a kézi javítás a kibocsátást vagy a létszámot érinti
  const kulcs = A.sid + "|" + (A.eredmeny.mezok || []).filter((m) => m.id === "G01" || m.id === "M01").map((m) => m.ertek).join("|");
  if (A.bench && A.bench.kulcs === kulcs) { hely.innerHTML = A.bench.html; return; }
  hely.innerHTML = `<div class="p-4 rounded-2xl border-2 border-dashed border-slate-300 text-slate-600">Ágazati összevetés lekérése az Eurostattól…</div>`;
  const sid = A.sid;
  let html;
  try {
    html = benchmarkHtml(await api(`/api/benchmark?sid=${encodeURIComponent(sid)}`));
  } catch (e) {
    html = `<div class="p-4 rounded-2xl border-2 border-slate-200 bg-slate-50 text-slate-600">Ágazati összevetés most nem érhető el: ${esc(e.message)}</div>`;
  }
  if (A.sid !== sid) return;
  A.bench = { kulcs, html };
  hely.innerHTML = html;
}

function rajzolEllenorzes() {
  const e = A.eredmeny;
  const mezok = e.mezok || [];
  const elteres = elteresek();
  rajzolReferencia();
  const db = (a) => mezok.filter((m) => m.allapot === a).length;
  $("#osszegzes").innerHTML = [
    ["allapot-ok", `${db("ok")} érték rendben`],
    ["allapot-figyelmeztetes", `${db("figyelmeztetes")} ellenőrizendő`],
    ["allapot-kerdes", `${db("kerdes")} hiányzik`],
    ["allapot-kezi", `${db("kezi")} kézzel módosítva`],
  ].filter(([, s]) => !s.startsWith("0 ")).map(([o, s]) => `<span class="allapot ${o} text-base px-4 py-2">${esc(s)}</span>`).join("");

  $("#mit-jelent").innerHTML = mitJelentHtml(e.osszefoglalo);
  benchmarkBetolt();

  const an = e.anomaliak || [];
  // több érintett dokumentum (pl. ütköző Excel-táblák) soronként, egyébként egy sor
  const dokumentumSorok = (s) => {
    const sorok = String(s || "").split("; ").map((x) => x.trim()).filter(Boolean);
    if (!sorok.length) return "";
    if (sorok.length === 1) return `<p class="text-sm text-amber-800 mt-1">Dokumentum: ${esc(sorok[0])}</p>`;
    return `<ul class="text-sm text-amber-800 mt-1 list-disc pl-5 space-y-0.5">${sorok.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;
  };
  const nev = (id) => (mezok.find((m) => m.id === id) || {}).megnevezes || "";
  $("#anomaliak").innerHTML = an.length ? `<h3 class="text-lg font-bold">Ezekre figyeljen (${an.length})</h3>` + an.map((a, i) =>
    `<div id="jelzes-${i}" class="p-4 rounded-2xl bg-amber-50 border-2 border-amber-300">
      <p class="font-semibold text-amber-900">⚠ ${esc(a.leiras)}</p>
      ${dokumentumSorok(a.dokumentum)}
      ${(a.mezok || []).length
        ? `<div class="mt-2 flex flex-wrap items-center gap-2 text-sm text-amber-900"><span>Érintett mutató:</span>${a.mezok.map((id) =>
            `<button type="button" data-mutat="${esc(id)}" class="gomb gomb-masodlagos gomb-kicsi" title="A mutató megnyitása a forrásokkal">${esc(id)} ${esc(nev(id))} →</button>`).join("")}</div>`
        : `<p class="text-sm text-amber-800 mt-2">Ehhez a jelzéshez nem tartozik egyértelműen egy mutató. Nézze át a megnevezett dokumentumot vagy adatot.</p>`}
      <p class="text-xs text-amber-700 mt-1">Kód: ${esc(a.kod)}</p></div>`).join("") : "";
  $("#anomaliak").querySelectorAll("[data-mutat]").forEach((b) => b.addEventListener("click", () => mutatMegnyit(b.dataset.mutat)));

  const temak = (A.meta && A.meta.temak) || [];
  $("#temak").innerHTML = temak.map((t) => {
    const sajat = mezok.filter((m) => m.id.startsWith(t.elotag) && (!A.csakElteres || elteres.has(m.id)));
    if (!sajat.length) return "";
    return `<div class="bg-white rounded-2xl border border-slate-200 overflow-hidden">
      <h3 class="text-lg font-bold px-4 py-3 bg-slate-100">${esc(t.nev)} <span class="text-sm font-normal text-slate-500">(VSME ${esc(t.vsme)})</span></h3>
      <table class="w-full table-fixed"><colgroup><col><col class="w-32"><col class="w-40"><col class="w-44"><col class="w-36"></colgroup><tbody>${sajat.map((m) => sorHtml(m, elteres.get(m.id))).join("")}</tbody></table></div>`;
  }).join("");
  $("#temak").querySelectorAll("[data-nyit]").forEach((b) => b.addEventListener("click", () => {
    const id = b.dataset.nyit;
    A.nyitott.has(id) ? A.nyitott.delete(id) : A.nyitott.add(id);
    rajzolEllenorzes();
  }));
  $("#temak").querySelectorAll("[data-jelzes]").forEach((b) => b.addEventListener("click", () => {
    const cel = $(`#jelzes-${b.dataset.jelzes}`);
    if (cel) { cel.scrollIntoView({ behavior: "smooth", block: "center" }); kiemel(cel); }
  }));
  $("#temak").querySelectorAll("[data-ugras]").forEach((b) => b.addEventListener("click", () => ugras(Number(b.dataset.ugras))));
  $("#temak").querySelectorAll("form[data-modosit]").forEach((f) => f.addEventListener("submit", modosit));
  $("#temak").querySelectorAll("[data-visszaallit]").forEach((b) => b.addEventListener("click", () => visszaallit(b.dataset.visszaallit)));

  $("#doklista").innerHTML = (e.dokumentumok || []).map((d) => {
    const mod = { json: "cégadatok", pdf_szoveg: "PDF-szöveg", ocr: "szkennelt kép – szövegfelismerés (OCR)", llm: "AI-modell olvasta", excel: "Excel", "kihagyva (másolat)": "Excel – tartalmilag azonos másolat, kihagytuk" }[d.feldolgozas] || d.feldolgozas || "";
    return `<li>📄 ${esc(d.dokumentum)} <span class="text-slate-500">– ${esc(mod)}${d.szkennelt ? " · szkennelt" : ""}</span></li>`;
  }).join("") || "<li>–</li>";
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

// Jelzés → mutató: a sor megnyitása (a „Csak eltérők” szűrő kikapcsolásával, ha elrejtené), görgetés, kiemelés
function kiemel(el) {
  el.classList.add("kiemelt");
  setTimeout(() => el.classList.remove("kiemelt"), 2200);
}
function mutatMegnyit(id) {
  if (A.csakElteres && !elteresek().has(id)) A.csakElteres = false;
  A.nyitott.add(id);
  rajzolEllenorzes();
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
    ? `<span class="allapot allapot-elteres mt-1">≠ Eltér a mintától</span>`
    : `<span class="allapot allapot-kerdes mt-1">Nem összevethető</span>`;
  const jelzesek = (A.eredmeny.anomaliak || []).map((a, i) => [a, i]).filter(([a]) => (a.mezok || []).includes(m.id));
  const jelzesJel = jelzesek.map(([a, i]) =>
    `<button type="button" data-jelzes="${i}" class="allapot allapot-figyelmeztetes" title="${esc(a.leiras)}">⚠ Jelzés</button>`).join("");
  let sor = `<tr id="sor-${esc(m.id)}" class="border-t border-slate-100 ${m.allapot === "figyelmeztetes" ? "bg-amber-50" : ""}">
    <td class="p-3"><span class="text-xs text-slate-400 mr-1">${esc(m.id)}</span>${esc(m.megnevezes)}${fogalomJelek(m.megnevezes)}
      ${m.megjegyzes ? `<div class="text-xs text-amber-800 mt-1">${esc(m.megjegyzes)}</div>` : ""}</td>
    <td class="p-3 text-right font-semibold text-lg whitespace-nowrap">${esc(ertekSzoveg(m))}${mintaHtml(m, elt)}</td>
    <td class="p-3 text-slate-600 text-sm">${esc(egyseg)}</td>
    <td class="p-3"><div class="flex flex-col items-start gap-1"><span class="allapot ${ao}">${esc(as)}</span>${eltJel}${jelzesJel}</div></td>
    <td class="p-3 text-right"><button data-nyit="${esc(m.id)}" class="gomb gomb-masodlagos gomb-kicsi">${nyitott ? "Bezár" : "Honnan jön?"}</button></td></tr>`;
  if (nyitott) sor += `<tr><td colspan="5" class="px-4 pb-4 bg-slate-50">${elteresTeendo(m, elt)}${reszletHtml(m)}</td></tr>`;
  return sor;
}

function elteresTeendo(m, elt) {
  if (!elt || !elt.osszevetheto) return "";
  const teendo = kerdesbolJon(m.id)
    ? `Az érték a cégvezető válaszából származik. Ha a válasz hibás, módosítsa a 2. lépésben, és mentse újra – az összevetés frissül.
       <button type="button" data-ugras="2" class="gomb gomb-masodlagos gomb-kicsi ml-2">Vissza a kérdésekhez</button>`
    : `Ellenőrizze a forrásdokumentumokat és a számítást lent. Ha a dokumentum alapján az érték hibás, javítsa kézzel, indoklással.`;
  return `<div class="mt-3 p-3 rounded-xl bg-orange-50 border border-orange-200 text-sm">
    <p class="font-semibold text-orange-900">Számolt érték: ${esc(mintaSzoveg(m, m.ertek))} · Minta: ${esc(mintaSzoveg(m, elt.minta))}</p>
    <p class="text-orange-900 mt-1">${teendo}</p>
    <p class="text-xs text-orange-800 mt-1">Az eltérés önmagában nem bizonyít hibát, a mintaértéket ne vegye át ellenőrzés nélkül.</p></div>`;
}

function reszletHtml(m) {
  const forr = m.forrasok || [];
  const lista = forr.length ? forr.map((f) => `<li class="py-1">📄 <b>${esc(f.dokumentum)}</b>
      ${f.reszlet ? `<div class="forras-reszlet text-sm mt-1">${esc(f.reszlet)}</div>` : ""}
      ${f.ertek !== null && f.ertek !== undefined && f.ertek !== "" ? `<span class="text-xs text-slate-500">→ ${esc(typeof f.ertek === "number" ? huSzam(f.ertek, 3).replace(/,?0+$/, "") : f.ertek)} ${esc(f.egyseg || "")}</span>` : ""}</li>`).join("")
    : `<li class="text-slate-500">Nincs dokumentumforrás${m.allapot === "kerdes" ? " – válaszoljon a 2. lépés kérdésére" : ""}.</li>`;
  const bevitel = m.tipus === "logikai"
    ? `<select name="ertek" class="border-2 border-slate-300 rounded-lg px-2 py-2"><option value="igen" ${m.ertek === true ? "selected" : ""}>igen</option><option value="nem" ${m.ertek === false ? "selected" : ""}>nem</option></select>`
    : `<input name="ertek" inputmode="decimal" class="border-2 border-slate-300 rounded-lg px-2 py-2 w-36" value="${m.ertek === null || m.ertek === undefined ? "" : String(m.ertek).replace(".", ",")}"> <span>${esc(m.mertekegyseg)}</span>`;
  return `<div class="grid md:grid-cols-2 gap-4 pt-3">
    <div>
      <p class="font-semibold">Hogyan számoltuk?</p>
      <p class="text-sm bg-white border rounded-lg p-2 mt-1">${esc(m.keplet || "–")}</p>
      <p class="font-semibold mt-3">Forrásdokumentumok (${forr.length})</p>
      <ul class="text-sm mt-1 max-h-72 overflow-y-auto">${lista}</ul>
      <p class="text-xs text-slate-500 mt-2">Pontos (kerekítetlen) érték: ${esc(m.ertek === null || m.ertek === undefined ? "–" : String(m.ertek).replace(".", ","))} · Jelentésben: ${esc(m.hivatkozas || "")}</p>
    </div>
    <form data-modosit="${esc(m.id)}" class="bg-white border rounded-xl p-3 self-start">
      <p class="font-semibold">Javítás kézzel</p>
      <p class="text-xs text-slate-500 mb-2">A javítás a forrásnál „kézzel módosítva” jelöléssel, az Ön indoklásával jelenik meg. Az ebből számolt összegeket nem számolja újra – azokat is javítsa, ha kell.</p>
      <div class="flex items-center gap-2">${bevitel}</div>
      <input name="megjegyzes" required class="mt-2 w-full border-2 border-slate-300 rounded-lg px-2 py-2" placeholder="Miért módosítja? (kötelező)">
      <div class="mt-2 flex gap-2"><button class="gomb gomb-fo gomb-kicsi">Mentés</button>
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

// ---------------------------------------------------------------- 4. letöltés
function rajzolLetoltes() {
  const url = { pdf: "/api/export/pdf", kerdoiv: "/api/export/kerdoiv?formatum=pdf", "kerdoiv-xlsx": "/api/export/kerdoiv?formatum=xlsx", json: "/api/export/json", csv: "/api/export/csv" };
  document.querySelectorAll("[data-export]").forEach((a) => {
    const u = url[a.dataset.export];
    a.href = `${u}${u.includes("?") ? "&" : "?"}sid=${encodeURIComponent(A.sid)}`;
  });
  $("#kerdoiv-elonezet").innerHTML = (A.eredmeny.kerdoiv || []).map((s) => `<tr class="border-t border-slate-100">
    <td class="p-2 text-slate-500">${esc(s.id)}</td><td class="p-2">${esc(s.kerdes)}</td>
    <td class="p-2 font-semibold whitespace-nowrap">${esc(s.valasz)} ${s.valasz !== "nincs adat" && !["igen", "nem"].includes(s.valasz) ? esc(s.mertekegyseg || "") : ""}${s.kezi ? " ✎" : ""}</td>
    <td class="p-2 text-xs text-slate-500">${esc(s.forras)}</td></tr>`).join("");
  $("#sablon-nev").textContent = (A.meta && A.meta.kerdoiv_sablon) || "";
}

// ---------------------------------------------------------------- indulás
// Személyre szabott fejléc: melyik cég ESG-asszisztense vagyok (a számlák vevő-neve alapján)
function fejlec() {
  const ceg = A.eredmeny && A.eredmeny.ceg;
  const nev = ceg && ceg.cegnev;
  const sz = (ceg && ceg.szamlak_szerint) || {};
  if (!nev) {
    $("#fejlec-cim").textContent = "ESG-asszisztens KKV-knak";
    $("#fejlec-alcim").textContent = "VSME-jelentés és beszállítói kérdőív a cég saját dokumentumaiból";
    document.title = "ESG-asszisztens KKV-knak";
    return;
  }
  const nevelo = /^[aáeéiíoóöőuúüű]/i.test(nev) ? "Az" : "A";
  $("#fejlec-cim").textContent = `${nevelo} ${nev} ESG-asszisztense vagyok`;
  $("#fejlec-alcim").textContent = sz.szamlak
    ? `${sz.szamlak} számla és kivonat vevőjeként azonosítottam` +
      (sz.cegnev && sz.cegnev !== nev ? ` (a számlákon: ${sz.cegnev})` : "") +
      " · VSME-jelentés és beszállítói kérdőív"
    : "VSME-jelentés és beszállítói kérdőív a cég saját dokumentumaiból";
  document.title = `${nev} – ESG-asszisztens`;
}

function frissit() {
  fejlec();
  $("#demo").classList.toggle("hidden", !(A.eredmeny && A.eredmeny._demo));
  const figy = (A.eredmeny && A.eredmeny.feltoltes_figyelmeztetesek) || [];
  $("#feltoltes-figyelem").classList.toggle("hidden", !figy.length);
  $("#feltoltes-figyelem").innerHTML = figy.map((f) => `<p>⚠ <b>Hiányos feltöltés:</b> ${esc(f)}</p>`).join("")
    + (figy.length ? `<button type="button" data-ugras="1" class="gomb gomb-masodlagos gomb-kicsi mt-2">Új feltöltés</button>` : "");
  $("#feltoltes-figyelem").querySelectorAll("[data-ugras]").forEach((b) => b.addEventListener("click", () => ugras(1)));
  aiChip();
  document.querySelectorAll("#lepesek .lepes").forEach((b) => { b.disabled = !lepesElerheto(Number(b.dataset.lepes)); });
}

async function indul() {
  A.metaIgeret = api("/api/meta");
  feltoltesBeallit();
  document.querySelectorAll("#lepesek .lepes").forEach((b) => b.addEventListener("click", () => ugras(Number(b.dataset.lepes))));
  document.querySelectorAll("[data-ugras]").forEach((b) => b.addEventListener("click", () => ugras(Number(b.dataset.ugras))));
  $("#valasz-gomb").addEventListener("click", valaszokKuld);
  try {
    A.meta = await A.metaIgeret;
    $("#mintaceg").innerHTML = A.meta.mintacegek.map((c) => `<option value="${esc(c.mappa)}">${esc(c.cegnev)}</option>`).join("");
  } catch (e) { hiba(e.message); }
  // korábbi munkamenet folytatása
  const sid = olvas("esg_sid");
  if (sid) {
    try { A.eredmeny = await api(`/api/eredmeny?sid=${encodeURIComponent(sid)}`); A.sid = sid; } catch { tarol("esg_sid", null); }
  }
  frissit();
  const nyitott = A.eredmeny ? (A.eredmeny.kerdesek || []).filter((k) => k.valasz === null || k.valasz === undefined).length : 0;
  ugras(!A.eredmeny ? 1 : nyitott ? 2 : 3);
}
indul();
