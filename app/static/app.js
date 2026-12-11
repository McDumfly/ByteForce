// ESG-asszisztens – egyoldalas felület (vanilla JS, külső függőség nélkül).
// Lépések: 1. dokumentumok → 2. kérdések → 3. ellenőrzés → 4. jóváhagyás és letöltés.
// A „Teendők” sáv végig mutatja, mi hiányzik és hol; a Kalauz az első indításkor bemutatja a folyamatot.
"use strict";

const A = {
  sid: null, eredmeny: null, meta: null, lepes: 1,
  valaszok: {}, kerdesIdx: 0, listaNezet: false, szuro: "mind",
  naplo: null, hozzajarulas: null,
};
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ikon = (n, cls = "") => `<svg class="${cls}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
const MOZGAS = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const varj = (ms) => new Promise((ok) => setTimeout(ok, MOZGAS ? ms : 0));

// ---------------------------------------------------------------- segédek
function huSzam(x, d) {
  if (x === null || x === undefined || x === "") return "–";
  return new Intl.NumberFormat("hu-HU", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }).format(x);
}
function ertekSzoveg(m) {
  if (m.ertek === null || m.ertek === undefined) return null;
  if (m.tipus === "logikai") return m.ertek ? "igen" : "nem";
  return huSzam(m.ertek, m.tizedes);
}
function tarol(k, v) { try { v === null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch { /* privát mód */ } }
function olvas(k) { try { return localStorage.getItem(k); } catch { return null; } }
function hirdet(szoveg) { const h = $("#hirdeto"); h.textContent = ""; setTimeout(() => { h.textContent = szoveg; }, 60); }

async function api(url, opciok = {}) {
  const r = await fetch(url, { credentials: "same-origin", ...opciok });
  let adat = null;
  try { adat = await r.json(); } catch { /* nem JSON */ }
  if (!r.ok) throw new Error((adat && (adat.hiba || adat.detail)) || `A szerver hibát jelzett (${r.status}).`);
  return adat;
}
const postJson = (url, body) => api(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
function postForm(url, mezok) {
  const fd = new FormData();
  fd.append("sid", A.sid);
  for (const [k, v] of Object.entries(mezok)) fd.append(k, v);
  return api(url, { method: "POST", body: fd });
}

// ---------------------------------------------------------------- értesítések
function toast(szoveg, tipus = "ok", ido = 4200) {
  const t = document.createElement("div");
  t.className = `toast ${tipus === "hiba" ? "hiba" : ""}`;
  t.setAttribute("role", tipus === "hiba" ? "alert" : "status");
  t.innerHTML = `${ikon(tipus === "hiba" ? "alert" : "check-circle")}<span>${esc(szoveg)}</span><button type="button" aria-label="Értesítés bezárása">${ikon("x")}</button>`;
  const el = () => { t.classList.add("ki"); setTimeout(() => t.remove(), 300); };
  t.querySelector("button").addEventListener("click", el);
  $("#toastok").append(t);
  setTimeout(el, tipus === "hiba" ? ido * 2 : ido);
}
const hiba = (e) => toast(e && e.message ? e.message : String(e), "hiba");

function megerosit({ cim, szoveg, igen = "Igen", nem = "Mégse", veszely = false }) {
  const d = $("#megerosit");
  $("#megerosit-cim").textContent = cim;
  $("#megerosit-szoveg").textContent = szoveg;
  const g = $("#megerosit-igen");
  g.textContent = igen;
  g.className = `gomb ${veszely ? "gomb-veszely" : "gomb-fo"}`;
  d.querySelector('button[value="nem"]').textContent = nem;
  d.returnValue = "";
  d.showModal();
  return new Promise((ok) => d.addEventListener("close", () => ok(d.returnValue === "igen"), { once: true }));
}

// ---------------------------------------------------------------- töltőképernyő (lépésenkénti visszajelzéssel)
const tolto = { idozito: null };
function toltBe(cim, lepesek) {
  const t = $("#tolto");
  $("#tolto-szoveg").textContent = cim;
  $("#tolto-lepesek").innerHTML = (lepesek || []).map((l, i) => `<li data-i="${i}"><i>${ikon("check")}</i>${esc(l)}</li>`).join("");
  t.hidden = false;
  document.body.classList.add("zarva");
  toltLepes(0);
}
function toltLepes(n) {
  $$("#tolto-lepesek li").forEach((li, i) => { li.classList.toggle("kesz", i < n); li.classList.toggle("most", i === n); });
}
function toltAuto(tol, ig, ms = 1300) {
  clearInterval(tolto.idozito);
  let n = tol;
  toltLepes(n);
  tolto.idozito = setInterval(() => { if (n < ig) toltLepes(++n); else clearInterval(tolto.idozito); }, ms);
}
async function toltKi(sikeres = true) {
  clearInterval(tolto.idozito);
  if (sikeres && $$("#tolto-lepesek li").length) { toltLepes(99); await varj(450); }
  $("#tolto").hidden = true;
  if (!$$("dialog[open]").length) document.body.classList.remove("zarva");
}
async function futtat(cim, fn, lepesek) {
  toltBe(cim, lepesek);
  try { const r = await fn(); await toltKi(true); return r; } catch (e) { await toltKi(false); hiba(e); return null; }
}

// ---------------------------------------------------------------- oldalpanelek (dialog)
function fiokNyit(d) {
  if (d.open) return;
  d.classList.remove("zar");
  d.showModal();
  document.body.classList.add("zarva");
}
function fiokZar(d) {
  if (!d.open) return;
  if (!MOZGAS || !d.classList.contains("fiok")) { d.close(); return; }
  d.classList.add("zar");
  d.addEventListener("animationend", () => { d.classList.remove("zar"); d.close(); }, { once: true });
}
function dialogusokBeallit() {
  $$("dialog").forEach((d) => {
    d.addEventListener("cancel", (e) => { if (d.classList.contains("fiok")) { e.preventDefault(); fiokZar(d); } });
    d.addEventListener("close", () => { if (!$$("dialog[open]").length && $("#tolto").hidden) document.body.classList.remove("zarva"); });
    d.addEventListener("click", (e) => { if (e.target === d && d.classList.contains("fiok")) fiokZar(d); });
    $$("[data-bezar]", d).forEach((b) => b.addEventListener("click", () => fiokZar(d)));
  });
}

// ---------------------------------------------------------------- mozgás-segédek
function szamlal(el, cel, ms = 1100) {
  if (!MOZGAS) { el.textContent = huSzam(cel); return; }
  const kezd = Number(el.dataset.ertek || 0), t0 = performance.now();
  el.dataset.ertek = cel;
  const lep = (t) => {
    const p = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - p, 3);
    el.textContent = huSzam(Math.round(kezd + (cel - kezd) * e));
    if (p < 1) requestAnimationFrame(lep);
  };
  requestAnimationFrame(lep);
}
function konfetti() {
  if (!MOZGAS) return;
  const k = document.createElement("div");
  k.className = "konfetti";
  const szinek = ["#0b6b4f", "#12916b", "#a7d7bf", "#f0c75e", "#5b3cc4", "#1d4ed8"];
  for (let i = 0; i < 90; i++) {
    const c = document.createElement("i");
    c.style.left = `${Math.random() * 100}%`;
    c.style.background = szinek[i % szinek.length];
    c.style.setProperty("--dx", `${(Math.random() - .5) * 260}px`);
    c.style.setProperty("--r", `${360 + Math.random() * 720}deg`);
    c.style.setProperty("--t", `${1.8 + Math.random() * 1.6}s`);
    c.style.animationDelay = `${Math.random() * .4}s`;
    k.append(c);
  }
  document.body.append(k);
  setTimeout(() => k.remove(), 4200);
}
function hullam(e) {
  const g = e.target.closest(".gomb");
  if (!g) return;
  const r = g.getBoundingClientRect();
  g.style.setProperty("--x", `${e.clientX - r.left}px`);
  g.style.setProperty("--y", `${e.clientY - r.top}px`);
  g.classList.add("hullam");
  requestAnimationFrame(() => requestAnimationFrame(() => g.classList.remove("hullam")));
}
function villantat(el) {
  if (!el) return;
  el.scrollIntoView({ behavior: MOZGAS ? "smooth" : "auto", block: "center" });
  el.classList.remove("villan"); void el.offsetWidth; el.classList.add("villan");
  setTimeout(() => el.classList.remove("villan"), 1900);
}

// ---------------------------------------------------------------- fogalomtár-buborékok (WCAG 1.4.13: Esc-pel bezárható)
function fogalomJelek(szoveg) {
  const f = (A.meta && A.meta.fogalmak) || {};
  return Object.keys(f).filter((k) => szoveg && szoveg.includes(k))
    .map((k) => `<button type="button" class="fogalom" data-fogalom="${esc(k)}" aria-label="Mit jelent: ${esc(k)}? ${esc(f[k])}">?</button>`).join("");
}
let buborek = null;
function buborekMutat(gomb) {
  buborekRejt();
  const k = gomb.dataset.fogalom, f = (A.meta && A.meta.fogalmak) || {};
  buborek = document.createElement("div");
  buborek.className = "buborek";
  buborek.setAttribute("role", "tooltip");
  buborek.innerHTML = `<b>${esc(k)}</b>: ${esc(f[k])}`;
  document.body.append(buborek);
  const r = gomb.getBoundingClientRect(), b = buborek.getBoundingClientRect();
  const x = Math.max(12, Math.min(window.innerWidth - b.width - 12, r.left + r.width / 2 - b.width / 2));
  const y = r.top - b.height - 10 > 8 ? r.top - b.height - 10 : r.bottom + 10;
  buborek.style.left = `${x + window.scrollX}px`;
  buborek.style.top = `${y + window.scrollY}px`;
}
function buborekRejt() { if (buborek) { buborek.remove(); buborek = null; } }
function fogalmakBeallit() {
  document.addEventListener("mouseover", (e) => { const g = e.target.closest(".fogalom"); if (g) buborekMutat(g); });
  document.addEventListener("mouseout", (e) => { if (e.target.closest(".fogalom")) buborekRejt(); });
  document.addEventListener("focusin", (e) => { const g = e.target.closest && e.target.closest(".fogalom"); if (g) buborekMutat(g); else buborekRejt(); });
  document.addEventListener("click", (e) => { const g = e.target.closest(".fogalom"); if (g) { e.stopPropagation(); buborek ? buborekRejt() : buborekMutat(g); } }, true);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") buborekRejt(); });
  window.addEventListener("scroll", buborekRejt, { passive: true });
}

// ---------------------------------------------------------------- állapot-számítások (mi hiányzik?)
function nyitottKerdesek() {
  return (A.eredmeny?.kerdesek || []).filter((k) => !(k.id in A.valaszok) && (k.valasz === null || k.valasz === undefined));
}
function mezoDb(allapot) { return (A.eredmeny?.mezok || []).filter((m) => m.allapot === allapot).length; }
function keszultseg() {
  const m = A.eredmeny?.mezok || [];
  return m.length ? Math.round(100 * m.filter((x) => x.ertek !== null && x.ertek !== undefined).length / m.length) : 0;
}
function anomaliakAtnezve() { return !!(A.sid && olvas(`esg_atnezve_${A.sid}`)); }
function letoltve() { return !!(A.sid && olvas(`esg_letoltve_${A.sid}`)); }

function teendok() {
  const e = A.eredmeny;
  if (!e) return [];
  const nyitott = nyitottKerdesek();
  // a nyitott kérdésekhez tartozó mezőket a kérdés-tétel már lefedi – ne számoljuk kétszer
  const kerdesMezok = new Set(nyitott.flatMap((k) => k.mezok || []));
  const hianyMezo = (e.mezok || []).filter((m) => m.allapot === "kerdes" && !kerdesMezok.has(m.id));
  const figy = (e.anomaliak || []).length + mezoDb("figyelmeztetes");
  const t = [];
  t.push({ kesz: true, cim: "Dokumentumok feltöltve", al: `${(e.dokumentumok || []).length} fájl feldolgozva`, ikon: "folder", lepes: 1 });
  t.push(nyitott.length
    ? { kesz: false, tipus: "hiany", cim: `${nyitott.length} kérdés vár válaszra`, al: "Kb. 10 másodperc kérdésenként", ikon: "help", tennivalo: "Válaszolok a kérdésekre", akcio: () => { ugras(2); kerdesUgras(nyitott[0].id); } }
    : { kesz: true, cim: "Kérdések megválaszolva", ikon: "help", lepes: 2 });
  if (hianyMezo.length) {
    t.push({ kesz: false, tipus: "hiany", cim: `${hianyMezo.length} adat hiányzik a jelentésből`, al: hianyMezo.slice(0, 2).map((m) => m.megnevezes).join(", ") + (hianyMezo.length > 2 ? "…" : ""), ikon: "alert",
      tennivalo: "Megmutatom, hol hiányzik", akcio: () => { A.szuro = "kerdes"; ugras(3); setTimeout(() => villantat($(`#sor-${hianyMezo[0].id}`)), 350); } });
  }
  if (figy) {
    t.push(anomaliakAtnezve()
      ? { kesz: true, cim: "Észrevételek átnézve", ikon: "eye", lepes: 3 }
      : { kesz: false, tipus: "figy", cim: `${figy} észrevétel átnézése`, al: "Pl. hiányzó vagy helyesbítő számla", ikon: "eye", tennivalo: "Átnézem az észrevételeket", akcio: () => { ugras(3); setTimeout(() => villantat($("#anomaliak .anomalia-blokk")), 350); } });
  }
  t.push(e.jovahagyas
    ? { kesz: true, cim: "Jóváhagyva", al: `${e.jovahagyas.nev}`, ikon: "shield", lepes: 4 }
    : { kesz: false, tipus: "figy", cim: "Jóváhagyás", al: "Nevével igazolja, hogy átnézte", ikon: "shield", tennivalo: "Jóváhagyom a számokat", akcio: () => { ugras(4); setTimeout(() => { villantat($("#jovahagyas .jovahagy")); const n = $("#j-nev"); if (n) n.focus({ preventScroll: true }); }, 350); } });
  t.push(letoltve()
    ? { kesz: true, cim: "Jelentés letöltve", ikon: "download", lepes: 4 }
    : { kesz: false, tipus: "figy", cim: "Jelentés letöltése", al: "PDF, kérdőív, gépi formátum", ikon: "download", tennivalo: "Letöltöm a jelentést", akcio: () => { ugras(4); setTimeout(() => villantat($("#letoltesek .letolt")), 350); } });
  return t;
}

function rajzolTeendok() {
  const sav = $("#teendo-sav"), van = !!A.eredmeny;
  sav.hidden = !van;
  $(".elrendezes").classList.toggle("van-sav", van);
  if (!van) return;
  const t = teendok(), kesz = t.filter((x) => x.kesz).length;
  $("#teendo-csik").style.width = `${Math.round(100 * kesz / t.length)}%`;
  $("#teendo-osszeg").textContent = kesz === t.length ? "Minden kész! 🎉" : `${kesz} / ${t.length} kész · ${t.length - kesz} teendő maradt`;
  $("#teendo-lista").innerHTML = t.map((x, i) => {
    const tartalom = `<span class="t-ikon">${ikon(x.kesz ? "check" : x.ikon)}</span><span><b>${esc(x.cim)}</b>${x.al ? `<span class="kicsi">${esc(x.al)}</span>` : ""}</span>`;
    const stilus = `style="animation-delay:${i * 40}ms"`;
    return x.kesz || !x.akcio
      ? `<li><div class="teendo-elem kesz" ${stilus}>${tartalom}<span class="sr-only">(kész)</span></div></li>`
      : `<li><button type="button" class="teendo-elem ${x.tipus}" data-t="${i}" ${stilus}>${tartalom}</button></li>`;
  }).join("");
  $$("#teendo-lista [data-t]").forEach((b) => b.addEventListener("click", () => t[Number(b.dataset.t)].akcio()));
  const kov = t.find((x) => !x.kesz);
  $("#kovetkezo").innerHTML = kov
    ? `<p>Most ezt tegye</p><b>${esc(kov.cim)}</b><button type="button" class="gomb" id="kov-gomb">${esc(kov.tennivalo)}${ikon("arrow-right")}</button>`
    : `<p>Kész</p><b>A jelentés elkészült és jóvá van hagyva. Szép munka!</b>`;
  const kg = $("#kov-gomb"); if (kg) kg.addEventListener("click", kov.akcio);

  // jelvények a lépéssávon
  const jel = (n, szoveg, szin) => { const j = $(`[data-jel="${n}"]`); j.hidden = !szoveg; j.textContent = szoveg || ""; j.className = `lepes-jel ${szin || ""}`; j.setAttribute("aria-label", szoveg ? `${szoveg} teendő` : ""); };
  const nyit = nyitottKerdesek().length;
  jel(2, nyit ? String(nyit) : "", "");
  const h3 = mezoDb("kerdes") + (anomaliakAtnezve() ? 0 : (A.eredmeny.anomaliak || []).length);
  jel(3, h3 ? String(h3) : "", mezoDb("kerdes") ? "" : "sarga");
  jel(4, A.eredmeny.jovahagyas ? "" : "!", "sarga");
}

// ---------------------------------------------------------------- lépések
function lepesElerheto(n) { return n === 1 || !!A.eredmeny; }
function lepesKesz(n) {
  if (!A.eredmeny) return false;
  if (n === 1) return true;
  if (n === 2) return nyitottKerdesek().length === 0;
  if (n === 3) return mezoDb("kerdes") === 0 && A.lepes > 3;
  if (n === 4) return !!A.eredmeny.jovahagyas && letoltve();
  return false;
}
async function ugras(n, { fokusz = true } = {}) {
  if (!lepesElerheto(n)) return;
  const regi = $(`#lepes-${A.lepes}`);
  if (A.lepes !== n && regi && !regi.hidden && MOZGAS) { regi.classList.add("kilep"); await varj(180); regi.classList.remove("kilep"); }
  A.lepes = n;
  for (let i = 1; i <= 4; i++) $(`#lepes-${i}`).hidden = i !== n;
  $$("#lepesek .lepes").forEach((b) => {
    const i = Number(b.dataset.lepes);
    b.classList.toggle("aktiv", i === n);
    b.classList.toggle("kesz", i !== n && lepesKesz(i));
    b.disabled = !lepesElerheto(i);
    if (i === n) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
  });
  $("#lepes-csik-toltes").style.width = `${(n - 1) * 33.34 + (lepesKesz(n) ? 33.33 : 12)}%`;
  if (n === 1) rajzolFeltoltes();
  if (n === 2) rajzolKerdesek();
  if (n === 3) rajzolEllenorzes();
  if (n === 4) rajzolLetoltes();
  rajzolTeendok();
  window.scrollTo({ top: 0, behavior: MOZGAS ? "smooth" : "auto" });
  if (fokusz) { const c = $(`#c${n}`); c.setAttribute("tabindex", "-1"); c.focus({ preventScroll: true }); }
  tarol("esg_lepes", String(n));
}

// ---------------------------------------------------------------- 1. feltöltés
const KATEGORIAK = [
  ["cegadatok", "Cégadatok (00_cegadatok.json)", "book"],
  ["villamos_energia", "Villanyszámlák", "bolt"],
  ["foldgaz", "Gázszámlák", "cloud"],
  ["tavho", "Távhőszámlák", "cloud"],
  ["viz", "Vízszámlák", "drop"],
  ["uzemanyag", "Üzemanyag-kivonatok", "receipt"],
  ["pb_gaz", "PB-gáz (palack, targonca)", "receipt"],
  ["flotta", "Járműflotta (Excel)", "receipt"],
  ["hr", "Bérszámfejtés, létszám (Excel)", "people"],
  ["baleset", "Munkabaleseti nyilvántartás", "hardhat"],
  ["hulladek", "Hulladék-nyilvántartás", "recycle"],
  ["napelem", "Napelemes termelés", "bolt"],
];
const MINTA_SZIN = ["#0b6b4f", "#1d4ed8", "#b45309", "#5b3cc4"];

function rajzolFeltoltes() {
  const dok = A.eredmeny?.dokumentumok || [];
  const db = {};
  dok.forEach((d) => { db[d.tipus] = (db[d.tipus] || 0) + 1; });
  $("#dok-ellenorzo").innerHTML = KATEGORIAK.map(([k, n, i]) => {
    const van = db[k] || 0, ism = !!A.eredmeny;
    const all = !ism ? "" : van ? "megvan" : "hianyzik";
    const jel = !ism ? "" : van ? `<span class="dok-db">${van} db</span>` : `<span class="dok-db">nem találtuk</span>`;
    return `<li class="${all}"><span class="dok-ikon">${ikon(ism && van ? "check" : i)}</span><span>${esc(n)}</span>${jel}</li>`;
  }).join("");
  const mc = (A.meta && A.meta.mintacegek) || [];
  $("#mintacegek").innerHTML = mc.map((c, i) => `<button type="button" class="mintaceg" data-minta="${esc(c.mappa)}">
      <span class="mintaceg-ikon" style="background:${MINTA_SZIN[i % MINTA_SZIN.length]}">${esc(c.cegnev.slice(0, 1))}</span>
      <span><b>${esc(c.cegnev)}</b><span class="kicsi">Kitalált mintacég · ${esc(c.mappa.split("_")[0])}</span></span>${ikon("arrow-right")}</button>`).join("")
    || `<p class="halvany">Nincs elérhető mintacég.</p>`;
  $$("#mintacegek [data-minta]").forEach((b) => b.addEventListener("click", () => {
    const fd = new FormData(); fd.append("mintaceg", b.dataset.minta);
    feltoltesKuldes(fd, `${b.querySelector("b").textContent} betöltése`);
  }));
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
  if (!parok.length) return toast("Nem választott ki fájlt.", "hiba");
  const fd = new FormData();
  for (const [f, ut] of parok) { fd.append("files", f, f.name); fd.append("paths", ut); }
  await feltoltesKuldes(fd, `${parok.length} fájl feldolgozása`);
}
const FELDOLGOZAS_LEPESEK = ["Fájlok biztonságos feltöltése (titkosítva)", "Számlák, táblák kiolvasása – szkennelt képnél szövegfelismeréssel", "Számolás a hivatalos módszertan szerint", "Ellenőrzés: hiányzó és furcsa adatok keresése"];
async function feltoltesKuldes(fd, cim) {
  toltBe(cim, FELDOLGOZAS_LEPESEK);
  try {
    const r = await api("/api/ceg", { method: "POST", body: fd });
    A.sid = r.sid; tarol("esg_sid", r.sid);
    A.valaszok = {}; A.kerdesIdx = 0; A.szuro = "mind";
    toltAuto(1, 3, 1400);
    A.eredmeny = await postJson("/api/feldolgozas", { sid: A.sid });
    await toltKi(true);
    const nyitott = nyitottKerdesek();
    toast(`${(A.eredmeny.dokumentumok || []).length} dokumentumot feldolgoztunk. ${nyitott.length ? `Már csak ${nyitott.length} kérdés van hátra.` : "Minden adatot megtaláltunk."}`);
    frissit();
    ugras(nyitott.length ? 2 : 3);
  } catch (e) { await toltKi(false); hiba(e); }
}
function feltoltesBeallit() {
  const dz = $("#dropzone");
  let szamlalo = 0;
  dz.addEventListener("dragenter", (e) => { e.preventDefault(); szamlalo++; dz.classList.add("rajta"); });
  dz.addEventListener("dragover", (e) => { e.preventDefault(); });
  dz.addEventListener("dragleave", () => { if (--szamlalo <= 0) { szamlalo = 0; dz.classList.remove("rajta"); } });
  dz.addEventListener("drop", async (e) => {
    e.preventDefault(); szamlalo = 0; dz.classList.remove("rajta");
    const parok = [];
    const bejegyzesek = [...(e.dataTransfer.items || [])].map((it) => it.webkitGetAsEntry && it.webkitGetAsEntry()).filter(Boolean);
    if (bejegyzesek.length) { for (const be of bejegyzesek) await bejarBejegyzes(be, "", parok); }
    else for (const f of e.dataTransfer.files) parok.push([f, f.name]);
    feltolt(parok);
  });
  dz.addEventListener("click", (e) => { if (!e.target.closest("label, input")) $("#fajl-input").click(); });
  dz.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target === dz) { e.preventDefault(); $("#fajl-input").click(); } });
  $("#mappa-input").addEventListener("change", (e) => { feltolt([...e.target.files].map((f) => [f, f.webkitRelativePath || f.name])); e.target.value = ""; });
  $("#fajl-input").addEventListener("change", (e) => { feltolt([...e.target.files].map((f) => [f, f.name])); e.target.value = ""; });
}

// ---------------------------------------------------------------- 2. kérdések (egyesével, varázslóként)
function kerdesValasz(k) { return k.id in A.valaszok ? A.valaszok[k.id] : k.valasz; }
function kerdesMiert(k) {
  const mezok = (k.mezok || []).map((id) => (A.eredmeny.mezok || []).find((x) => x.id === id)).filter(Boolean);
  return mezok.length ? `Ehhez kell: ${mezok.map((m) => m.megnevezes).join(", ")} (${mezok.map((m) => m.hivatkozas).filter(Boolean)[0] || "VSME"}).` : "";
}
function kerdesKartya(k, i, n, anim = "") {
  const v = kerdesValasz(k);
  let bevitel;
  if (k.tipus === "igen_nem") {
    bevitel = `<div class="igen-nem-sor" role="group" aria-label="Válasz">
      <button type="button" class="valasz igen" data-k="${esc(k.id)}" data-v="igen" aria-pressed="${v === true}"><span class="valasz-jel">${ikon("check")}</span>Igen <span class="billentyu" aria-hidden="true">I</span></button>
      <button type="button" class="valasz nem" data-k="${esc(k.id)}" data-v="nem" aria-pressed="${v === false}"><span class="valasz-jel">${ikon("x")}</span>Nem <span class="billentyu" aria-hidden="true">N</span></button></div>`;
  } else {
    const id = `szam-${esc(k.id)}`;
    bevitel = `<div class="szam-mezo"><label class="sr-only" for="${id}">${esc(k.kerdes)}</label>
      <input id="${id}" class="bemenet nagy" type="text" inputmode="${k.tipus === "egesz" ? "numeric" : "decimal"}" autocomplete="off" data-szam="${esc(k.id)}" value="${v ?? ""}" placeholder="pl. 0">
      <span class="mertekegyseg">${esc(k.mertekegyseg || "")}</span>
      ${A.listaNezet ? "" : `<button type="button" class="gomb gomb-fo gomb-kicsi" data-szam-ok="${esc(k.id)}">Rendben${ikon("arrow-right")}</button>`}</div>`;
  }
  return `<div class="kerdes-kartya ${anim}" id="kerdes-${esc(k.id)}">
    <p class="kerdes-szamlalo">${i + 1}. kérdés a ${n}-ból</p>
    <h2 class="kerdes-szoveg">${esc(k.kerdes)}${fogalomJelek(k.kerdes)}</h2>
    <p class="kerdes-miert">${esc(kerdesMiert(k))}</p>
    ${bevitel}</div>`;
}
function rajzolKerdesek(anim = "anim-be") {
  const kerdesek = A.eredmeny.kerdesek || [];
  const hely = $("#kerdesek");
  $("#nezet-valto").setAttribute("aria-pressed", String(A.listaNezet));
  $("#nezet-valto").textContent = A.listaNezet ? "Egyesével kérdezzen" : "Összes kérdés egy listában";
  if (!kerdesek.length) {
    hely.innerHTML = `<div class="kerdes-kartya ures-allapot">${ikon("check-circle")}<h2 class="kerdes-szoveg">Nincs kérdésünk!</h2><p>Minden adatot megtaláltunk a dokumentumokban.</p></div>`;
    $("#kerdes-pottyok").innerHTML = ""; $("#kerdes-vissza").hidden = true; return;
  }
  A.kerdesIdx = Math.max(0, Math.min(A.kerdesIdx, kerdesek.length - 1));
  $("#kerdes-pottyok").innerHTML = kerdesek.map((k, i) => {
    const v = kerdesValasz(k), kesz = v !== null && v !== undefined;
    return `<button type="button" role="listitem" class="potty ${kesz ? "kesz" : "ures"} ${!A.listaNezet && i === A.kerdesIdx ? "aktiv" : ""}" data-idx="${i}" aria-label="${i + 1}. kérdés${kesz ? " (megválaszolva)" : " (még nincs válasz)"}"${!A.listaNezet && i === A.kerdesIdx ? ' aria-current="true"' : ""}>${kesz ? ikon("check") : i + 1}</button>`;
  }).join("");
  $("#kerdes-vissza").hidden = A.listaNezet || A.kerdesIdx === 0;
  hely.classList.toggle("kerdes-lista", A.listaNezet);
  hely.innerHTML = A.listaNezet
    ? kerdesek.map((k, i) => kerdesKartya(k, i, kerdesek.length)).join("")
    : kerdesKartya(kerdesek[A.kerdesIdx], A.kerdesIdx, kerdesek.length, MOZGAS ? anim : "");
  $$("#kerdes-pottyok [data-idx]").forEach((b) => b.addEventListener("click", () => {
    const i = Number(b.dataset.idx);
    if (A.listaNezet) { villantat($(`#kerdes-${kerdesek[i].id}`)); return; }
    const irany = i < A.kerdesIdx ? "anim-vissza" : "anim-be";
    A.kerdesIdx = i; rajzolKerdesek(irany);
  }));
  $$(".valasz", hely).forEach((b) => b.addEventListener("click", () => valaszt(b.dataset.k, b.dataset.v === "igen")));
  $$("[data-szam]", hely).forEach((inp) => {
    inp.addEventListener("input", () => { szamValasz(inp); rajzolTeendok(); });
    inp.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); szamValasz(inp); kovetkezoKerdes(); } });
  });
  $$("[data-szam-ok]", hely).forEach((b) => b.addEventListener("click", () => { szamValasz($(`[data-szam="${b.dataset.szamOk}"]`)); kovetkezoKerdes(); }));
  if (!A.listaNezet) { const inp = $("[data-szam]", hely); if (inp && anim) inp.focus({ preventScroll: true }); }
}
function szamValasz(inp) {
  if (!inp) return;
  const s = inp.value.trim().replace(/\s/g, "").replace(",", ".");
  if (s === "" || Number.isNaN(Number(s))) delete A.valaszok[inp.dataset.szam]; else A.valaszok[inp.dataset.szam] = Number(s);
}
async function valaszt(id, ertek) {
  A.valaszok[id] = ertek;
  $$(`.valasz[data-k="${id}"]`).forEach((b) => b.setAttribute("aria-pressed", String((b.dataset.v === "igen") === ertek)));
  hirdet(`Válasz rögzítve: ${ertek ? "igen" : "nem"}.`);
  rajzolTeendok();
  if (A.listaNezet) { rajzolKerdesek(""); return; }
  await varj(380);
  kovetkezoKerdes();
}
function kovetkezoKerdes() {
  const kerdesek = A.eredmeny.kerdesek || [];
  const kovNyitott = kerdesek.findIndex((k, i) => i > A.kerdesIdx && kerdesValasz(k) == null);
  const barmely = kerdesek.findIndex((k) => kerdesValasz(k) == null);
  if (kovNyitott >= 0) A.kerdesIdx = kovNyitott;
  else if (barmely >= 0 && barmely !== A.kerdesIdx) A.kerdesIdx = barmely;
  else if (barmely < 0) { rajzolKerdesek(""); $("#valasz-gomb").focus(); villantat($("#valasz-gomb")); hirdet("Minden kérdésre válaszolt. Nyomja meg a „Kész” gombot."); return; }
  rajzolKerdesek("anim-be");
}
function kerdesUgras(id) {
  const i = (A.eredmeny.kerdesek || []).findIndex((k) => k.id === id);
  if (i >= 0) { A.kerdesIdx = i; A.listaNezet = false; rajzolKerdesek("anim-be"); }
}
async function valaszokKuld({ csendes = false } = {}) {
  $$("#kerdesek [data-szam]").forEach(szamValasz);
  const nyitott = nyitottKerdesek();
  if (!csendes && nyitott.length) {
    const ok = await megerosit({ cim: `Még ${nyitott.length} kérdés maradt`, szoveg: "A megválaszolatlan kérdésekhez tartozó adatok üresen maradnak a jelentésben. Később is pótolhatja őket.", igen: "Továbblépek", nem: "Inkább válaszolok" });
    if (!ok) { kerdesUgras(nyitott[0].id); return; }
  }
  const r = await futtat("Válaszok mentése, újraszámolás", () => postJson("/api/valaszok", { sid: A.sid, valaszok: A.valaszok }));
  if (!r) return;
  A.eredmeny = r; frissit();
  toast("Elmentettük a válaszokat, és újraszámoltuk a jelentést.");
  ugras(3);
}

// ---------------------------------------------------------------- 3. ellenőrzés
const TEMA_IKON = { E: "bolt", G: "cloud", T: "tree", V: "drop", H: "recycle", M: "people", S: "hardhat", J: "coins", C: "scale", P: "book" };
const ALLAPOT = {
  ok: ["allapot-ok", "check", "Rendben"],
  figyelmeztetes: ["allapot-figyelmeztetes", "alert", "Ellenőrizze"],
  kerdes: ["allapot-kerdes", "help", "Hiányzik"],
  kezi: ["allapot-kezi", "edit", "Kézzel javítva"],
};
const SZUROK = [["mind", "Mind", ""], ["kerdes", "Hiányzik", "pont-hiany"], ["figyelmeztetes", "Ellenőrizendő", "pont-figy"], ["kezi", "Kézzel javított", "pont-kezi"], ["ok", "Rendben", "pont-ok"]];

function rajzolEllenorzes() {
  const e = A.eredmeny, mezok = e.mezok || [];
  // hős: készültség-gyűrű
  const pct = keszultseg();
  const iv = $("#gyuru-iv");
  iv.style.strokeDashoffset = String(326.7 * (1 - pct / 100));
  iv.style.stroke = pct === 100 ? "var(--fo)" : pct >= 80 ? "#12916b" : "#d97706";
  szamlal($("#keszultseg-szam"), pct);
  $("#ceg-nev").textContent = (e.ceg && e.ceg.cegnev) || "A cég jelentése";
  const hiany = mezoDb("kerdes");
  $("#hos-alcim").textContent = `${mezok.length} adatból ${mezok.length - hiany} kész` + (hiany ? ` · ${hiany} hiányzik` : " · minden adat megvan") + ((e.anomaliak || []).length ? ` · ${(e.anomaliak || []).length} észrevétel` : "");
  $("#szurok").innerHTML = SZUROK.map(([k, n, p]) => {
    const db = k === "mind" ? mezok.length : mezoDb(k);
    if (k !== "mind" && !db) return "";
    return `<button type="button" class="szuro" data-szuro="${k}" aria-pressed="${A.szuro === k}">${p ? `<span class="pont ${p}" aria-hidden="true"></span>` : ""}${n}<span class="db">${db}</span></button>`;
  }).join("");
  if (A.szuro !== "mind" && !mezoDb(A.szuro)) A.szuro = "mind";
  $$("#szurok [data-szuro]").forEach((b) => b.addEventListener("click", () => { A.szuro = b.dataset.szuro; rajzolEllenorzes(); hirdet(`Szűrés: ${b.textContent.trim()}`); }));

  // észrevételek (anomáliák)
  const an = e.anomaliak || [];
  const atnezve = anomaliakAtnezve();
  $("#anomaliak").innerHTML = an.length ? `<div class="anomalia-blokk kartya">
      <div class="anomalia-fej">${ikon("alert")}<span>Ezekre figyeljen (${an.length})</span>
        <button type="button" class="gomb ${atnezve ? "gomb-szellem" : "gomb-masod"} gomb-kicsi" id="atneztem" style="margin-left:auto" ${atnezve ? "disabled" : ""}>${ikon("check")}${atnezve ? "Átnézve" : "Átnéztem"}</button></div>
      <div class="anomaliak">${an.map((a, i) => `<div class="anomalia" style="animation-delay:${i * 50}ms">${ikon("alert")}<div><p>${esc(a.leiras)}</p>${a.dokumentum ? `<p class="kicsi">Hol: ${esc(a.dokumentum)}</p>` : ""}</div></div>`).join("")}</div></div>` : "";
  const ag = $("#atneztem");
  if (ag) ag.addEventListener("click", () => { tarol(`esg_atnezve_${A.sid}`, "1"); rajzolEllenorzes(); rajzolTeendok(); toast("Rendben, az észrevételeket átnézettnek jelöltük."); });

  // témák
  const temak = (A.meta && A.meta.temak) || [];
  let latszik = 0;
  $("#temak").innerHTML = temak.map((t, ti) => {
    const sajat = mezok.filter((m) => m.id.startsWith(t.elotag));
    if (!sajat.length) return "";
    const lathato = sajat.filter((m) => A.szuro === "mind" || m.allapot === A.szuro);
    if (!lathato.length) return "";
    latszik += lathato.length;
    const kesz = sajat.filter((m) => m.ertek !== null && m.ertek !== undefined).length;
    const p = Math.round(100 * kesz / sajat.length);
    return `<section class="tema kartya" style="animation-delay:${ti * 45}ms" aria-labelledby="tema-${t.elotag}">
      <div class="tema-fej"><span class="tema-ikon">${ikon(TEMA_IKON[t.elotag] || "chart")}</span>
        <div><h2 class="tema-cim" id="tema-${t.elotag}">${esc(t.nev)}</h2><p class="tema-al">VSME ${esc(t.vsme)} · ${kesz}/${sajat.length} adat</p></div>
        <div class="tema-allapot">${kesz < sajat.length ? `<span class="allapot allapot-kerdes">${sajat.length - kesz} hiányzik</span>` : `<span class="allapot allapot-ok">${ikon("check")}Kész</span>`}
          <div class="mini-csik" role="img" aria-label="${p}% kész"><div style="width:${p}%"></div></div></div></div>
      <ul class="sorok">${lathato.map(sorHtml).join("")}</ul></section>`;
  }).join("");
  if (!latszik) $("#temak").innerHTML = `<div class="kartya ures-allapot">${ikon("check-circle")}<p>Ebben a szűrésben nincs több tétel.</p></div>`;
  $$("#temak [data-mezo]").forEach((b) => b.addEventListener("click", () => reszletNyit(b.dataset.mezo)));

  rajzolExtrak();
  const dok = e.dokumentumok || [];
  $("#dok-db").textContent = dok.length;
  const MOD = { json: "cégadatok", pdf_szoveg: "PDF-szöveg", ocr: "szkennelt kép – szövegfelismerés", "ocr+ai": "szövegfelismerés + AI", llm: "AI olvasta ki", excel: "Excel" };
  $("#doklista").innerHTML = dok.map((d) => `<li>${ikon(d.szkennelt ? "eye" : "file")}<span>${esc(d.dokumentum)}</span><span>${esc(MOD[d.feldolgozas] || d.feldolgozas || "")}${d.szkennelt ? " · szkennelt" : ""}</span></li>`).join("") || "<li>–</li>";
}

function sorHtml(m) {
  const [ao, ai, as] = ALLAPOT[m.allapot] || ALLAPOT.ok;
  const sz = ertekSzoveg(m);
  const egyseg = m.tipus === "logikai" ? "" : m.mertekegyseg;
  const ertek = sz === null
    ? `<span class="sor-ertek ures">Pótolja itt</span>`
    : `<span class="sor-ertek">${esc(sz)}${egyseg ? `<small>${esc(egyseg)}</small>` : ""}</span>`;
  return `<li><button type="button" id="sor-${esc(m.id)}" class="sor allapot-${esc(m.allapot)}" data-mezo="${esc(m.id)}" aria-haspopup="dialog">
    <span class="sor-nev"><span class="sor-kod">${esc(m.id)}</span><b>${esc(m.megnevezes)}</b>${m.megjegyzes ? `<span class="sor-megj">${esc(m.megjegyzes)}</span>` : ""}</span>
    ${ertek}<span class="allapot ${ao}">${ikon(ai)}${esc(as)}</span></button></li>`;
}

// „Honnan jön?” oldalpanel: számítás, forrás, pótlás, javítás – egy helyen
function reszletNyit(id) {
  const m = (A.eredmeny.mezok || []).find((x) => x.id === id);
  if (!m) return;
  const d = $("#reszlet");
  const [ao, ai, as] = ALLAPOT[m.allapot] || ALLAPOT.ok;
  $("#reszlet-felcim").textContent = `${m.id} · ${m.hivatkozas || ""}`;
  $("#reszlet-cim").innerHTML = `${esc(m.megnevezes)}${fogalomJelek(m.megnevezes)}`;
  const sz = ertekSzoveg(m);
  const forr = m.forrasok || [];
  const kerdes = (A.eredmeny.kerdesek || []).find((k) => (k.mezok || []).includes(m.id));
  const pontos = m.ertek === null || m.ertek === undefined ? "" : String(m.ertek).replace(".", ",");
  const bevitel = m.tipus === "logikai"
    ? `<select id="j-ertek" name="ertek" class="bemenet"><option value="igen" ${m.ertek === true ? "selected" : ""}>igen</option><option value="nem" ${m.ertek === false ? "selected" : ""}>nem</option></select>`
    : `<div style="display:flex;gap:10px;align-items:center"><input id="j-ertek" name="ertek" class="bemenet" inputmode="decimal" autocomplete="off" value="${esc(pontos)}" style="flex:1"><span class="mertekegyseg">${esc(m.mertekegyseg)}</span></div>`;
  $("#reszlet-tartalom").innerHTML = `
    <div class="nagy-ertek"><strong>${sz === null ? "Hiányzik" : esc(sz)}</strong>${sz !== null && m.tipus !== "logikai" ? `<span>${esc(m.mertekegyseg)}</span>` : ""}
      <span class="allapot ${ao}">${ikon(ai)}${esc(as)}</span></div>
    ${m.megjegyzes ? `<div class="anomalia">${ikon("alert")}<div><p>${esc(m.megjegyzes)}</p></div></div>` : ""}
    ${kerdes && m.allapot === "kerdes" ? `<div class="blokk" style="border-color:var(--piros-vonal);background:var(--piros-hal)">
        <h3>${ikon("help")}Ezt Öntől kérdezzük</h3><p style="font-weight:650;margin-bottom:12px">${esc(kerdes.kerdes)}</p>
        ${kerdes.tipus === "igen_nem"
          ? `<div class="igen-nem-sor" style="margin-top:0"><button type="button" class="valasz igen" data-rv="igen" aria-pressed="false"><span class="valasz-jel">${ikon("check")}</span>Igen</button><button type="button" class="valasz nem" data-rv="nem" aria-pressed="false"><span class="valasz-jel">${ikon("x")}</span>Nem</button></div>`
          : `<div class="szam-mezo" style="margin-top:0"><label class="sr-only" for="rv-szam">${esc(kerdes.kerdes)}</label><input id="rv-szam" class="bemenet" data-szam="${esc(kerdes.id)}" inputmode="decimal" autocomplete="off" placeholder="pl. 0"><span class="mertekegyseg">${esc(kerdes.mertekegyseg || "")}</span><button type="button" class="gomb gomb-fo gomb-kicsi" id="rv-ok">Mentés</button></div>`}</div>` : ""}
    <div class="blokk"><h3>${ikon("chart")}Hogyan számoltuk?</h3><p class="keplet">${esc(m.keplet || "–")}</p>
      ${pontos ? `<p class="sugo" style="margin-top:8px">Pontos érték: ${esc(pontos)} ${esc(m.tipus === "logikai" ? "" : m.mertekegyseg)}</p>` : ""}</div>
    <div class="blokk"><h3>${ikon("file")}Melyik dokumentumból? (${forr.length})</h3>
      ${forr.length ? `<ul class="forras-lista">${forr.map((f) => `<li><span class="doknev">${ikon("file")}${esc(f.dokumentum)}</span>
        ${f.reszlet ? `<div class="forras-reszlet">${esc(f.reszlet)}</div>` : ""}
        ${f.ertek !== null && f.ertek !== undefined && f.ertek !== "" ? `<div class="forras-ertek">→ ${esc(typeof f.ertek === "number" ? huSzam(f.ertek, 3).replace(/,?0+$/, "") : f.ertek)} ${esc(f.egyseg || "")}</div>` : ""}</li>`).join("")}</ul>`
        : `<p class="halvany">Nincs dokumentumforrás${m.allapot === "kerdes" ? " – ezt az adatot Öntől kérjük." : "."}</p>`}</div>
    <form id="javito" class="blokk"><h3>${ikon("edit")}Javítás kézzel</h3>
      <p class="sugo">Ha tudja, hogy más a helyes érték, írja be. A belőle számolt összesítők automatikusan újraszámolódnak, és a jelentésben „kézzel javítva” jelölés lesz az indoklással.</p>
      <div class="urlap-sor"><label for="j-ertek">Helyes érték</label>${bevitel}</div>
      <div class="urlap-sor"><label for="j-megj">Miért módosítja? <span class="halvany">(kötelező)</span></label>
        <input id="j-megj" name="megjegyzes" class="bemenet" required autocomplete="off" placeholder="pl. a márciusi számla hibás volt" value="${esc(m.kezi && m.megjegyzes ? "" : "")}"></div>
      <div class="sor-gombok"><button class="gomb gomb-fo gomb-kicsi" type="submit">${ikon("check")}Mentés</button>
        ${m.kezi ? `<button type="button" id="j-vissza" class="gomb gomb-szellem gomb-kicsi">${ikon("refresh")}Eredeti visszaállítása</button>` : ""}</div></form>`;
  $$("[data-rv]", d).forEach((b) => b.addEventListener("click", async () => { A.valaszok[kerdes.id] = b.dataset.rv === "igen"; await valaszMentes(m.id); }));
  const rvOk = $("#rv-ok", d);
  if (rvOk) {
    const ment = async () => { szamValasz($("#rv-szam", d)); if (kerdes.id in A.valaszok) await valaszMentes(m.id); else { toast("Írjon be egy számot.", "hiba"); $("#rv-szam", d).focus(); } };
    rvOk.addEventListener("click", ment);
    $("#rv-szam", d).addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); ment(); } });
  }
  $("#javito", d).addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const f = ev.target;
    if (!f.megjegyzes.value.trim()) { f.megjegyzes.focus(); toast("Írja le röviden, miért módosítja.", "hiba"); return; }
    const r = await futtat("Mentés és újraszámolás", () => postJson("/api/felulbiralas", { sid: A.sid, mezo: m.id, ertek: f.ertek.value, megjegyzes: f.megjegyzes.value }));
    if (r) { A.eredmeny = r; frissit(); rajzolEllenorzes(); toast("Javítva, az összesítőket újraszámoltuk."); reszletNyit(m.id); }
  });
  const vg = $("#j-vissza", d);
  if (vg) vg.addEventListener("click", async () => {
    const r = await futtat("Visszaállítás", () => postJson("/api/felulbiralas", { sid: A.sid, mezo: m.id, torles: true }));
    if (r) { A.eredmeny = r; frissit(); rajzolEllenorzes(); toast("Visszaállítottuk az eredeti, számított értéket."); reszletNyit(m.id); }
  });
  fiokNyit(d);
}
async function valaszMentes(mezoId) {
  const r = await futtat("Válasz mentése, újraszámolás", () => postJson("/api/valaszok", { sid: A.sid, valaszok: A.valaszok }));
  if (!r) return;
  A.eredmeny = r; frissit(); rajzolEllenorzes();
  toast("Pótolva! Köszönjük.");
  fiokZar($("#reszlet"));
  setTimeout(() => villantat($(`#sor-${mezoId}`)), 300);
}

// extrák: fejlesztési javaslatok, előző év + célok, NAV-import
const CEL_MEZOK = [["G03", "Összes kibocsátás (Scope 1+2)"], ["G01", "Scope 1 kibocsátás"], ["G02", "Scope 2 kibocsátás"], ["E08", "Teljes energiafelhasználás"], ["E01", "Villamos energia"], ["V01", "Vízfogyasztás"], ["H01", "Hulladék összesen"]];
function fajlGomb(felirat, accept, id, ikonNev = "upload") {
  return `<label class="gomb gomb-masod gomb-kicsi">${ikon(ikonNev)}${esc(felirat)}<input id="${id}" class="rejtett-input" type="file" accept="${accept}"></label>`;
}
async function extraKuld(url, mezok, cim, siker) {
  const r = await futtat(cim, () => postForm(url, mezok));
  if (r) { A.eredmeny = r; frissit(); rajzolEllenorzes(); if (A.lepes === 4) rajzolLetoltes(); toast(siker); }
}
async function extraJson(url, body, cim, siker) {
  const r = await futtat(cim, () => postJson(url, { sid: A.sid, ...body }));
  if (r) { A.eredmeny = r; frissit(); if (A.lepes === 3) rajzolEllenorzes(); if (A.lepes === 4) rajzolLetoltes(); if (siker) toast(siker); }
  return r;
}
function rajzolExtrak() {
  const e = A.eredmeny, hely = $("#extrak");
  const js = e.javaslatok || [];
  const ev = e.elozo_ev;
  const celok = e.celok || [];
  const elozoTabla = ev ? `<p class="sugo" style="margin:10px 0">${esc(ev.megjegyzes || "")}</p>
    <div class="tabla-hely"><table class="tabla"><caption class="sr-only">Összehasonlítás az előző évvel</caption>
    <thead><tr><th scope="col">Mutató</th><th scope="col">${esc(ev.ev || "Előző év")}</th><th scope="col">2025</th><th scope="col">Változás</th></tr></thead><tbody>
    ${(ev.sorok || []).map((s) => `<tr><td>${esc(s.megnevezes)} <span class="halvany">(${esc(s.mertekegyseg)})</span></td><td>${s.elozo === null ? "–" : huSzam(s.elozo, 2)}</td><td><b>${s.ertek === null ? "–" : huSzam(s.ertek, 2)}</b></td>
      <td class="${s.jo_irany === true ? "valtozas-le" : s.jo_irany === false ? "valtozas-fel" : ""}">${esc(s.irany || "")} ${s.valtozas_szazalek === null || s.valtozas_szazalek === undefined ? "" : huSzam(s.valtozas_szazalek, 1) + " %"}</td></tr>`).join("")}
    </tbody></table></div>` : `<p class="sugo" style="margin-top:10px">Töltse fel a tavalyi MKIK-ESG-2026 JSON-t (vagy ennek az eszköznek a korábbi exportját), és megmutatjuk, mi változott.</p>`;
  hely.innerHTML = `
    ${js.length ? `<section class="kartya" aria-labelledby="x-jav">
      <div class="extra-fej"><span class="tema-ikon">${ikon("sparkles")}</span><div><h2 class="tema-cim" id="x-jav">Így csökkenthetik a kibocsátást</h2>
        <p>A cég saját számaiból becsülve, a feltételezéseket mindenhol leírjuk. Bekerül a PDF-jelentésbe is.</p></div></div>
      <div class="javaslatok">${js.map((j, i) => `<article class="javaslat" style="animation:belep .5s ${i * 60}ms both">
        <span class="javaslat-megtakaritas">${esc(j.becsult_megtakaritas_szoveg)}</span><h3>${esc(j.cim)}</h3><p>${esc(j.magyarazat)}</p>
        ${j.tamogatas ? `<p class="sugo" style="margin-top:8px"><b>Támogatás:</b> ${esc(j.tamogatas)}</p>` : ""}
        <details><summary>Hogyan számoltuk?</summary><p class="keplet" style="margin-top:6px">${esc(j.keplet)}</p>
          <ul>${(j.feltetelezesek || []).map((f) => `<li>${esc(f)}</li>`).join("")}</ul></details></article>`).join("")}</div>
      ${e.tamogatas_figyelmeztetes ? `<p class="sugo" style="margin-top:12px">${ikon("alert")} ${esc(e.tamogatas_figyelmeztetes)}</p>` : ""}</section>` : ""}
    <section class="kartya" aria-labelledby="x-ev">
      <div class="extra-fej"><span class="tema-ikon">${ikon("chart")}</span><div><h2 class="tema-cim" id="x-ev">Évről évre és célok</h2><p>Hasonlítsa össze a tavalyi évvel, és tűzzön ki célokat. A célok bekerülnek a PDF-be.</p></div></div>
      <div class="sor-gombok">${fajlGomb("Tavalyi JSON feltöltése", ".json", "x-elozo")}
        <button type="button" class="gomb gomb-szellem gomb-kicsi" id="x-elozo-demo">${ikon("play")}Kitalált tavalyi év (demó)</button></div>
      ${elozoTabla}
      <h3 class="tema-cim" style="margin-top:18px;font-size:1rem">Célok</h3>
      ${celok.length ? `<ul class="teendo-lista">${celok.map((c) => `<li class="teendo-elem kesz" style="text-decoration:none"><span class="t-ikon">${ikon("target")}</span><span>${esc(c.szoveg)}</span></li>`).join("")}</ul>` : `<p class="sugo">Még nincs cél.</p>`}
      <div class="cel-sor">
        <label class="sr-only" for="x-cel-mezo">Mutató</label><select id="x-cel-mezo" class="bemenet">${CEL_MEZOK.map(([k, n]) => `<option value="${k}">${esc(n)}</option>`).join("")}</select>
        <label class="sr-only" for="x-cel-pct">Változás százalékban</label><input id="x-cel-pct" class="bemenet" style="width:90px" value="-10" inputmode="decimal"> <span>%-kal</span>
        <label class="sr-only" for="x-cel-ev">Céldátum (év)</label><input id="x-cel-ev" class="bemenet" style="width:100px" value="2027" inputmode="numeric"> <span>-ig</span>
        <button type="button" class="gomb gomb-masod gomb-kicsi" id="x-cel-ad">${ikon("target")}Cél hozzáadása</button>
        ${celok.length ? `<button type="button" class="link-gomb" id="x-cel-torol">Célok törlése</button>` : ""}</div>
    </section>
    <section class="kartya" aria-labelledby="x-nav">
      <div class="extra-fej"><span class="tema-ikon">${ikon("receipt")}</span><div><h2 class="tema-cim" id="x-nav">Számlák a NAV Online Számlából</h2>
        <p>Ha letölti a NAV Online Számla XML-exportját, a benne lévő energiaszámlákat (üzemanyag, gáz, áram, PB-gáz) hozzáadjuk. Ami PDF-ben is megvan, azt nem számoljuk kétszer.</p></div></div>
      <div class="sor-gombok">${fajlGomb("NAV XML feltöltése", ".xml", "x-nav-f")}${e.nav_import ? `<span class="allapot allapot-ok">${ikon("check")}${esc(e.nav_import.energia_tetelek)} energiatétel beolvasva</span>` : ""}</div>
    </section>`;
  const f1 = $("#x-elozo"); if (f1) f1.addEventListener("change", () => f1.files[0] && extraKuld("/api/elozo_ev", { file: f1.files[0] }, "Tavalyi adatok beolvasása", "Betöltöttük a tavalyi évet."));
  $("#x-elozo-demo").addEventListener("click", () => extraKuld("/api/elozo_ev", { demo: "1" }, "Demó tavalyi év betöltése", "Betöltöttük a kitalált tavalyi évet."));
  $("#x-cel-ad").addEventListener("click", () => {
    const uj = { mezo: $("#x-cel-mezo").value, valtozas_szazalek: $("#x-cel-pct").value, bazis_ev: 2025, cel_ev: $("#x-cel-ev").value };
    const regi = celok.map((c) => ({ mezo: c.mezo, valtozas_szazalek: c.valtozas_szazalek, bazis_ev: c.bazis_ev, cel_ev: c.cel_ev }));
    extraJson("/api/celok", { celok: [...regi, uj] }, "Cél mentése", "Célt hozzáadtuk.");
  });
  const ct = $("#x-cel-torol"); if (ct) ct.addEventListener("click", () => extraJson("/api/celok", { celok: [] }, "Célok törlése", "Célok törölve."));
  const nf = $("#x-nav-f"); if (nf) nf.addEventListener("change", () => nf.files[0] && extraKuld("/api/nav", { file: nf.files[0] }, "NAV-számlák beolvasása", "Beolvastuk a NAV-számlákat."));
}

// ---------------------------------------------------------------- 4. jóváhagyás és letöltés
const LETOLTESEK = [
  ["A jelentés"],
  ["pdf", "/api/export/pdf", "Fenntarthatósági jelentés", "PDF · VSME alapmodul, forrásokkal", "file", "#0b6b4f", true],
  ["kerdoiv", "/api/export/kerdoiv?formatum=pdf", "Kitöltött beszállítói kérdőív", "PDF · megrendelőnek, banknak", "book", "#1d4ed8", true],
  ["kerdoiv-xlsx", "/api/export/kerdoiv?formatum=xlsx", "Kérdőív Excelben", "XLSX · ha táblázatban kérik", "chart", "#15803d"],
  ["Gépi formátumok"],
  ["json", "/api/export/json", "MKIK-ESG-2026 (JSON)", "A beadandó gépi formátum", "receipt", "#5b3cc4"],
  ["csv", "/api/export/csv", "MKIK-ESG-2026 (CSV)", "Pontosvesszővel tagolt", "receipt", "#7c3aed"],
  ["vsme", "/api/export/vsme_xlsx", "EFRAG VSME-sablon (Excel)", "B1–B11 munkalapok · egyszerűsített", "chart", "#b45309"],
  ["xbrl", "/api/export/xbrl", "xBRL-JSON", "OIM-stílus · egyszerűsített, nem hivatalos", "receipt", "#92400e"],
];
function rajzolLetoltes() {
  const e = A.eredmeny, j = e.jovahagyas;
  const kezi = (e.mezok || []).filter((m) => m.kezi).length;
  const hiany = mezoDb("kerdes");
  $("#jovahagyas").innerHTML = j
    ? `<div class="jovahagy kesz"><span class="jovahagy-ikon">${ikon("shield")}</span>
        <div class="jovahagy-szoveg"><h2>Jóváhagyva</h2><p>${esc(j.nev)} · ${esc(String(j.ido).replace("T", " "))}. A jelentésben ez szerepel.</p></div>
        <button type="button" id="j-visszavon" class="gomb gomb-szellem gomb-kicsi">Jóváhagyás visszavonása</button></div>`
    : `<form class="jovahagy" id="j-urlap"><span class="jovahagy-ikon">${ikon("shield")}</span>
        <div class="jovahagy-szoveg"><h2>Átnézte a számokat?</h2>
          <p>${hiany ? `<b>${hiany} adat még hiányzik</b> – ezek üresen maradnak. ` : "Minden adat megvan. "}${kezi ? `${kezi} értéket kézzel javított. ` : ""}A jóváhagyással igazolja, hogy a jelentés a cég valós adatait tartalmazza.</p></div>
        <div class="jovahagy-urlap"><label class="sr-only" for="j-nev">A jóváhagyó neve</label>
          <input id="j-nev" class="bemenet" required autocomplete="name" placeholder="A jóváhagyó neve (pl. Kovács Anna, ügyvezető)" value="${esc(olvas("esg_jovahagyo") || "")}">
          <button class="gomb gomb-fo" type="submit">${ikon("check")}Jóváhagyom</button></div></form>`;
  const ju = $("#j-urlap");
  if (ju) ju.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const nev = $("#j-nev").value.trim();
    if (!nev) { $("#j-nev").focus(); toast("Írja be a jóváhagyó nevét.", "hiba"); return; }
    tarol("esg_jovahagyo", nev);
    const r = await extraJson("/api/jovahagyas", { nev }, "Jóváhagyás rögzítése");
    if (r) { konfetti(); toast("Jóváhagyva! Most már letöltheti a végleges jelentést."); hirdet("Jóváhagyva."); }
  });
  const jv = $("#j-visszavon");
  if (jv) jv.addEventListener("click", () => extraJson("/api/jovahagyas", { visszavon: true }, "Visszavonás", "A jóváhagyást visszavontuk."));

  const s = encodeURIComponent(A.sid);
  $("#letoltesek").innerHTML = LETOLTESEK.map((l, i) => {
    if (l.length === 1) return `<p class="letolt-csoport">${esc(l[0])}</p>`;
    const [k, u, cim, al, ik, szin, tervezet] = l;
    const href = `${u}${u.includes("?") ? "&" : "?"}sid=${s}`;
    return `<a class="letolt" data-export="${k}" href="${href}" download style="animation-delay:${i * 40}ms">
      <span class="letolt-ikon" style="background:${szin}">${ikon(ik)}</span>
      <span><b>${esc(cim)}</b><span class="kicsi">${esc(al)}</span>${tervezet && !j ? `<span class="tervezet">Tervezet – még nincs jóváhagyva</span>` : ""}</span>
      <span class="letolt-nyil">${ikon("download")}</span></a>`;
  }).join("");
  $$("#letoltesek .letolt").forEach((a) => a.addEventListener("click", () => {
    tarol(`esg_letoltve_${A.sid}`, "1");
    toast(`Letöltés indul: ${a.querySelector("b").textContent}`);
    setTimeout(() => { rajzolTeendok(); ugrasFrissit(); }, 50);
  }));

  $("#kerdoiv-elonezet").innerHTML = (e.kerdoiv || []).map((q) => `<tr>
    <td class="halvany">${esc(q.id)}</td><td>${esc(q.kerdes)}</td>
    <td><b>${esc(q.valasz)}${q.valasz !== "nincs adat" && !["igen", "nem"].includes(q.valasz) ? " " + esc(q.mertekegyseg || "") : ""}</b>${q.kezi ? ` <span class="allapot allapot-kezi">${ikon("edit")}kézi</span>` : ""}${q.valasz === "nincs adat" ? ` <span class="allapot allapot-kerdes">hiányzik</span>` : ""}</td>
    <td class="kicsi halvany">${esc(q.forras)}</td></tr>`).join("");
  $("#sablon").innerHTML = `<div class="extra-fej"><span class="tema-ikon">${ikon("book")}</span><div><h2 class="tema-cim">Más kérdőívet kér a partnere?</h2>
      <p>Töltse fel a saját kérdőívsablonját JSON-ban, és azzal töltjük ki. Most használt: <b>${esc(e.kerdoiv_sablon_nev || (A.meta && A.meta.kerdoiv_sablon) || "alap")}</b></p></div></div>
    <div class="sor-gombok">${fajlGomb("Kérdőívsablon feltöltése", ".json", "x-sablon")}
      ${e.kerdoiv_sablon_nev ? `<button type="button" class="link-gomb" id="x-sablon-torol">Vissza az alap sablonra</button>` : ""}</div>
    <p class="sugo" style="margin-top:8px">Formátum: <code>{"kerdesek":[{"id","kerdes","mezo","mertekegyseg"}]}</code></p>`;
  const sf = $("#x-sablon"); if (sf) sf.addEventListener("change", () => sf.files[0] && extraKuld("/api/kerdoiv_sablon", { file: sf.files[0] }, "Sablon betöltése", "Az új sablonnal töltöttük ki a kérdőívet."));
  const st = $("#x-sablon-torol"); if (st) st.addEventListener("click", () => extraKuld("/api/kerdoiv_sablon", { torles: "1" }, "Alap sablon", "Visszaálltunk az alap sablonra."));
}
function ugrasFrissit() {
  $$("#lepesek .lepes").forEach((b) => { const i = Number(b.dataset.lepes); b.classList.toggle("kesz", i !== A.lepes && lepesKesz(i)); });
}

// ---------------------------------------------------------------- adatvédelem
function adatChip() {
  const ai = (A.meta && A.meta.ai) || { szolgaltato: "nincs" };
  const hj = A.hozzajarulas || (A.eredmeny && A.eredmeny.ai_hozzajarulas);
  const chip = $("#adat-chip");
  chip.classList.remove("kulso", "helyi");
  let sz = "AI kikapcsolva – minden a gépen marad";
  if (hj && ai.szolgaltato === "kulso") { chip.classList.add("kulso"); sz = "Külső AI engedélyezve"; }
  else if (hj && ai.szolgaltato === "helyi") { chip.classList.add("helyi"); sz = "Helyi AI, a gépén marad"; }
  $("#adat-chip-szoveg").textContent = sz;
  chip.setAttribute("aria-label", `Adatvédelem: ${sz}. Részletek megnyitása.`);
}
async function naploBetolt() {
  if (!A.sid) return;
  try { const r = await api(`/api/naplo?sid=${encodeURIComponent(A.sid)}`); A.naplo = r.adatkezelesi_naplo || []; A.hozzajarulas = r.ai_hozzajarulas; } catch { /* nincs munkamenet */ }
}
async function adatPanel() {
  await naploBetolt();
  const ai = (A.meta && A.meta.ai) || { szolgaltato: "nincs" };
  const hj = A.hozzajarulas;
  const ora = (A.meta && A.meta.megorzes_ora) || 24;
  const naplo = (A.naplo || []).filter((x) => x.kuldve || x.mi);
  $("#adat-tartalom").innerHTML = `
    <div>
      <div class="adat-sor"><span class="t-ikon">${ikon("lock")}</span><div><b>A gépén marad, titkosítva</b><p>Minden feltöltött fájl, Excel-tábla, bér- és HR-adat, számítás és válasz ezen a gépen marad, titkosítva tároljuk.</p></div></div>
      <div class="adat-sor"><span class="t-ikon">${ikon("eye")}</span><div><b>Szkennelt számlák</b><p>Először a gépen futó szövegfelismerés olvassa ki őket. Semmi nem megy ki a gépről.</p></div></div>
      <div class="adat-sor"><span class="t-ikon">${ikon("refresh")}</span><div><b>Automatikus törlés</b><p>A munkamenet adatai ${esc(huSzam(ora))} óra után maguktól törlődnek.</p></div></div>
    </div>
    <div class="kapcsolo-sor">
      <button type="button" class="kapcsolo" role="switch" id="ai-kapcsolo" aria-checked="${!!hj}" aria-labelledby="ai-k-cim" aria-describedby="ai-k-leiras" ${ai.szolgaltato === "nincs" || !A.sid ? "disabled" : ""}></button>
      <div><b id="ai-k-cim">AI-kiolvasás a nehezen olvasható szkennekhez</b>
        <p id="ai-k-leiras" class="kicsi" style="margin-top:4px">${ai.szolgaltato === "nincs" ? "Nincs beállított AI-szolgáltató – csak helyi szövegfelismerés." : !A.sid ? "Előbb töltse fel a dokumentumokat." :
          `Alapból kikapcsolva. Ha bekapcsolja, csak a helyben ki nem olvasható szkennelt oldalak <b>képe</b> kerül át – a nevek, címek, adószámok és számlaszámok <b>kitakarásával</b> – ide: <b>${esc(ai.host || "")}</b> (${esc(ai.modell || "")}${ai.szolgaltato === "helyi" ? ", helyi" : ", külső szolgáltató"}). Szöveget, Excelt, HR-adatot soha nem küldünk.`}</p>
        ${hj ? `<p class="kicsi" style="margin-top:6px;color:var(--sarga)">Engedélyezve: ${esc(String(hj.ido).replace("T", " "))}</p>` : ""}</div>
    </div>
    ${hj && A.eredmeny ? `<button type="button" class="gomb gomb-masod gomb-kicsi" id="ujra-feldolgoz">${ikon("refresh")}Újrafeldolgozás AI-jal</button>` : ""}
    <div class="blokk"><h3>${ikon("book")}Adatkezelési napló</h3>
      ${naplo.length ? `<div class="tabla-hely"><table class="tabla"><thead><tr><th scope="col">Idő</th><th scope="col">Hová</th><th scope="col">Mi</th><th scope="col">Méret</th></tr></thead><tbody>
        ${naplo.map((x) => `<tr><td>${esc(String(x.ido).replace("T", " "))}</td><td>${esc(x.host || "–")}${x.modell ? ` · ${esc(x.modell)}` : ""}</td><td>${esc(x.mi)}${x.dokumentum ? ` (${esc(x.dokumentum)})` : ""}</td><td>${x.bajt ? esc(huSzam(x.bajt)) + " B" : "–"}</td></tr>`).join("")}
        </tbody></table></div>` : `<p class="halvany">Még semmilyen adat nem került harmadik félhez.</p>`}</div>
    <div class="blokk" style="border-color:var(--piros-vonal)"><h3 style="color:var(--piros)">${ikon("trash")}Adataim végleges törlése</h3>
      <p class="sugo">Azonnal törli a feltöltött fájlokat, az eredményt, a gyorsítótárat és a naplót. Nem vonható vissza.</p>
      <button type="button" class="gomb gomb-veszely gomb-kicsi" id="torles-gomb" style="margin-top:12px" ${A.sid ? "" : "disabled"}>${ikon("trash")}Végleges törlés</button></div>`;
  const k = $("#ai-kapcsolo");
  k.addEventListener("click", async () => {
    const be = k.getAttribute("aria-checked") !== "true";
    if (be && !(await megerosit({ cim: "Bekapcsolja az AI-kiolvasást?", szoveg: `A helyben ki nem olvasható szkennelt oldalak kitakart képe a(z) ${ai.host || "AI"} szolgáltatóhoz kerülhet. Bármikor kikapcsolhatja.`, igen: "Bekapcsolom" }))) return;
    try {
      const r = await postJson("/api/ai-hozzajarulas", { sid: A.sid, engedely: be });
      A.hozzajarulas = r.ai_hozzajarulas; A.naplo = r.adatkezelesi_naplo;
      if (A.eredmeny) A.eredmeny.ai_hozzajarulas = r.ai_hozzajarulas;
      adatChip(); toast(be ? "AI-kiolvasás engedélyezve." : "AI-kiolvasás kikapcsolva – minden a gépen marad.");
      adatPanel();
    } catch (e) { hiba(e); }
  });
  const uf = $("#ujra-feldolgoz");
  if (uf) uf.addEventListener("click", async () => {
    fiokZar($("#adat-panel"));
    toltBe("Újrafeldolgozás", FELDOLGOZAS_LEPESEK.slice(1)); toltAuto(0, 2, 1500);
    try { A.eredmeny = await postJson("/api/feldolgozas", { sid: A.sid, valaszok: A.valaszok }); await toltKi(true); frissit(); ugras(A.lepes === 1 ? 3 : A.lepes); toast("Újrafeldolgoztuk a dokumentumokat."); }
    catch (e) { await toltKi(false); hiba(e); }
  });
  $("#torles-gomb").addEventListener("click", async () => {
    if (!(await megerosit({ cim: "Végleg törli az adatait?", szoveg: "Az összes feltöltött fájl, az eredmény, a gyorsítótár és a napló azonnal törlődik erről a gépről. Ez nem vonható vissza.", igen: "Igen, törlöm", veszely: true }))) return;
    try { await postJson("/api/torles", { sid: A.sid }); } catch { /* már törölve */ }
    ujrakezd("Az adatait véglegesen töröltük.");
  });
  fiokNyit($("#adat-panel"));
}
function ujrakezd(uzenet) {
  tarol("esg_sid", null);
  A.sid = null; A.eredmeny = null; A.valaszok = {}; A.hozzajarulas = null; A.naplo = null;
  $$("dialog[open]").forEach((d) => d.close());
  frissit(); ugras(1);
  if (uzenet) toast(uzenet);
}

// ---------------------------------------------------------------- tanácsadói nézet
async function ugyfelPanel() {
  let lista;
  try { lista = await api("/api/ugyfelek"); } catch (e) { hiba(e); return; }
  $("#ugyfel-tartalom").innerHTML = `
    <p class="halvany">Ha könyvelőként vagy tanácsadóként több cégnek készít jelentést: itt látja az összes munkamenetet <b>ezen a gépen</b>. Semmi nem kerül máshová.</p>
    <div class="sor-gombok"><button type="button" class="gomb gomb-fo gomb-kicsi" id="uj-ugyfel">${ikon("upload")}Új cég kezdése</button></div>
    ${lista.length ? `<ul class="teendo-lista">${lista.map((u) => `<li class="teendo-elem" style="display:grid;grid-template-columns:auto 1fr auto;gap:14px;align-items:center;${u.sid === A.sid ? "border-color:var(--fo);box-shadow:0 0 0 3px var(--fo-hal)" : ""}">
        <span class="tema-ikon">${esc((u.cegnev || "?").slice(0, 1))}</span>
        <span><b>${esc(u.cegnev)}</b>${u.sid === A.sid ? ' <span class="allapot allapot-ok">most megnyitva</span>' : ""}
          <span class="kicsi halvany" style="display:block">${esc(String(u.datum).replace("T", " "))} · ${u.nyitott_kerdesek} nyitott kérdés · ${u.anomaliak} észrevétel · ${u.jovahagyva ? "jóváhagyva" : "nincs jóváhagyva"}</span>
          <span class="mini-csik" style="width:100%;margin-top:6px;display:block" role="img" aria-label="${u.keszultseg}% kész"><div style="width:${u.keszultseg}%"></div></span></span>
        <span style="display:flex;gap:6px"><button type="button" class="gomb gomb-masod gomb-kicsi" data-nyit="${esc(u.sid)}">Megnyitás</button>
          <button type="button" class="ikon-gomb" data-torol="${esc(u.sid)}" aria-label="${esc(u.cegnev)} törlése">${ikon("trash")}</button></span></li>`).join("")}</ul>`
      : `<div class="ures-allapot">${ikon("users")}<p>Még nincs munkamenet ezen a gépen.</p></div>`}`;
  $("#uj-ugyfel").addEventListener("click", () => { fiokZar($("#ugyfel-panel")); tarol("esg_sid", null); A.sid = null; A.eredmeny = null; A.valaszok = {}; frissit(); ugras(1); });
  $$("#ugyfel-tartalom [data-nyit]").forEach((b) => b.addEventListener("click", async () => {
    try {
      A.eredmeny = await api(`/api/eredmeny?sid=${encodeURIComponent(b.dataset.nyit)}`);
      A.sid = b.dataset.nyit; A.valaszok = {}; tarol("esg_sid", A.sid);
      fiokZar($("#ugyfel-panel")); frissit(); ugras(nyitottKerdesek().length ? 2 : 3);
      toast(`Megnyitva: ${(A.eredmeny.ceg && A.eredmeny.ceg.cegnev) || "cég"}`);
    } catch (e) { hiba(e); }
  }));
  $$("#ugyfel-tartalom [data-torol]").forEach((b) => b.addEventListener("click", async () => {
    if (!(await megerosit({ cim: "Törli ezt a céget?", szoveg: "A munkamenet és a feltöltött dokumentumok véglegesen törlődnek erről a gépről.", igen: "Törlés", veszely: true }))) return;
    try { await api(`/api/ugyfelek/${encodeURIComponent(b.dataset.torol)}`, { method: "DELETE" }); } catch (e) { hiba(e); return; }
    if (b.dataset.torol === A.sid) { ujrakezd(); fiokNyit($("#ugyfel-panel")); }
    toast("Törölve."); ugyfelPanel();
  }));
  fiokNyit($("#ugyfel-panel"));
}

// ---------------------------------------------------------------- Kalauz (első indításkor)
const KALAUZ = [
  ["leaf", "Üdvözöljük!", "Ez az eszköz a cég saját számláiból és tábláiból elkészíti az ESG-jelentést (VSME) és a beszállítói kérdőívet. Szakértelem nem kell hozzá – végigvezetjük."],
  ["upload", "1. Feltölti a dokumentumokat", "Áram-, gáz-, vízszámlák, tankolások, bérszámfejtés… Húzza be az egész mappát. Szkennelt papírt is elolvasunk."],
  ["help", "2. Válaszol pár kérdésre", "Amit a papírokból nem látunk (pl. van-e környezetvédelmi szabályzat), azt egyszerű igen/nem kérdésekkel kérdezzük meg."],
  ["target", "3. Megmutatjuk, mi hiányzik", "A jobb oldali „Teendők” sáv mindig megmondja, mi a következő lépés, és egy kattintással odavisz, ahol valami hiányzik. Minden szám mellett látja, melyik számlából jön."],
  ["shield", "4. Jóváhagyja és letölti", "Nevével jóváhagyja, és letölti a PDF-jelentést, a kitöltött kérdőívet és a gépi formátumot. Az adatok végig a gépén maradnak."],
];
let kalauzIdx = 0;
function kalauzRajz() {
  const [ik, cim, szoveg] = KALAUZ[kalauzIdx];
  const utolso = kalauzIdx === KALAUZ.length - 1;
  $("#kalauz-tartalom").innerHTML = `<div class="kalauz-kep" aria-hidden="true"><span class="nagy-ikon">${ikon(ik)}</span></div>
    <div class="kalauz-test"><p class="felcim">${kalauzIdx + 1} / ${KALAUZ.length}</p><h2 id="kalauz-cim">${esc(cim)}</h2><p>${esc(szoveg)}</p>
      <div class="kalauz-lab"><div class="kalauz-pottyok" aria-hidden="true">${KALAUZ.map((_, i) => `<i class="${i === kalauzIdx ? "aktiv" : ""}"></i>`).join("")}</div>
        <div style="display:flex;gap:8px">${kalauzIdx ? `<button type="button" class="gomb gomb-szellem gomb-kicsi" id="k-vissza">Vissza</button>` : `<button type="button" class="gomb gomb-szellem gomb-kicsi" id="k-kihagy">Kihagyom</button>`}
          <button type="button" class="gomb gomb-fo gomb-kicsi" id="k-tovabb">${utolso ? "Kezdjük!" : "Tovább"}${ikon("arrow-right")}</button></div></div></div>`;
  $("#k-tovabb").addEventListener("click", () => { if (utolso) kalauzZar(); else { kalauzIdx++; kalauzRajz(); } });
  const v = $("#k-vissza"); if (v) v.addEventListener("click", () => { kalauzIdx--; kalauzRajz(); });
  const kh = $("#k-kihagy"); if (kh) kh.addEventListener("click", kalauzZar);
  $("#k-tovabb").focus();
}
function kalauzNyit() { kalauzIdx = 0; kalauzRajz(); $("#kalauz").showModal(); document.body.classList.add("zarva"); $("#k-tovabb").focus(); }
function kalauzZar() {
  tarol("esg_kalauz", "1");
  $("#kalauz").close();
  if (A.eredmeny) { const kg = $("#kov-gomb"); if (kg) villantat(kg); } else villantat($("#dropzone"));
}

// ---------------------------------------------------------------- indulás
function frissit() {
  adatChip();
  rajzolTeendok();
  $$("#lepesek .lepes").forEach((b) => { b.disabled = !lepesElerheto(Number(b.dataset.lepes)); });
  if (A.eredmeny && A.eredmeny._demo) toast("DEMÓ-üzem: a számítási motor nincs bekötve.", "hiba");
}
function billentyuk() {
  document.addEventListener("keydown", (e) => {
    if (A.lepes !== 2 || A.listaNezet || $$("dialog[open]").length || e.metaKey || e.ctrlKey || e.altKey) return;
    if (["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName)) return;
    const k = (A.eredmeny?.kerdesek || [])[A.kerdesIdx];
    if (!k || k.tipus !== "igen_nem") return;
    if (e.key === "i" || e.key === "I") { e.preventDefault(); valaszt(k.id, true); }
    if (e.key === "n" || e.key === "N") { e.preventDefault(); valaszt(k.id, false); }
  });
}
async function indul() {
  dialogusokBeallit();
  fogalmakBeallit();
  feltoltesBeallit();
  billentyuk();
  document.addEventListener("pointerdown", hullam);
  $$("#lepesek .lepes").forEach((b) => b.addEventListener("click", () => ugras(Number(b.dataset.lepes))));
  $$("[data-ugras]").forEach((b) => b.addEventListener("click", () => ugras(Number(b.dataset.ugras))));
  $("#valasz-gomb").addEventListener("click", () => valaszokKuld());
  $("#kerdes-vissza").addEventListener("click", () => { if (A.kerdesIdx > 0) { A.kerdesIdx--; rajzolKerdesek("anim-vissza"); } });
  $("#nezet-valto").addEventListener("click", () => { $$("#kerdesek [data-szam]").forEach(szamValasz); A.listaNezet = !A.listaNezet; rajzolKerdesek(); });
  $("#adat-chip").addEventListener("click", adatPanel);
  $("#teendo-valto").addEventListener("click", () => {
    const ny = $(".teendo").classList.toggle("nyitva");
    $("#teendo-valto").setAttribute("aria-expanded", String(ny));
    $("#teendo-valto").textContent = ny ? "Lista elrejtése" : "Összes teendő";
  });
  $("#ugyfel-gomb").addEventListener("click", ugyfelPanel);
  $("#kalauz-gomb").addEventListener("click", kalauzNyit);
  $("#kalauz").addEventListener("close", () => { tarol("esg_kalauz", "1"); if (!$$("dialog[open]").length) document.body.classList.remove("zarva"); });
  try { A.meta = await api("/api/meta"); } catch (e) { hiba(e); }
  const sid = olvas("esg_sid");
  if (sid) {
    try { A.eredmeny = await api(`/api/eredmeny?sid=${encodeURIComponent(sid)}`); A.sid = sid; await naploBetolt(); }
    catch { tarol("esg_sid", null); }
  }
  frissit();
  const kerdesVan = A.eredmeny && nyitottKerdesek().length;
  const mentett = Number(olvas("esg_lepes")) || 0;
  ugras(!A.eredmeny ? 1 : mentett >= 2 ? mentett : kerdesVan ? 2 : 3, { fokusz: false });
  if (!olvas("esg_kalauz")) setTimeout(kalauzNyit, MOZGAS ? 450 : 0);
}
indul();
