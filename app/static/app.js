// ESG Partner – egyoldalas felület (vanilla JS, külső függőség nélkül).
// 1. dokumentumok → 2. kérdések → 3. ellenőrzés → 4. jóváhagyás és letöltés.
// A 3. lépés tetején a „Teendők” lista mindig megmondja, mi hiányzik, és egy koppintással odavisz.
"use strict";

const A = { sid: null, eredmeny: null, meta: null, lepes: 1, valaszok: {}, kerdesIdx: 0, listaNezet: false, szuro: "mind", naplo: null, hozzajarulas: null, valaszHibak: {}, bench: null };
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ikon = (n) => `<svg aria-hidden="true"><use href="#i-${n}"/></svg>`;
const MOZGAS = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const varj = (ms) => new Promise((ok) => setTimeout(ok, MOZGAS ? ms : 0));
const nyil = ikon("right");

// ---------------------------------------------------------------- segédek
function huSzam(x, d) {
  if (x === null || x === undefined || x === "") return "–";
  return new Intl.NumberFormat("hu-HU", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }).format(x);
}
function ertekSzoveg(m) {
  if (m.ertek === null || m.ertek === undefined) return null;
  if (m.tipus === "logikai") return m.ertek ? "Igen" : "Nem";
  return huSzam(m.ertek, m.tizedes);
}
function tarol(k, v) { try { v === null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch { /* privát mód */ } }
function olvas(k) { try { return localStorage.getItem(k); } catch { return null; } }
function hirdet(t) { const h = $("#hirdeto"); h.textContent = ""; setTimeout(() => { h.textContent = t; }, 60); }
async function api(url, o = {}) {
  const r = await fetch(url, { credentials: "same-origin", ...o });
  let d = null;
  try { d = await r.json(); } catch { /* nem JSON */ }
  if (!r.ok) {
    const e = new Error((d && (d.hiba || d.detail)) || (r.status === 413 ? "A feltöltés túl nagy. Válasszon kevesebb fájlt vagy kisebb ZIP-csomagot." : `A szerver hibát jelzett (${r.status}).`));
    if (d && d.mezok) e.mezok = d.mezok;  // érvénytelen hiánypótló válaszok, kérdésenként
    throw e;
  }
  return d;
}
const postJson = (url, body) => api(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
function postForm(url, mezok) {
  const fd = new FormData(); fd.append("sid", A.sid);
  for (const [k, v] of Object.entries(mezok)) fd.append(k, v);
  return api(url, { method: "POST", body: fd });
}
function toast(szoveg, hibas = false) {
  const t = document.createElement("div");
  t.className = `toast${hibas ? " hiba" : ""}`;
  t.setAttribute("role", hibas ? "alert" : "status");
  t.textContent = szoveg;
  $("#toastok").append(t);
  setTimeout(() => { t.classList.add("ki"); setTimeout(() => t.remove(), 300); }, hibas ? 6000 : 2800);
}
const hiba = (e) => toast(e && e.message ? e.message : String(e), true);
function megerosit({ cim, szoveg, igen = "Igen", nem = "Mégse", veszely = false }) {
  const d = $("#megerosit");
  $("#megerosit-cim").textContent = cim;
  $("#megerosit-szoveg").textContent = szoveg;
  const g = $("#megerosit-igen"); g.textContent = igen; g.className = `gomb ${veszely ? "gomb-veszely" : "gomb-fo"}`;
  $('button[value="nem"]', d).textContent = nem;
  d.returnValue = ""; d.showModal();
  return new Promise((ok) => d.addEventListener("close", () => ok(d.returnValue === "igen"), { once: true }));
}

// dokumentum-hivatkozás: „villamos_energia: 5. hó” → „Villanyszámla: 5. hó”, útvonalból csak a fájlnév
const TIPUS_NEV = { villamos_energia: "villanyszámla", foldgaz: "gázszámla", tavho: "távhőszámla", viz: "vízszámla", uzemanyag: "üzemanyag-kivonat", pb_gaz: "PB-gáz", hulladek: "hulladék", flotta: "flotta", hr: "bérszámfejtés", baleset: "baleseti nyilvántartás", napelem: "napelem" };
function emberiDok(d) {
  if (!d) return "";
  let s = String(d);
  const m = s.match(/^([a-z_]+):\s*(.*)$/);
  if (m && TIPUS_NEV[m[1]]) return `${TIPUS_NEV[m[1]][0].toUpperCase() + TIPUS_NEV[m[1]].slice(1)}: ${m[2]}`;
  return s.split("/").pop(); // a fájlnév marad: a felhasználó ez alapján találja meg a saját mappájában
}

// ---------------------------------------------------------------- töltő
let toltIdo = null;
function toltBe(cim, lepesek = []) {
  $("#tolto-szoveg").textContent = cim;
  $("#tolto-lepesek").innerHTML = lepesek.map((l) => `<li>${esc(l)}</li>`).join("");
  $("#tolto").hidden = false; document.body.classList.add("zarva"); toltLepes(0);
}
function toltLepes(n) { $$("#tolto-lepesek li").forEach((li, i) => { li.className = i < n ? "kesz" : i === n ? "most" : ""; }); }
function toltAuto(tol, ig, ms = 1300) { clearInterval(toltIdo); let n = tol; toltLepes(n); toltIdo = setInterval(() => { if (n < ig) toltLepes(++n); else clearInterval(toltIdo); }, ms); }
async function toltKi(ok = true) {
  clearInterval(toltIdo);
  if (ok && $$("#tolto-lepesek li").length) { toltLepes(99); await varj(380); }
  $("#tolto").hidden = true;
  if (!$$("dialog[open]").length) document.body.classList.remove("zarva");
}
async function futtat(cim, fn) { toltBe(cim); try { const r = await fn(); await toltKi(); return r; } catch (e) { await toltKi(false); hiba(e); return null; } }

// ---------------------------------------------------------------- lapok
function lapNyit(d) { if (d.open) return; d.classList.remove("zar"); d.showModal(); document.body.classList.add("zarva"); }
function lapZar(d) {
  if (!d.open) return;
  if (!MOZGAS || !d.classList.contains("lap")) { d.close(); return; }
  d.classList.add("zar");
  d.addEventListener("animationend", () => { d.classList.remove("zar"); d.close(); }, { once: true });
}
function dialogusok() {
  $$("dialog").forEach((d) => {
    d.addEventListener("cancel", (e) => { if (d.classList.contains("lap")) { e.preventDefault(); lapZar(d); } });
    d.addEventListener("close", () => { if (!$$("dialog[open]").length && $("#tolto").hidden) document.body.classList.remove("zarva"); });
    d.addEventListener("click", (e) => { if (e.target === d && d.classList.contains("lap")) lapZar(d); });
    $$("[data-bezar]", d).forEach((b) => b.addEventListener("click", () => lapZar(d)));
  });
}
function szamlal(el, cel, ms = 1000) {
  if (!MOZGAS) { el.textContent = cel; return; }
  const kezd = Number(el.dataset.v || 0), t0 = performance.now(); el.dataset.v = cel;
  const lep = (t) => { const p = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - p, 3); el.textContent = Math.round(kezd + (cel - kezd) * e); if (p < 1) requestAnimationFrame(lep); };
  requestAnimationFrame(lep);
}
function villantat(el) {
  if (!el) return;
  el.scrollIntoView({ behavior: MOZGAS ? "smooth" : "auto", block: "center" });
  el.classList.remove("villan"); void el.offsetWidth; el.classList.add("villan");
}

// fogalomtár (Esc-pel bezárható buborék)
let bub = null;
function fogalomJelek(sz) {
  const f = (A.meta && A.meta.fogalmak) || {};
  return Object.keys(f).filter((k) => sz && sz.includes(k)).slice(0, 1)
    .map((k) => `<button type="button" class="fogalom" data-fogalom="${esc(k)}" aria-label="Mit jelent: ${esc(k)}? ${esc(f[k])}">?</button>`).join("");
}
function bubMutat(g) {
  bubRejt();
  const k = g.dataset.fogalom, f = (A.meta && A.meta.fogalmak) || {};
  bub = document.createElement("div"); bub.className = "buborek"; bub.setAttribute("role", "tooltip");
  bub.innerHTML = `<b>${esc(k)}</b> – ${esc(f[k])}`;
  document.body.append(bub);
  const r = g.getBoundingClientRect(), b = bub.getBoundingClientRect();
  bub.style.left = `${Math.max(12, Math.min(innerWidth - b.width - 12, r.left + r.width / 2 - b.width / 2)) + scrollX}px`;
  bub.style.top = `${(r.top - b.height - 10 > 8 ? r.top - b.height - 10 : r.bottom + 10) + scrollY}px`;
}
function bubRejt() { if (bub) { bub.remove(); bub = null; } }
function fogalmak() {
  document.addEventListener("mouseover", (e) => { const g = e.target.closest(".fogalom"); if (g) bubMutat(g); });
  document.addEventListener("mouseout", (e) => { if (e.target.closest(".fogalom")) bubRejt(); });
  document.addEventListener("focusin", (e) => { const g = e.target.closest && e.target.closest(".fogalom"); g ? bubMutat(g) : bubRejt(); });
  document.addEventListener("click", (e) => { const g = e.target.closest(".fogalom"); if (g) { e.stopPropagation(); bub ? bubRejt() : bubMutat(g); } }, true);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") bubRejt(); });
  addEventListener("scroll", bubRejt, { passive: true });
}

// ---------------------------------------------------------------- mi hiányzik?
function nyitottKerdesek() { return (A.eredmeny?.kerdesek || []).filter((k) => !(k.id in A.valaszok) && (k.valasz === null || k.valasz === undefined)); }
function mezoDb(a) { return (A.eredmeny?.mezok || []).filter((m) => m.allapot === a).length; }
function keszultseg() { const m = A.eredmeny?.mezok || []; return m.length ? Math.round(100 * m.filter((x) => x.ertek !== null && x.ertek !== undefined).length / m.length) : 0; }
const atnezve = () => !!(A.sid && olvas(`esg_atnezve_${A.sid}`));
const letoltve = () => !!(A.sid && olvas(`esg_letoltve_${A.sid}`));
// Mintától eltérő mezők (csak ha van érvényes fejlesztési referencia). Az átnézést a darabszámmal együtt
// jegyezzük meg: ha egy javítás után más lesz a szám, a figyelmeztetés újra megjelenik.
const elteresDb = () => (A.eredmeny?.referencia?.elteresek || []).length;
const elteresAtnezve = () => !!(A.sid && olvas(`esg_elteres_atnezve_${A.sid}`) === String(elteresDb()));
function elteresekEllenorzese() { A.szuro = "minta"; ugras(3); setTimeout(() => villantat($("#szurok")), 400); }

function teendok() {
  const e = A.eredmeny; if (!e) return [];
  const nyitott = nyitottKerdesek();
  const kerdesMezok = new Set(nyitott.flatMap((k) => k.mezok || []));
  const hiany = (e.mezok || []).filter((m) => m.allapot === "kerdes" && !kerdesMezok.has(m.id));
  const an = e.anomaliak || [];
  const t = [];
  (e.feltoltes_figyelmeztetesek || []).forEach((f) => t.push({ szin: "piros", cim: "Hiányos feltöltés", al: f, akcio: () => ugras(1) }));
  if (nyitott.length) t.push({ szin: "piros", cim: `${nyitott.length} kérdés vár válaszra`, al: "Kb. 10 másodperc kérdésenként", akcio: () => { ugras(2); kerdesUgras(nyitott[0].id); } });
  if (hiany.length) t.push({ szin: "piros", cim: `${hiany.length} adat hiányzik`, al: hiany.slice(0, 2).map((m) => m.megnevezes).join(", ") + (hiany.length > 2 ? "…" : ""), akcio: () => { A.szuro = "kerdes"; ugras(3); setTimeout(() => villantat($(`#sor-${hiany[0].id}`)), 400); } });
  if (an.length && !atnezve()) t.push({ szin: "sarga", cim: `${an.length} dolgot nézzen meg`, al: an[0].leiras, akcio: () => { A.szuro = "figy"; ugras(3); setTimeout(() => villantat($("#temak .lista")), 400); } });
  if (elteresDb() && !elteresAtnezve()) t.push({ szin: "sarga", cim: `${elteresDb()} mező eltér a mintától`, al: "Nézze meg letöltés előtt – a beadandó JSON-ba a számolt érték kerül", akcio: elteresekEllenorzese });
  if (!e.jovahagyas) t.push({ szin: "szurke", cim: "Jóváhagyás", al: "A nevével igazolja, hogy átnézte", akcio: () => { ugras(4); setTimeout(() => { const n = $("#j-nev"); if (n) { villantat($("#jovahagyas .jovahagy")); n.focus({ preventScroll: true }); } }, 400); } });
  else if (!letoltve()) t.push({ szin: "szurke", cim: "Jelentés letöltése", al: "PDF, kérdőív, gépi formátum", akcio: () => { ugras(4); setTimeout(() => villantat($("#letoltes-fo")), 400); } });
  return t;
}

// ---------------------------------------------------------------- lépések
const lepesElerheto = (n) => n === 1 || !!A.eredmeny;
function lepesKesz(n) {
  if (!A.eredmeny) return false;
  if (n === 1) return true;
  if (n === 2) return !nyitottKerdesek().length;
  if (n === 3) return !mezoDb("kerdes") && (atnezve() || !(A.eredmeny.anomaliak || []).length);
  return !!A.eredmeny.jovahagyas && letoltve();
}
function lepesSav() {
  $$("#lepesek .lepes").forEach((b) => {
    const i = Number(b.dataset.lepes);
    b.classList.toggle("aktiv", i === A.lepes);
    b.classList.toggle("kesz", i !== A.lepes && lepesKesz(i));
    b.classList.toggle("hiany", !!A.eredmeny && ((i === 2 && nyitottKerdesek().length > 0) || (i === 3 && mezoDb("kerdes") > 0)));
    b.disabled = !lepesElerheto(i);
    if (i === A.lepes) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
  });
}
async function ugras(n, { fokusz = true } = {}) {
  if (!lepesElerheto(n)) return;
  const regi = $(`#lepes-${A.lepes}`);
  if (A.lepes !== n && regi && !regi.hidden && MOZGAS) { regi.classList.add("ki"); await varj(170); regi.classList.remove("ki"); }
  A.lepes = n;
  for (let i = 1; i <= 4; i++) $(`#lepes-${i}`).hidden = i !== n;
  if (n === 1) rajz1();
  if (n === 2) rajz2("");
  if (n === 3) rajz3();
  if (n === 4) rajz4();
  lepesSav();
  scrollTo({ top: 0, behavior: MOZGAS ? "smooth" : "auto" });
  if (fokusz) { const c = $(`#c${n}`); c.setAttribute("tabindex", "-1"); c.focus({ preventScroll: true }); }
  tarol("esg_lepes", String(n));
}

// ---------------------------------------------------------------- 1. feltöltés
const KAT = [["cegadatok", "Cégadatok (00_cegadatok.json)"], ["villamos_energia", "Villanyszámlák"], ["foldgaz", "Gázszámlák"], ["tavho", "Távhőszámlák"], ["viz", "Vízszámlák"],
  ["uzemanyag", "Üzemanyag-kivonatok"], ["pb_gaz", "PB-gáz"], ["flotta", "Járműflotta (Excel)"], ["hr", "Bérszámfejtés, létszám (Excel)"], ["baleset", "Munkabaleseti nyilvántartás"], ["hulladek", "Hulladék-nyilvántartás"], ["napelem", "Napelemes termelés"]];
function rajz1() {
  const db = {}; (A.eredmeny?.dokumentumok || []).forEach((d) => { db[d.tipus] = (db[d.tipus] || 0) + 1; });
  $("#dok-ellenorzo").innerHTML = KAT.map(([k, n]) => {
    const v = db[k] || 0;
    const jel = !A.eredmeny ? "" : v ? `<span class="halk">${v} db</span>` : `<span class="halk">nincs</span>`;
    return `<li><div class="sor-statikus"><span class="pont-jel ${!A.eredmeny ? "p-szurke" : v ? "p-zold" : "p-szurke"}"></span><span class="sor-fo">${esc(n)}</span>${jel}</div></li>`;
  }).join("");
  const mc = (A.meta && A.meta.mintacegek) || [];
  $("#mintacegek").innerHTML = mc.map((c) => `<li><button type="button" class="sor" data-minta="${esc(c.mappa)}">
    <span class="betu">${esc(c.cegnev.slice(0, 1))}</span><span class="sor-fo"><b>${esc(c.cegnev)}</b><span class="halk">Kitalált adatokkal</span></span>${nyil}</button></li>`).join("");
  $$("#mintacegek [data-minta]").forEach((b) => b.addEventListener("click", () => {
    const fd = new FormData(); fd.append("mintaceg", b.dataset.minta);
    kuldes(fd, b.querySelector("b").textContent);
  }));
}
async function bejar(entry, ut, ki) {
  if (entry.isFile) await new Promise((ok) => entry.file((f) => { ki.push([f, ut + f.name]); ok(); }, ok));
  else if (entry.isDirectory) {
    const o = entry.createReader(); let t;
    do { t = await new Promise((ok) => o.readEntries(ok, () => ok([]))); for (const e of t) await bejar(e, ut + entry.name + "/", ki); } while (t.length);
  }
}
function meretSz(b) { const mib = 1024 * 1024; return b < mib ? `${huSzam(b)} bájt` : `${huSzam(b / mib, 1)} MB`; }
async function feltolt(parok) {
  if (!parok.length) return toast("Nem választott ki fájlt.", true);
  const meret = parok.reduce((o, [f]) => o + f.size, 0), hatar = A.meta?.feltoltes_max_bajt;
  if (hatar && meret > hatar) return toast(`A kiválasztott fájlok ${meretSz(meret)}-osak, a határ ${meretSz(hatar)}. Válasszon kevesebb fájlt vagy kisebb ZIP-et.`, true);
  const fd = new FormData();
  for (const [f, ut] of parok) { fd.append("files", f, f.name); fd.append("paths", ut); }
  await kuldes(fd, `${parok.length} fájl`, false);
}
const FELD = ["Feltöltés, titkosítva", "Számlák és táblák kiolvasása", "Számolás a módszertan szerint", "Hiányok és furcsaságok keresése"];
// Feltöltés → (saját fájloknál) megerősítés: melyik céget dolgozzuk fel → feldolgozás. A mintacég gombja maga a megerősítés.
async function kuldes(fd, nev, azonnal = true) {
  toltBe(azonnal ? `${nev} feldolgozása` : `${nev} feltöltése`, azonnal ? FELD : ["Feltöltés, titkosítva"]);
  let r;
  try {
    r = await api("/api/ceg", { method: "POST", body: fd });
    A.sid = r.sid; tarol("esg_sid", r.sid); A.eredmeny = null; A.valaszok = {}; A.valaszHibak = {}; A.kerdesIdx = 0; A.szuro = "mind"; A.bench = null;
    frissit();
  } catch (e) { await toltKi(false); hiba(e); return; }
  if (azonnal) { await feldolgoz(r.cegek && r.cegek.length === 1 ? r.cegek[0] : null, true); return; }
  await toltKi();
  megerosites(r);
}
function megerosites(r) {
  const cegek = r.cegek || [], hely = $("#megerosites");
  let valasztott = cegek.length === 1 ? 0 : -1;
  const hol = (c) => (c.mappa === "." ? "a feltöltés gyökere" : c.mappa);
  const rajz = () => {
    hely.innerHTML = `<div class="kartya"><h3>${huSzam(r.osszes_fajl ?? r.fajlok.length)} fájl megérkezett.</h3>
      <p>${cegek.length > 1 ? `${cegek.length} céget találtunk. Melyiket dolgozzuk fel?` : cegek.length ? "Ezt a céget dolgozzuk fel:" : ""}</p></div>
      ${cegek.length ? `<ul class="lista" style="margin-top:10px">${cegek.map((c, i) => `<li><button type="button" class="sor valaszto" data-ceg="${i}" aria-pressed="${i === valasztott}">
        <span class="kor-jel" aria-hidden="true"></span><span class="sor-fo"><b>${esc(c.cegnev)}</b><span class="halk">${esc(hol(c))} · ${huSzam(c.fajlok)} fájl</span></span></button></li>`).join("")}</ul>` : ""}
      ${(r.figyelmeztetesek || []).map((f) => `<div class="figy"><span class="pont-jel"></span><span>${esc(f)}</span></div>`).join("")}
      <p class="halk" style="font-size:14px;margin-top:12px">A szövegfelismerés és a számolás cégenként egy-két percig is tarthat.</p>
      <button type="button" class="gomb gomb-fo gomb-szeles" id="feld-indit" style="margin-top:14px" ${cegek.length > 1 && valasztott < 0 ? "disabled" : ""}>Feldolgozás indítása</button>`;
    $$("[data-ceg]", hely).forEach((b) => b.addEventListener("click", () => { valasztott = Number(b.dataset.ceg); rajz(); }));
    $("#feld-indit").addEventListener("click", () => { if (cegek.length > 1 && valasztott < 0) return; feldolgoz(cegek[valasztott] || null); });
  };
  rajz();
  villantat(hely.firstElementChild);
}
async function feldolgoz(ceg, marBe = false) {
  if (!marBe) toltBe(`${ceg ? ceg.cegnev : "A cég"} feldolgozása`, FELD);
  try {
    toltAuto(1, 3, 1300);
    A.eredmeny = await postJson("/api/feldolgozas", ceg ? { sid: A.sid, ceg: ceg.mappa } : { sid: A.sid });
    await toltKi();
    $("#megerosites").innerHTML = "";
    const ny = nyitottKerdesek().length;
    toast(ny ? `${(A.eredmeny.dokumentumok || []).length} dokumentum kész. Még ${ny} kérdés.` : "Minden adatot megtaláltunk.");
    frissit(); ugras(ny ? 2 : 3);
  } catch (e) { await toltKi(false); hiba(e); }
}
function feltoltesBeallit() {
  const dz = $("#dropzone"); let n = 0;
  dz.addEventListener("dragenter", (e) => { e.preventDefault(); n++; dz.classList.add("rajta"); });
  dz.addEventListener("dragover", (e) => e.preventDefault());
  dz.addEventListener("dragleave", () => { if (--n <= 0) { n = 0; dz.classList.remove("rajta"); } });
  dz.addEventListener("drop", async (e) => {
    e.preventDefault(); n = 0; dz.classList.remove("rajta");
    const parok = [], be = [...(e.dataTransfer.items || [])].map((it) => it.webkitGetAsEntry && it.webkitGetAsEntry()).filter(Boolean);
    if (be.length) { for (const x of be) await bejar(x, "", parok); } else for (const f of e.dataTransfer.files) parok.push([f, f.name]);
    feltolt(parok);
  });
  dz.addEventListener("click", (e) => { if (!e.target.closest("label, input")) $("#fajl-input").click(); });
  dz.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target === dz) { e.preventDefault(); $("#fajl-input").click(); } });
  $("#mappa-input").addEventListener("change", (e) => { feltolt([...e.target.files].map((f) => [f, f.webkitRelativePath || f.name])); e.target.value = ""; });
  $("#fajl-input").addEventListener("change", (e) => { feltolt([...e.target.files].map((f) => [f, f.name])); e.target.value = ""; });
}

// ---------------------------------------------------------------- 2. kérdések
const kv = (k) => (k.id in A.valaszok ? A.valaszok[k.id] : k.valasz);
function miert(k) {
  const m = (k.mezok || []).map((id) => (A.eredmeny.mezok || []).find((x) => x.id === id)).filter(Boolean);
  return m.length ? `A jelentésben: ${m.map((x) => x.megnevezes).join(", ")}` : "";
}
function kerdesHtml(k, i, n, anim) {
  const v = kv(k);
  const bev = k.tipus === "igen_nem"
    ? `<div class="valaszok" role="group" aria-label="Válasz"><button type="button" class="valasz" data-k="${esc(k.id)}" data-v="igen" aria-pressed="${v === true}">${ikon("check")}Igen</button><button type="button" class="valasz" data-k="${esc(k.id)}" data-v="nem" aria-pressed="${v === false}">${ikon("check")}Nem</button></div>`
    : `<div class="szam-sor"><label class="sr-only" for="sz-${esc(k.id)}">${esc(k.kerdes)}</label><div class="mezo-egys"><input id="sz-${esc(k.id)}" class="mezo" type="text" inputmode="${k.tipus === "egesz" ? "numeric" : "decimal"}" autocomplete="off" data-szam="${esc(k.id)}" data-tipus="${esc(k.tipus)}" value="${v ?? ""}" placeholder="0" aria-describedby="vh-${esc(k.id)}" ${A.valaszHibak[k.id] ? 'aria-invalid="true"' : ""}><span>${esc(k.mertekegyseg || "")}</span></div>
       ${A.listaNezet ? "" : `<button type="button" class="gomb gomb-fo" data-szam-ok="${esc(k.id)}">Kész</button>`}</div>
       <p class="valasz-hiba" id="vh-${esc(k.id)}" role="alert" ${A.valaszHibak[k.id] ? "" : "hidden"}>${esc(A.valaszHibak[k.id] || "")}</p>`;
  return `<div class="kerdes ${anim}" id="kerdes-${esc(k.id)}">${A.listaNezet ? `<p class="kerdes-sz">${i + 1} / ${n}</p>` : ""}
    <h2 class="kerdes-szoveg">${esc(k.kerdes)}${fogalomJelek(k.kerdes)}</h2><p class="kerdes-miert">${esc(miert(k))}</p>${bev}</div>`;
}
function rajz2(anim = "elore") {
  const ks = A.eredmeny.kerdesek || [], hely = $("#kerdesek");
  $("#nezet-valto").setAttribute("aria-pressed", String(A.listaNezet));
  $("#nezet-valto").textContent = A.listaNezet ? "Egyesével" : "Mind egy listában";
  if (!ks.length) { hely.innerHTML = `<h2 class="cim">Nincs kérdésünk.</h2><p class="alcim">Minden adatot megtaláltunk a dokumentumokban.</p>`; $("#kerdes-vissza").hidden = true; return; }
  A.kerdesIdx = Math.max(0, Math.min(A.kerdesIdx, ks.length - 1));
  const potyok = `<div class="potyok" aria-hidden="true">${ks.map((k, i) => `<i class="${!A.listaNezet && i === A.kerdesIdx ? "most" : kv(k) != null ? "kesz" : ""}"></i>`).join("")}</div>`;
  const sz = `<p class="kerdes-sz">${A.kerdesIdx + 1} / ${ks.length}</p>`;
  hely.classList.toggle("kerdes-lista", A.listaNezet);
  hely.innerHTML = A.listaNezet ? potyok + ks.map((k, i) => kerdesHtml(k, i, ks.length, "")).join("") : potyok + sz + kerdesHtml(ks[A.kerdesIdx], A.kerdesIdx, ks.length, MOZGAS ? anim : "");
  $("#kerdes-vissza").style.visibility = A.listaNezet || A.kerdesIdx === 0 ? "hidden" : "visible";
  $$(".valasz", hely).forEach((b) => b.addEventListener("click", () => valaszt(b.dataset.k, b.dataset.v === "igen")));
  $$("[data-szam]", hely).forEach((inp) => {
    inp.addEventListener("input", () => szamValasz(inp));
    inp.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); if (szamValasz(inp)) kovetkezo(); } });
  });
  $$("[data-szam-ok]", hely).forEach((b) => b.addEventListener("click", () => { if (szamValasz($(`[data-szam="${b.dataset.szamOk}"]`))) kovetkezo(); }));
  if (!A.listaNezet && anim) { const i = $("[data-szam]", hely); if (i) i.focus({ preventScroll: true }); }
}
function szamEllenoriz(szoveg, tipus) {
  const s = String(szoveg ?? "").trim().replace(/[\s\u00a0]/g, "").replace(",", ".");
  if (s === "") return { ures: true };
  const pelda = tipus === "egesz" ? "12" : "12,5";
  if (!/^-?\d+(\.\d+)?$/.test(s)) return { hiba: `„${szoveg}” nem szám. Például: ${pelda}` };
  const n = Number(s);
  if (n < 0) return { hiba: "Az érték nem lehet negatív." };
  if (tipus === "egesz" && !Number.isInteger(n)) return { hiba: "Ide egész számot írjon (pl. 0, 1, 2)." };
  return { ertek: n };
}
// beolvassa a mezőt; hibánál jelöli, és false-t ad
function szamValasz(inp) {
  if (!inp) return true;
  const id = inp.dataset.szam, e = szamEllenoriz(inp.value, inp.dataset.tipus);
  if (e.ertek !== undefined) A.valaszok[id] = e.ertek; else delete A.valaszok[id];
  if (e.hiba) A.valaszHibak[id] = e.hiba; else delete A.valaszHibak[id];
  inp.toggleAttribute("aria-invalid", !!e.hiba);
  const p = $(`#vh-${CSS.escape(id)}`); if (p) { p.textContent = e.hiba || ""; p.hidden = !e.hiba; }
  lepesSav();
  return !e.hiba;
}
async function valaszt(id, v) {
  A.valaszok[id] = v;
  $$(`.valasz[data-k="${id}"]`).forEach((b) => b.setAttribute("aria-pressed", String((b.dataset.v === "igen") === v)));
  hirdet(v ? "Igen" : "Nem"); lepesSav();
  if (A.listaNezet) return;
  await varj(320); kovetkezo();
}
function kovetkezo() {
  const ks = A.eredmeny.kerdesek || [];
  const kov = ks.findIndex((k, i) => i > A.kerdesIdx && kv(k) == null), any = ks.findIndex((k) => kv(k) == null);
  if (kov >= 0) A.kerdesIdx = kov;
  else if (any >= 0 && any !== A.kerdesIdx) A.kerdesIdx = any;
  else if (any < 0) { rajz2(""); $("#valasz-gomb").focus(); hirdet("Minden kérdésre válaszolt."); return; }
  rajz2("elore");
}
function kerdesUgras(id) { const i = (A.eredmeny.kerdesek || []).findIndex((k) => k.id === id); if (i >= 0) { A.kerdesIdx = i; A.listaNezet = false; rajz2("elore"); } }
function valaszHibakMutat(hibak) {
  A.valaszHibak = { ...hibak };
  const elso = Object.keys(hibak)[0];
  toast(`${Object.keys(hibak).length} válasz javítandó.`, true);
  kerdesUgras(elso);
  setTimeout(() => { const i = $(`[data-szam="${CSS.escape(elso)}"]`); if (i) i.focus(); }, 50);
}
async function valaszokKuld() {
  $$("#kerdesek [data-szam]").forEach(szamValasz);
  if (Object.keys(A.valaszHibak).length) return valaszHibakMutat(A.valaszHibak);
  const ny = nyitottKerdesek();
  if (ny.length && !(await megerosit({ cim: `Még ${ny.length} kérdés maradt`, szoveg: "Ezek az adatok üresen maradnak. Később is pótolhatja őket.", igen: "Továbblépek", nem: "Inkább válaszolok" }))) { kerdesUgras(ny[0].id); return; }
  toltBe("Újraszámolás");
  let r;
  try { r = await postJson("/api/valaszok", { sid: A.sid, valaszok: A.valaszok }); await toltKi(); }
  catch (e) { await toltKi(false); if (e.mezok) valaszHibakMutat(e.mezok); else hiba(e); return; }  // a szerver is ellenőriz
  A.valaszHibak = {};
  A.eredmeny = r; frissit(); ugras(3);
}

// ---------------------------------------------------------------- 3. ellenőrzés
const ALL = { ok: ["p-zold", "Rendben"], figyelmeztetes: ["p-sarga", "Nézze meg"], kerdes: ["p-piros", "Hiányzik"], kezi: ["p-szurke", "Kézzel javítva"] };
function rajz3() {
  const e = A.eredmeny, mezok = e.mezok || [], pct = keszultseg(), an = e.anomaliak || [];
  const sz = e.ceg?.szamlak_szerint || {};
  $("#ceg-nev").textContent = [(e.ceg && e.ceg.cegnev) || "", sz.szamlak ? `${huSzam(sz.szamlak)} számla vevőjeként azonosítva${sz.cegnev && sz.cegnev !== e.ceg.cegnev ? ` (a számlákon: ${sz.cegnev})` : ""}` : ""].filter(Boolean).join(" · ");
  szamlal($("#keszultseg-szam"), pct);
  requestAnimationFrame(() => { $("#kesz-sav").style.width = `${pct}%`; });
  const h = mezoDb("kerdes");
  $("#hos-alcim").textContent = `${mezok.length} adatból ${mezok.length - h} megvan.` + (h ? ` ${h} hiányzik.` : " Semmi nem hiányzik.");

  const t = teendok();
  $("#teendok").innerHTML = t.length ? `<ul class="lista">${t.map((x, i) => `<li><button type="button" class="sor" data-t="${i}"><span class="pont-jel p-${x.szin}"></span><span class="sor-fo"><b>${esc(x.cim)}</b><span class="halk">${esc(x.al)}</span></span>${nyil}</button></li>`).join("")}</ul>` : "";
  $$("#teendok [data-t]").forEach((b) => b.addEventListener("click", () => t[Number(b.dataset.t)].akcio()));

  rajzReferencia(); rajzMitJelent(); benchmarkBetolt();
  const elt = elteresek();
  const figyDb = mezoDb("figyelmeztetes") + an.length;
  const SZ = [["mind", "Mind", mezok.length], ["kerdes", "Hiányzik", h], ["figy", "Nézze meg", figyDb], ["kezi", "Javított", mezoDb("kezi")], ["minta", "Eltér a mintától", elt.size]].filter(([k, , db]) => k === "mind" || db);
  if (!SZ.some(([k]) => k === A.szuro)) A.szuro = "mind";
  $("#szurok").innerHTML = SZ.map(([k, n, db]) => `<button type="button" data-szuro="${k}" aria-pressed="${A.szuro === k}">${n}<span class="db">${db}</span></button>`).join("");
  $$("#szurok [data-szuro]").forEach((b) => b.addEventListener("click", () => { A.szuro = b.dataset.szuro; rajz3(); }));

  let html = "";
  if ((A.szuro === "mind" || A.szuro === "figy") && an.length) {
    html += `<section class="tema"><div class="tema-fej"><h2>Nézze meg</h2>${atnezve() ? `<span>Átnézve</span>` : `<button type="button" class="szoveg-gomb" id="atneztem">Átnéztem</button>`}</div>
      <ul class="lista">${an.map((a, i) => {
        const dok = String(a.dokumentum || "").split("; ").filter(Boolean).map(emberiDok).join(" · ");
        const erintett = (a.mezok || []).map((id) => (mezok.find((m) => m.id === id) || {}).megnevezes).filter(Boolean).join(", ");
        const belso = `<span class="pont-jel p-sarga"></span><span class="sor-fo"><b>${esc(a.leiras)}</b>${dok ? `<span class="halk">${esc(dok)}</span>` : ""}${erintett ? `<span class="halk">Érintett: ${esc(erintett)}</span>` : ""}</span>`;
        return (a.mezok || []).length ? `<li><button type="button" class="sor" data-mutat="${esc(a.mezok[0])}" id="jelzes-${i}">${belso}${nyil}</button></li>` : `<li><div class="sor-statikus" id="jelzes-${i}">${belso}</div></li>`;
      }).join("")}</ul></section>`;
  }
  const lathato = (m) => A.szuro === "mind" || (A.szuro === "minta" ? elt.has(m.id) : A.szuro === "figy" ? (m.allapot === "figyelmeztetes" || an.some((a) => (a.mezok || []).includes(m.id))) : m.allapot === A.szuro);
  (A.meta?.temak || []).forEach((tm, ti) => {
    const sajat = mezok.filter((m) => m.id.startsWith(tm.elotag)), lat = sajat.filter(lathato);
    if (!lat.length) return;
    const kesz = sajat.filter((m) => m.ertek != null).length;
    html += `<section class="tema" style="animation-delay:${Math.min(ti, 6) * 40}ms" aria-labelledby="t-${tm.elotag}"><div class="tema-fej"><h2 id="t-${tm.elotag}">${esc(tm.nev)}</h2><span>${kesz}/${sajat.length}</span></div>
      <ul class="lista">${lat.map(sorHtml).join("")}</ul></section>`;
  });
  $("#temak").innerHTML = html || `<p class="ures">Itt nincs több tétel.</p>`;
  $$("#temak [data-mezo]").forEach((b) => b.addEventListener("click", () => reszlet(b.dataset.mezo)));
  $$("#temak [data-mutat]").forEach((b) => b.addEventListener("click", () => mutatMegnyit(b.dataset.mutat)));
  const ag = $("#atneztem"); if (ag) ag.addEventListener("click", () => { tarol(`esg_atnezve_${A.sid}`, "1"); rajz3(); lepesSav(); });

  rajzExtrak();
  const dok = e.dokumentumok || [];
  $("#dok-db").textContent = dok.length;
  const MOD = { json: "cégadatok", pdf_szoveg: "PDF", ocr: "szövegfelismerés", "ocr+ai": "szövegfelismerés + AI", llm: "AI", excel: "Excel", "kihagyva (másolat)": "azonos másolat, kihagyva" };
  $("#doklista").innerHTML = dok.map((d) => `<li><div class="sor-statikus"><span class="sor-fo">${esc(emberiDok(d.dokumentum))}</span><span class="halk">${esc(MOD[d.feldolgozas] || d.feldolgozas || "")}</span></div></li>`).join("");
}
// A fejlesztési referencia (mintaérték) csak összevetésre látszik, az adatokba nem kerül át.
function elteresek() { return new Map((A.eredmeny?.referencia?.elteresek || []).map((x) => [x.id, x])); }
function mintaSz(m, v) { const t = ertekSzoveg({ ...m, ertek: v }); return t === null ? "nincs" : m.tipus === "logikai" ? t : `${t} ${m.mertekegyseg || ""}`.trim(); }
const kerdesbolJon = (id) => (A.eredmeny.kerdesek || []).some((k) => (k.mezok || [k.id]).includes(id));
function rajzReferencia() {
  const ref = A.eredmeny.referencia, jel = A.eredmeny.referencia_hiba, hely = $("#referencia");
  if ((!ref && !jel) || A.szuro !== "mind") { hely.innerHTML = ""; return; }
  hely.innerHTML = `<section class="tema"><div class="tema-fej"><h2>Összevetés a mintával</h2>${ref ? `<span>${huSzam(ref.pont, 2)} / 30 pont</span>` : ""}</div><div class="kartya">
    ${ref ? `<h3>${ref.egyezik} / ${ref.osszes} mező egyezik${ref.elteresek.length ? `, ${ref.elteresek.length} eltér` : ""}</h3><p>Fejlesztési referencia: ${esc(ref.fajl)}. A mintaértéket csak összehasonlításra mutatjuk, az adatokba nem kerül át.</p>
      ${ref.elteresek.length ? `<div class="gombsor"><button type="button" class="gomb gomb-kicsi" id="csak-elteres">Az eltérők megmutatása</button></div>` : ""}`
      : `<h3>Az összevetés nem végezhető el</h3><p>${esc(jel.hiba)} Ellenőrizze a fejlesztesi_referencia mappában a(z) ${esc(jel.fajl)} fájlt.</p>`}</div></section>`;
  const g = $("#csak-elteres"); if (g) g.addEventListener("click", () => { A.szuro = "minta"; rajz3(); setTimeout(() => villantat($("#szurok")), 50); });
}
const MJ = { fo: "p-zold", figyel: "p-sarga", tipp: "p-szurke", jo: "p-zold", info: "p-szurke" };
function rajzMitJelent() {
  const o = A.eredmeny.osszefoglalo, hely = $("#mit-jelent");
  if (!o || !(o.pontok || []).length || A.szuro !== "mind") { hely.innerHTML = ""; return; }
  const nev = (id) => (A.eredmeny.mezok.find((m) => m.id === id) || {}).megnevezes || id;
  const alapja = (p) => (p.mezok || []).length ? `<span class="alapja">Alapja: ${esc(p.mezok.map(nev).join(", "))}</span>` : "";
  const fo = o.pontok.filter((p) => p.tipus === "fo"), tobbi = o.pontok.filter((p) => p.tipus !== "fo");
  hely.innerHTML = `<section class="tema"><div class="tema-fej"><h2>${esc(o.cim || "Mit jelent ez Önnek?")}</h2></div>
    ${fo.map((p) => `<div class="mit-fo"><b>${esc(p.cim)}</b><p>${esc(p.szoveg)}</p>${alapja(p)}</div>`).join("")}
    ${tobbi.length ? `<ul class="lista" style="margin-top:10px">${tobbi.map((p) => `<li><div class="sor-statikus"><span class="pont-jel ${MJ[p.tipus] || "p-szurke"}"></span><span class="sor-fo"><b>${esc(p.cim)}</b><span class="halk">${esc(p.szoveg)}</span>${alapja(p)}</span></div></li>`).join("")}</ul>` : ""}
    ${o.megjegyzes ? `<p class="halk" style="font-size:13px;margin:10px 4px 0">${esc(o.megjegyzes)}</p>` : ""}</section>`;
}
// Ágazati összevetés – élő Eurostat-adat (app/benchmark.py)
const LAMPA = { zold: ["l-zold", "Átlag alatt"], sarga: ["l-sarga", "Átlag körül"], piros: ["l-piros", "Átlag felett"] };
function benchHtml(b) {
  return `<section class="tema"><div class="tema-fej"><h2>Az ágazatához képest</h2><span>${esc(b.agazat?.kod || "")}</span></div>
    <p class="halk" style="font-size:14px;margin:-4px 4px 12px">${esc(b.agazat?.teaor || b.agazat?.nev || "")}</p>
    <div class="bench">${(b.mutatok || []).map((m) => { const [o, t] = LAMPA[m.lampa] || LAMPA.sarga; return `<div class="kartya"><h3>${esc(m.nev)}</h3>
      <p class="bench-allapot ${o}">${t}</p><p>${esc(m.szoveg)}</p>
      <div class="skala" role="img" aria-label="${esc(t)}"><i></i><b style="left:${Math.min((m.arany || 0) / 2, 1) * 100}%"></b></div>
      <div class="skala-cimke"><span>0</span><span>ágazati átlag</span><span>2×</span></div>
      <span class="alapja">Forrás: ${esc(m.forras)}</span></div>`; }).join("")}</div>
    ${b.megjegyzes ? `<p class="halk" style="font-size:13px;margin:10px 4px 0">${esc(b.megjegyzes)}</p>` : ""}</section>`;
}
async function benchmarkBetolt() {
  const hely = $("#benchmark");
  if (!A.sid || A.szuro !== "mind") { hely.innerHTML = ""; return; }
  const kulcs = A.sid + "|" + (A.eredmeny.mezok || []).filter((m) => m.id === "G01" || m.id === "M01").map((m) => m.ertek).join("|");
  if (A.bench && A.bench.kulcs === kulcs) { hely.innerHTML = A.bench.html; return; }
  hely.innerHTML = `<section class="tema"><div class="tema-fej"><h2>Az ágazatához képest</h2></div><div class="kartya betolt">Ágazati adatok lekérése az Eurostattól…</div></section>`;
  const sid = A.sid; let html;
  try { html = benchHtml(await api(`/api/benchmark?sid=${encodeURIComponent(sid)}`)); }
  catch (e) { html = `<section class="tema"><div class="tema-fej"><h2>Az ágazatához képest</h2></div><div class="kartya"><p style="margin:0">Most nem érhető el: ${esc(e.message)}</p></div></section>`; }
  if (A.sid !== sid) return;
  A.bench = { kulcs, html };
  if (A.lepes === 3 && A.szuro === "mind") hely.innerHTML = html;
}
// Jelzés → mutató: a sor megkeresése (a szűrő visszaállításával), kiemelés, a „Honnan jön?” lap megnyitása
function mutatMegnyit(id) {
  if (A.szuro !== "mind") { A.szuro = "mind"; rajz3(); }
  const sor = $(`#sor-${CSS.escape(id)}`);
  if (sor) villantat(sor);
  setTimeout(() => reszlet(id), sor ? 450 : 0);
}

function sorHtml(m) {
  const sz = ertekSzoveg(m), [p] = ALL[m.allapot] || ALL.ok;
  const e = elteresek().get(m.id);
  const jelzes = (A.eredmeny.anomaliak || []).some((a) => (a.mezok || []).includes(m.id));
  const minta = !e ? "" : e.osszevetheto ? `<span class="minta">Minta: ${esc(mintaSz(m, e.minta))}</span>` : `<span class="minta">A mintával nem vethető össze</span>`;
  const egys = m.tipus === "logikai" ? "" : m.mertekegyseg;
  const ert = sz === null ? `<span class="sor-ertek piros">Hiányzik</span>` : `<span class="sor-ertek">${esc(sz)}${egys ? `<small>${esc(egys)}</small>` : ""}</span>`;
  const pont = m.allapot !== "ok" ? `<span class="pont-jel ${p}" aria-label="${ALL[m.allapot]?.[1] || ""}"></span>` : jelzes || e ? `<span class="pont-jel p-sarga" aria-label="Nézze meg"></span>` : "";
  return `<li><button type="button" class="sor" id="sor-${esc(m.id)}" data-mezo="${esc(m.id)}" aria-haspopup="dialog">${pont}
    <span class="sor-fo"><b>${esc(m.megnevezes)}</b>${m.megjegyzes ? `<span class="halk">${esc(m.megjegyzes)}</span>` : ""}${minta}</span>${ert}${nyil}</button></li>`;
}

// „Honnan jön?” lap: érték, pótlás, számítás, források, javítás
function reszlet(id) {
  const m = (A.eredmeny.mezok || []).find((x) => x.id === id); if (!m) return;
  const d = $("#reszlet"), sz = ertekSzoveg(m), forr = m.forrasok || [];
  const k = (A.eredmeny.kerdesek || []).find((q) => (q.mezok || []).includes(m.id));
  const pontos = m.ertek == null ? "" : String(m.ertek).replace(".", ",");
  $("#reszlet-felcim").textContent = `${m.id} · ${m.hivatkozas || ""}`;
  $("#reszlet-cim").innerHTML = `${esc(m.megnevezes)}${fogalomJelek(m.megnevezes)}`;
  const potlas = k && m.allapot === "kerdes" ? `<div class="blokk"><h3>Ezt Öntől kérdezzük</h3><p style="font-size:19px;font-weight:600;letter-spacing:-.02em">${esc(k.kerdes)}</p>
      ${k.tipus === "igen_nem" ? `<div class="valaszok" style="margin-top:16px"><button type="button" class="valasz" data-rv="igen">Igen</button><button type="button" class="valasz" data-rv="nem">Nem</button></div>`
        : `<div class="szam-sor" style="margin-top:16px"><label class="sr-only" for="rv-szam">${esc(k.kerdes)}</label><div class="mezo-egys"><input id="rv-szam" class="mezo" data-szam="${esc(k.id)}" data-tipus="${esc(k.tipus)}" inputmode="decimal" autocomplete="off" placeholder="0"><span>${esc(k.mertekegyseg || "")}</span></div><button type="button" class="gomb gomb-fo" id="rv-ok">Mentés</button></div>`}</div>` : "";
  $("#reszlet-tartalom").innerHTML = `
    <div class="blokk"><p class="ertek-nagy ${sz === null ? "piros" : ""}">${sz === null ? "Hiányzik" : esc(sz)}${sz !== null && m.tipus !== "logikai" ? `<small>${esc(m.mertekegyseg)}</small>` : ""}</p>
      ${sz === null ? "" : `<p class="allapot"><span class="pont-jel ${(ALL[m.allapot] || ALL.ok)[0]}"></span>${(ALL[m.allapot] || ALL.ok)[1]}</p>`}
      ${m.megjegyzes ? `<div class="figy"><span class="pont-jel"></span><span>${esc(m.megjegyzes)}</span></div>` : ""}
      ${(A.eredmeny.anomaliak || []).filter((a) => (a.mezok || []).includes(m.id)).map((a) => `<div class="figy"><span class="pont-jel"></span><span>${esc(a.leiras)}${a.dokumentum ? ` (${esc(String(a.dokumentum).split("; ").map(emberiDok).join(", "))})` : ""}</span></div>`).join("")}</div>
    ${(() => { const e = elteresek().get(m.id); if (!e || !e.osszevetheto) return "";
      return `<div class="blokk"><h3>Eltér a mintától</h3><div class="kartya"><h3>Számolt: ${esc(mintaSz(m, m.ertek))} · Minta: ${esc(mintaSz(m, e.minta))}</h3>
        <p>${kerdesbolJon(m.id) ? "Ez az érték az Ön válaszából jön. Ha a válasz hibás, módosítsa a Kérdések lépésben." : "Nézze át lent a forrásokat és a számítást. Ha a dokumentum alapján hibás, javítsa kézzel, indoklással."} Az eltérés önmagában nem bizonyít hibát, a mintaértéket ne vegye át ellenőrzés nélkül.</p>
        ${kerdesbolJon(m.id) ? `<div class="gombsor"><button type="button" class="gomb gomb-kicsi" id="vissza-kerdes">Vissza a kérdésekhez</button></div>` : ""}</div></div>`; })()}
    ${potlas}
    <div class="blokk"><h3>Hogyan számoltuk</h3><p class="keplet">${esc(m.keplet || "–")}</p></div>
    <div class="blokk"><h3>Forrás · ${forr.length} dokumentum</h3>${forr.length ? `<ul class="lista lista-kicsi">${forr.map((f) => `<li><div class="sor-statikus"><span class="sor-fo">${esc(emberiDok(f.dokumentum))}${f.reszlet ? `<span class="forras-reszlet">${esc(f.reszlet)}</span>` : ""}</span>${f.ertek != null && f.ertek !== "" ? `<span class="halk">${esc(typeof f.ertek === "number" ? huSzam(f.ertek, 3).replace(/,?0+$/, "") : f.ertek)} ${esc(f.egyseg || "")}</span>` : ""}</div></li>`).join("")}</ul>` : `<p class="halk">Nincs dokumentum – ezt Öntől kérjük.</p>`}</div>
    <details class="lenyilo"><summary>Javítás kézzel</summary>
      <form id="javito" class="urlap" style="margin-top:8px">
        <label for="j-ertek">Helyes érték</label>
        ${m.tipus === "logikai" ? `<select id="j-ertek" name="ertek" class="mezo"><option value="igen" ${m.ertek === true ? "selected" : ""}>Igen</option><option value="nem" ${m.ertek === false ? "selected" : ""}>Nem</option></select>`
          : `<div class="mezo-egys"><input id="j-ertek" name="ertek" class="mezo" inputmode="decimal" autocomplete="off" value="${esc(pontos)}"><span>${esc(m.mertekegyseg)}</span></div>`}
        <label for="j-megj">Miért módosítja?</label>
        <input id="j-megj" name="megjegyzes" class="mezo" required autocomplete="off" placeholder="pl. hibás volt a márciusi számla">
        <p class="halk" style="font-size:14px">Az összesítők újraszámolódnak, a jelentésben „kézzel javítva” jelölés lesz.</p>
        <button class="gomb gomb-fo" type="submit">Mentés</button>
        ${m.kezi ? `<button type="button" id="j-vissza" class="gomb">Eredeti visszaállítása</button>` : ""}
      </form></details>`;
  const vk = $("#vissza-kerdes", d); if (vk) vk.addEventListener("click", () => { lapZar(d); const k2 = (A.eredmeny.kerdesek || []).find((q) => (q.mezok || [q.id]).includes(m.id)); ugras(2); if (k2) setTimeout(() => kerdesUgras(k2.id), 250); });
  $$("[data-rv]", d).forEach((b) => b.addEventListener("click", () => { A.valaszok[k.id] = b.dataset.rv === "igen"; potolMent(m.id); }));
  const ok = $("#rv-ok", d);
  if (ok) {
    const ment = () => { const ok2 = szamValasz($("#rv-szam", d)); if (ok2 && k.id in A.valaszok) potolMent(m.id); else { toast(A.valaszHibak[k.id] || "Írjon be egy számot.", true); $("#rv-szam", d).focus(); } };
    ok.addEventListener("click", ment);
    $("#rv-szam", d).addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); ment(); } });
  }
  $("#javito", d).addEventListener("submit", async (ev) => {
    ev.preventDefault(); const f = ev.target;
    if (!f.megjegyzes.value.trim()) { f.megjegyzes.focus(); return; }
    const r = await futtat("Mentés", () => postJson("/api/felulbiralas", { sid: A.sid, mezo: m.id, ertek: f.ertek.value, megjegyzes: f.megjegyzes.value }));
    if (r) { A.eredmeny = r; frissit(); rajz3(); toast("Javítva."); reszlet(m.id); }
  });
  const vg = $("#j-vissza", d);
  if (vg) vg.addEventListener("click", async () => { const r = await futtat("Visszaállítás", () => postJson("/api/felulbiralas", { sid: A.sid, mezo: m.id, torles: true })); if (r) { A.eredmeny = r; frissit(); rajz3(); toast("Visszaállítva."); reszlet(m.id); } });
  lapNyit(d);
}
async function potolMent(id) {
  const r = await futtat("Mentés", () => postJson("/api/valaszok", { sid: A.sid, valaszok: A.valaszok }));
  if (!r) return;
  A.eredmeny = r; frissit(); rajz3(); lapZar($("#reszlet")); toast("Pótolva.");
  setTimeout(() => villantat($(`#sor-${id}`)), 320);
}

// extrák: javaslatok, előző év + célok, NAV
const CEL = [["G03", "Összes kibocsátás"], ["G01", "Közvetlen kibocsátás (Scope 1)"], ["G02", "Vásárolt energia kibocsátása (Scope 2)"], ["E08", "Teljes energia"], ["E01", "Villamos energia"], ["V01", "Víz"], ["H01", "Hulladék"]];
const fajlGomb = (f, acc, id) => `<label class="gomb gomb-kicsi">${esc(f)}<input id="${id}" class="rejtett" type="file" accept="${acc}"></label>`;
async function extraForm(url, mezok, cim, ok) { const r = await futtat(cim, () => postForm(url, mezok)); if (r) { A.eredmeny = r; frissit(); if (A.lepes === 3) rajz3(); if (A.lepes === 4) rajz4(); toast(ok); } }
async function extraJson(url, body, cim, ok) { const r = await futtat(cim, () => postJson(url, { sid: A.sid, ...body })); if (r) { A.eredmeny = r; frissit(); if (A.lepes === 3) rajz3(); if (A.lepes === 4) rajz4(); if (ok) toast(ok); } return r; }
function rajzExtrak() {
  const e = A.eredmeny, js = e.javaslatok || [], ev = e.elozo_ev, celok = e.celok || [];
  if (A.szuro !== "mind") { $("#extrak").innerHTML = ""; return; }
  $("#extrak").innerHTML = `
    ${js.length ? `<section class="tema"><div class="tema-fej"><h2>Így csökkenthetnek</h2><span>becslés</span></div>
      <ul class="lista">${js.map((j, i) => `<li><button type="button" class="sor" data-jav="${i}"><span class="sor-fo"><b>${esc(j.cim)}</b><span class="halk">${esc(j.tamogatas ? "Támogatás: " + j.tamogatas : j.magyarazat)}</span></span><span class="sor-ertek" style="color:var(--zold)">${esc(j.becsult_megtakaritas_szoveg)}</span>${nyil}</button></li>`).join("")}</ul></section>` : ""}
    <section class="tema"><div class="tema-fej"><h2>Évről évre</h2></div>
      <div class="kartya">${ev ? `<div class="tabla-hely"><table class="tabla"><thead><tr><th>Mutató</th><th>${esc(ev.ev || "Előző")}</th><th>2025</th><th>Változás</th></tr></thead><tbody>
        ${(ev.sorok || []).map((s) => `<tr><td>${esc(s.megnevezes)}</td><td>${s.elozo == null ? "–" : huSzam(s.elozo, 1)}</td><td>${s.ertek == null ? "–" : huSzam(s.ertek, 1)}</td><td style="color:${s.jo_irany === true ? "var(--zold)" : s.jo_irany === false ? "var(--piros)" : "inherit"}">${s.valtozas_szazalek == null ? "–" : (s.valtozas_szazalek > 0 ? "+" : "") + huSzam(s.valtozas_szazalek, 1) + " %"}</td></tr>`).join("")}</tbody></table></div>
        ${ev.megjegyzes ? `<p>${esc(ev.megjegyzes)}</p>` : ""}` : `<h3>Hasonlítsa össze a tavalyi évvel</h3><p>Töltse fel a tavalyi MKIK-ESG-2026 JSON-t.</p>`}
        <div class="gombsor">${fajlGomb("Tavalyi JSON", ".json", "x-elozo")}<button type="button" class="gomb gomb-kicsi" id="x-demo">Kitalált tavalyi év</button></div></div>
      <div class="kartya"><h3>Célok</h3>${celok.length ? celok.map((c) => `<p>${esc(c.szoveg)}</p>`).join("") : `<p>Még nincs cél. A célok bekerülnek a PDF-be.</p>`}
        <div class="cel-urlap"><label class="sr-only" for="x-cel-mezo">Mutató</label><select id="x-cel-mezo" class="mezo">${CEL.map(([k, n]) => `<option value="${k}">${esc(n)}</option>`).join("")}</select>
          <label class="sr-only" for="x-cel-pct">Változás %</label><input id="x-cel-pct" class="mezo" value="-10" inputmode="decimal" aria-describedby="x-cel-sugo">
          <label class="sr-only" for="x-cel-ev">Év</label><input id="x-cel-ev" class="mezo" value="2027" inputmode="numeric"></div>
        <p id="x-cel-sugo" style="font-size:13px">Változás százalékban, és melyik évig.</p>
        <div class="gombsor"><button type="button" class="gomb gomb-kicsi" id="x-cel">Cél hozzáadása</button>${celok.length ? `<button type="button" class="szoveg-gomb" id="x-cel-torol">Célok törlése</button>` : ""}</div></div>
    </section>
    <section class="tema"><div class="tema-fej"><h2>NAV Online Számla</h2></div>
      <div class="kartya"><p style="margin-top:0">Ha letölti a NAV-ból a számlák XML-exportját, az energiaszámlákat hozzáadjuk. Amit PDF-ben is feltöltött, azt nem számoljuk kétszer.</p>
        <div class="gombsor">${fajlGomb("NAV XML feltöltése", ".xml", "x-nav")}${e.nav_import ? `<span class="halk" style="align-self:center">${e.nav_import.elo ? esc(e.nav_import.szamlak) + " számla, " : ""}${esc(e.nav_import.energia_tetelek)} energiatétel beolvasva</span>` : ""}</div>
        <h3 style="margin-top:18px">Élő lekérdezés a NAV-ból</h3>
        <p style="font-size:14px">A cég NAV technikai felhasználójával közvetlenül lekérjük a számlákat (csak olvasás, a belépési adatokat nem mentjük).</p>
        <div class="cel-urlap nav-urlap"><label class="sr-only" for="x-nav-irany">Irány</label><select id="x-nav-irany" class="mezo"><option value="INBOUND">Bejövő számlák</option><option value="INBOUND,OUTBOUND">Bejövő és kimenő</option><option value="OUTBOUND">Kimenő számlák</option></select>
          <label class="sr-only" for="x-nav-tol">Ettől</label><input id="x-nav-tol" class="mezo" type="date" value="2025-01-01">
          <label class="sr-only" for="x-nav-ig">Eddig</label><input id="x-nav-ig" class="mezo" type="date" value="2025-12-31"></div>
        <details id="x-nav-belepes" style="margin-top:10px"${A.navSzerver ? "" : " open"}><summary>Technikai felhasználó${A.navSzerver ? " (a szerveren beállítva)" : ""}</summary>
          <div class="cel-urlap nav-belepes"><input id="x-nav-login" class="mezo" aria-label="NAV technikai felhasználó" placeholder="Login" autocomplete="off"><input id="x-nav-jelszo" class="mezo" aria-label="NAV jelszó" type="password" placeholder="Jelszó" autocomplete="new-password"><input id="x-nav-kulcs" class="mezo" aria-label="XML aláírókulcs" type="password" placeholder="XML aláírókulcs" autocomplete="off"><input id="x-nav-adoszam" class="mezo" aria-label="Adószám (8 jegy)" placeholder="Adószám (8 jegy)" inputmode="numeric"><select id="x-nav-env" class="mezo" aria-label="NAV környezet"><option value="prod">Éles NAV</option><option value="test">NAV teszt</option><option value="mock">Demó NAV (fiktív számlák)</option></select></div></details>
        <div class="gombsor"><button type="button" class="gomb gomb-kicsi" id="x-nav-lekeres">Lekérés a NAV-ból</button><button type="button" class="szoveg-gomb" id="x-nav-demo">Kipróbálás demó NAV-fiókkal</button></div></div></section>`;
  $$("[data-jav]").forEach((b) => b.addEventListener("click", () => javaslatLap(js[Number(b.dataset.jav)])));
  const f1 = $("#x-elozo"); f1.addEventListener("change", () => f1.files[0] && extraForm("/api/elozo_ev", { file: f1.files[0] }, "Beolvasás", "Betöltve."));
  $("#x-demo").addEventListener("click", () => extraForm("/api/elozo_ev", { demo: "1" }, "Betöltés", "Betöltve a kitalált tavalyi év."));
  $("#x-cel").addEventListener("click", () => {
    const uj = { mezo: $("#x-cel-mezo").value, valtozas_szazalek: $("#x-cel-pct").value, bazis_ev: 2025, cel_ev: $("#x-cel-ev").value };
    extraJson("/api/celok", { celok: [...celok.map((c) => ({ mezo: c.mezo, valtozas_szazalek: c.valtozas_szazalek, bazis_ev: c.bazis_ev, cel_ev: c.cel_ev })), uj] }, "Mentés", "Cél hozzáadva.");
  });
  const ct = $("#x-cel-torol"); if (ct) ct.addEventListener("click", () => extraJson("/api/celok", { celok: [] }, "Törlés", "Célok törölve."));
  const nf = $("#x-nav"); nf.addEventListener("change", () => nf.files[0] && extraForm("/api/nav", { file: nf.files[0] }, "NAV-számlák beolvasása", "Beolvasva."));
  if (A.navSzerver === undefined) api("/api/nav/beallitas").then((r) => { A.navSzerver = !!(r && r.beallitva); const d = $("#x-nav-belepes"); if (d && A.navSzerver) d.open = false; }).catch(() => { A.navSzerver = false; });
  $("#x-nav-lekeres").addEventListener("click", () => {
    const m = { tol: $("#x-nav-tol").value, ig: $("#x-nav-ig").value, irany: $("#x-nav-irany").value };
    const login = $("#x-nav-login").value.trim();
    if (login) Object.assign(m, { login, password: $("#x-nav-jelszo").value, sign_key: $("#x-nav-kulcs").value, tax_number: $("#x-nav-adoszam").value, env: $("#x-nav-env").value });
    extraForm("/api/nav/lekeres", m, "Számlák lekérése a NAV-ból", "NAV-számlák beolvasva.");
  });
  $("#x-nav-demo").addEventListener("click", () => extraForm("/api/nav/lekeres", { tol: $("#x-nav-tol").value, ig: $("#x-nav-ig").value, irany: "INBOUND,OUTBOUND", env: "mock" }, "Számlák lekérése a demó NAV-ból", "Demó NAV-számlák beolvasva."));
}
function javaslatLap(j) {
  $("#reszlet-felcim").textContent = "Javaslat";
  $("#reszlet-cim").textContent = j.cim;
  $("#reszlet-tartalom").innerHTML = `<div class="blokk"><p class="ertek-nagy" style="color:var(--zold)">${esc(j.becsult_megtakaritas_szoveg)}</p><p class="halk" style="margin-top:14px">${esc(j.magyarazat)}</p></div>
    ${j.tamogatas ? `<div class="blokk"><h3>Kapcsolódó támogatás</h3><p>${esc(j.tamogatas)}</p><p class="halk" style="font-size:14px;margin-top:6px">${esc(A.eredmeny.tamogatas_figyelmeztetes || "")}</p></div>` : ""}
    <div class="blokk"><h3>Hogyan becsültük</h3><p class="keplet">${esc(j.keplet)}</p></div>
    ${(j.feltetelezesek || []).length ? `<div class="blokk"><h3>Feltételezések</h3><ul class="lista lista-kicsi">${j.feltetelezesek.map((f) => `<li><div class="sor-statikus"><span class="sor-fo">${esc(f)}</span></div></li>`).join("")}</ul></div>` : ""}`;
  lapNyit($("#reszlet"));
}

// ---------------------------------------------------------------- 4. jóváhagyás, letöltés
// Letöltés előtt: ha a számolt értékek eltérnek a fejlesztési referenciától, látszódjon a darabszám és az
// ellenőrzés útja. A letöltést nem tiltjuk (az eltérés nem bizonyít hibát), de átnézés nélkül nem marad csendben.
function rajzElteresFigyelmeztetes() {
  const hely = $("#elteres-figyelmeztetes"), ref = A.eredmeny.referencia, db = elteresDb();
  if (!ref || !db) { hely.innerHTML = ""; return; }
  const mezok = A.eredmeny.mezok || [];
  const sorok = ref.elteresek.slice(0, 4).map((x) => {
    const m = mezok.find((f) => f.id === x.id) || { id: x.id, megnevezes: x.id };
    // hiányzó mezőnél a beadandóba az alapérték kerül (igen/nem kérdésnél „nem”) – ezt kimondjuk
    const sajat = m.ertek == null ? `hiányzik, a beadandóban: ${mintaSz(m, x.ertek)}` : mintaSz(m, x.ertek);
    return `<li>${esc(m.megnevezes)}: ${x.osszevetheto ? `${esc(sajat)} <span class="halk">(minta: ${esc(mintaSz(m, x.minta))})</span>` : `<span class="halk">a mintában nincs érvényes érték</span>`}</li>`;
  }).join("") + (db > 4 ? `<li class="halk">és további ${db - 4} mező</li>` : "");
  if (elteresAtnezve()) {
    hely.innerHTML = `<div class="kartya elteres-kartya kesz"><p style="margin:0"><b style="color:var(--tinta)">${db} mintától eltérő mező átnézve.</b> A számolt értékek kerülnek a letöltésekbe.
      <button type="button" class="szoveg-gomb" id="elt-ujra">Újra megnézem</button></p></div>`;
    $("#elt-ujra").addEventListener("click", elteresekEllenorzese);
    return;
  }
  hely.innerHTML = `<div class="kartya elteres-kartya" role="status"><h3><span class="pont-jel p-sarga"></span>${db} mező eltér a mintától</h3>
    <p>Összevetés a fejlesztési referenciával (${ref.egyezik} / ${ref.osszes} mező egyezik, ${huSzam(ref.pont, 2)} / 30 pont). A letöltésekbe a számolt érték kerül – nézze meg, mielőtt beadja.</p>
    <ul class="elteres-lista">${sorok}</ul>
    <div class="gombsor"><button type="button" class="gomb gomb-fo gomb-kicsi" id="elt-ellenoriz">Eltérők ellenőrzése</button>
      <button type="button" class="gomb gomb-kicsi" id="elt-atnezve">Átnéztem, így töltöm le</button></div></div>`;
  $("#elt-ellenoriz").addEventListener("click", elteresekEllenorzese);
  $("#elt-atnezve").addEventListener("click", () => { tarol(`esg_elteres_atnezve_${A.sid}`, String(db)); rajz4(); lepesSav(); toast("Rendben, az eltéréseket átnézte."); });
}
const LET_FO = [["pdf", "/api/export/pdf", "Fenntarthatósági jelentés", "PDF · VSME", true], ["kerdoiv", "/api/export/kerdoiv?formatum=pdf", "Kitöltött beszállítói kérdőív", "PDF", true], ["kerdoiv-xlsx", "/api/export/kerdoiv?formatum=xlsx", "Kérdőív táblázatban", "Excel"]];
const LET_GEP = [
  ["json", "/api/export/json", "MKIK-ESG-2026", "JSON · a beadandó formátum"],
  ["csv", "/api/export/csv", "MKIK-ESG-2026", "CSV"],
  ["vsme-efrag", "/api/export/vsme_efrag", "EFRAG VS Excel 2.0.1", "Előkitöltött hivatalos sablon"],
  ["vsme", "/api/export/vsme_xlsx", "EFRAG VSME-sablon", "Excel · egyszerűsített"],
  ["xbrl", "/api/export/xbrl", "xBRL", "JSON · egyszerűsített"],
];
function rajz4() {
  const e = A.eredmeny, j = e.jovahagyas, h = mezoDb("kerdes");
  $("#jovahagyas").innerHTML = j
    ? `<div class="jovahagy kesz"><span class="pipa-kor">${ikon("check")}</span><span class="sor-fo"><b>Jóváhagyva</b><span class="halk">${esc(j.nev)} · <span style="white-space:nowrap">${esc(String(j.ido).replace("T", " "))}</span></span></span><button type="button" class="szoveg-gomb" id="j-vissza">Visszavonás</button></div>`
    : `<form class="jovahagy" id="j-urlap"><b style="font-size:17px">Átnézte a számokat?</b><p class="halk" style="font-size:15px;margin-top:4px">${h ? `${h} adat még hiányzik, ezek üresen maradnak.` : "Minden adat megvan."}</p>
        <div class="jovahagy-sor"><label class="sr-only" for="j-nev">A jóváhagyó neve</label><input id="j-nev" class="mezo" required autocomplete="name" placeholder="Az Ön neve" value="${esc(olvas("esg_jovahagyo") || "")}"><button class="gomb gomb-fo" type="submit">Jóváhagyom</button></div></form>`;
  const ju = $("#j-urlap");
  if (ju) ju.addEventListener("submit", async (ev) => {
    ev.preventDefault(); const nev = $("#j-nev").value.trim(); if (!nev) { $("#j-nev").focus(); return; }
    tarol("esg_jovahagyo", nev);
    if (await extraJson("/api/jovahagyas", { nev }, "Jóváhagyás")) { toast("Jóváhagyva."); hirdet("Jóváhagyva."); }
  });
  const jv = $("#j-vissza"); if (jv) jv.addEventListener("click", () => extraJson("/api/jovahagyas", { visszavon: true }, "Visszavonás", "Visszavonva."));
  rajzElteresFigyelmeztetes();
  const s = encodeURIComponent(A.sid);
  const eltCimke = (k) => (k === "json" || k === "csv") && elteresDb() ? `<span class="cimke">${elteresDb()} eltér a mintától</span>` : "";
  const sor = ([k, u, cim, al, terv]) => `<li><a class="sor" data-export="${k}" href="${u}${u.includes("?") ? "&" : "?"}sid=${s}" download><span class="sor-fo"><b>${esc(cim)}${terv && !j ? `<span class="cimke">tervezet</span>` : ""}${eltCimke(k)}</b><span class="halk">${esc(al)}</span></span>${ikon("down")}</a></li>`;
  $("#letoltes-fo").innerHTML = LET_FO.map(sor).join("");
  $("#letoltes-gep").innerHTML = LET_GEP.map(sor).join("");
  $$("[data-export]").forEach((a) => a.addEventListener("click", () => { tarol(`esg_letoltve_${A.sid}`, "1"); toast("Letöltés indul."); setTimeout(lepesSav, 50); }));
  $("#kerdoiv-elonezet").innerHTML = (e.kerdoiv || []).map((q) => `<li><div class="sor-statikus"><span class="sor-fo">${esc(q.kerdes)}</span><span class="sor-ertek ${q.valasz === "nincs adat" ? "piros" : ""}">${esc(q.valasz === "nincs adat" ? "Hiányzik" : q.valasz)}${q.valasz !== "nincs adat" && !["igen", "nem"].includes(q.valasz) && q.mertekegyseg ? `<small>${esc(q.mertekegyseg)}</small>` : ""}</span></div></li>`).join("");
  $("#sablon").innerHTML = `<div class="kartya"><p style="margin-top:0">Töltse fel a partner kérdőívét JSON-ban, és azzal töltjük ki. Most: <b style="color:var(--tinta)">${esc(e.kerdoiv_sablon_nev || A.meta?.kerdoiv_sablon || "alap")}</b></p>
    <div class="gombsor">${fajlGomb("Kérdőív feltöltése", ".json", "x-sablon")}${e.kerdoiv_sablon_nev ? `<button type="button" class="szoveg-gomb" id="x-sablon-torol">Vissza az alapra</button>` : ""}</div></div>`;
  const sf = $("#x-sablon"); sf.addEventListener("change", () => sf.files[0] && extraForm("/api/kerdoiv_sablon", { file: sf.files[0] }, "Sablon betöltése", "Kitöltve az új sablonnal."));
  const st = $("#x-sablon-torol"); if (st) st.addEventListener("click", () => extraForm("/api/kerdoiv_sablon", { torles: "1" }, "Alap sablon", "Visszaállítva."));
}

// ---------------------------------------------------------------- adatvédelem
function adatChip() {
  const ai = A.meta?.ai || { szolgaltato: "nincs" }, hj = A.hozzajarulas || A.eredmeny?.ai_hozzajarulas;
  const kulso = !!hj && ai.szolgaltato === "kulso";
  $("#adat-chip").classList.toggle("kulso", kulso);
  $("#adat-chip-szoveg").textContent = kulso ? "AI be" : "Helyben";
  $("#adat-chip").setAttribute("aria-label", kulso ? "Külső AI engedélyezve. Adatvédelem." : "AI kikapcsolva – minden a gépen marad. Adatvédelem.");
}
async function naploBetolt() { if (!A.sid) return; try { const r = await api(`/api/naplo?sid=${encodeURIComponent(A.sid)}`); A.naplo = r.adatkezelesi_naplo || []; A.hozzajarulas = r.ai_hozzajarulas; } catch { /* */ } }
async function adatLap() {
  await naploBetolt();
  const ai = A.meta?.ai || { szolgaltato: "nincs" }, hj = A.hozzajarulas, ora = A.meta?.megorzes_ora || 24;
  const naplo = (A.naplo || []).filter((x) => x.kuldve || x.mi);
  const tilt = ai.szolgaltato === "nincs" || !A.sid;
  $("#adat-tartalom").innerHTML = `
    <ul class="lista">
      <li><div class="sor-statikus"><span class="pont-jel p-zold"></span><span class="sor-fo"><b>Minden a gépén marad</b><span class="halk">Fájlok, táblák, béradatok, válaszok – titkosítva.</span></span></div></li>
      <li><div class="sor-statikus"><span class="pont-jel p-zold"></span><span class="sor-fo"><b>Szkennelt számlák helyben</b><span class="halk">A gépen futó szövegfelismerés olvassa ki őket.</span></span></div></li>
      <li><div class="sor-statikus"><span class="pont-jel p-zold"></span><span class="sor-fo"><b>${esc(huSzam(ora))} óra után törlődik</b><span class="halk">Magától, vagy most, lent.</span></span></div></li>
    </ul>
    <div class="blokk"><h3>AI a nehezen olvasható szkennekhez</h3><div class="kartya"><div class="kapcsolo-sor"><b id="ai-k-cim">${hj ? "Bekapcsolva" : "Kikapcsolva"}</b>
      <button type="button" class="kapcsolo" role="switch" id="ai-kapcsolo" aria-checked="${!!hj}" aria-labelledby="ai-k-cim" aria-describedby="ai-k-le" ${tilt ? "disabled" : ""}></button></div>
      <p id="ai-k-le">${ai.szolgaltato === "nincs" ? "Nincs beállított AI-szolgáltató." : !A.sid ? "Előbb töltse fel a dokumentumokat." : `Csak a helyben ki nem olvasható oldalak képe megy át, a nevek, címek, adó- és számlaszámok kitakarásával. Ide: ${esc(ai.host || "")}.`}</p>
      ${hj && A.eredmeny ? `<div class="gombsor"><button type="button" class="gomb gomb-kicsi" id="ujra">Újrafeldolgozás AI-jal</button></div>` : ""}</div></div>
    <div class="blokk"><h3>Napló</h3>${naplo.length ? `<ul class="lista lista-kicsi">${naplo.map((x) => `<li><div class="sor-statikus"><span class="sor-fo">${esc(x.mi)}<span class="forras-reszlet">${esc(String(x.ido).replace("T", " "))} · ${esc(x.host || "–")}${x.bajt ? " · " + esc(huSzam(x.bajt)) + " B" : ""}</span></span></div></li>`).join("")}</ul>` : `<p class="halk">Semmi nem került harmadik félhez.</p>`}</div>
    <div class="blokk"><button type="button" class="gomb gomb-veszely" style="width:100%" id="torles" ${A.sid ? "" : "disabled"}>Adataim végleges törlése</button></div>`;
  $("#ai-kapcsolo").addEventListener("click", async () => {
    const be = $("#ai-kapcsolo").getAttribute("aria-checked") !== "true";
    if (be && !(await megerosit({ cim: "Bekapcsolja az AI-t?", szoveg: `A helyben ki nem olvasható oldalak kitakart képe ide kerülhet: ${ai.host || "AI"}.`, igen: "Bekapcsolom" }))) return;
    try { const r = await postJson("/api/ai-hozzajarulas", { sid: A.sid, engedely: be }); A.hozzajarulas = r.ai_hozzajarulas; A.naplo = r.adatkezelesi_naplo; if (A.eredmeny) A.eredmeny.ai_hozzajarulas = r.ai_hozzajarulas; adatChip(); adatLap(); }
    catch (e) { hiba(e); }
  });
  const u = $("#ujra");
  if (u) u.addEventListener("click", async () => {
    lapZar($("#adat-panel")); toltBe("Újrafeldolgozás", FELD.slice(1)); toltAuto(0, 2, 1500);
    try { A.eredmeny = await postJson("/api/feldolgozas", { sid: A.sid, valaszok: A.valaszok }); await toltKi(); frissit(); ugras(A.lepes === 1 ? 3 : A.lepes); } catch (e) { await toltKi(false); hiba(e); }
  });
  $("#torles").addEventListener("click", async () => {
    if (!(await megerosit({ cim: "Végleg törli?", szoveg: "Minden feltöltött fájl, eredmény és napló azonnal törlődik. Nem vonható vissza.", igen: "Törlés", veszely: true }))) return;
    try { await postJson("/api/torles", { sid: A.sid }); } catch { /* már törölve */ }
    ujra("Törölve.");
  });
  lapNyit($("#adat-panel"));
}
function ujra(uz) {
  tarol("esg_sid", null); A.sid = null; A.eredmeny = null; A.valaszok = {}; A.hozzajarulas = null;
  $$("dialog[open]").forEach((d) => d.close()); frissit(); ugras(1); if (uz) toast(uz);
}

// ---------------------------------------------------------------- tanácsadói nézet
async function ugyfelLap() {
  let l; try { l = await api("/api/ugyfelek"); } catch (e) { hiba(e); return; }
  $("#ugyfel-tartalom").innerHTML = `<p class="halk" style="margin:-10px 0 20px">Könyvelőknek, tanácsadóknak: minden cég, amit ezen a gépen elkezdett.</p>
    ${l.length ? `<ul class="lista">${l.map((u) => `<li><button type="button" class="sor" data-nyit="${esc(u.sid)}"><span class="betu">${esc((u.cegnev || "?").slice(0, 1))}</span>
      <span class="sor-fo"><b>${esc(u.cegnev)}</b><span class="halk">${u.keszultseg}% · ${u.nyitott_kerdesek ? `${u.nyitott_kerdesek} kérdés` : "nincs kérdés"} · ${u.jovahagyva ? "jóváhagyva" : "nincs jóváhagyva"}</span></span>${u.sid === A.sid ? `<span class="halk" style="font-size:13px">megnyitva</span>` : ""}${nyil}</button></li>`).join("")}</ul>` : `<p class="halk">Még nincs cég ezen a gépen.</p>`}
    <div class="blokk"><button type="button" class="gomb gomb-fo" style="width:100%" id="uj-ceg">Új cég</button></div>
    ${l.length ? `<details class="lenyilo"><summary>Törlés</summary><ul class="lista">${l.map((u) => `<li><button type="button" class="sor" data-torol="${esc(u.sid)}"><span class="sor-fo"><b>${esc(u.cegnev)}</b></span><span class="sor-ertek piros">Törlés</span></button></li>`).join("")}</ul></details>` : ""}`;
  $("#uj-ceg").addEventListener("click", () => { lapZar($("#ugyfel-panel")); tarol("esg_sid", null); A.sid = null; A.eredmeny = null; A.valaszok = {}; frissit(); ugras(1); });
  $$("#ugyfel-tartalom [data-nyit]").forEach((b) => b.addEventListener("click", async () => {
    try { A.eredmeny = await api(`/api/eredmeny?sid=${encodeURIComponent(b.dataset.nyit)}`); A.sid = b.dataset.nyit; A.valaszok = {}; tarol("esg_sid", A.sid); lapZar($("#ugyfel-panel")); frissit(); ugras(nyitottKerdesek().length ? 2 : 3); }
    catch (e) { hiba(e); }
  }));
  $$("#ugyfel-tartalom [data-torol]").forEach((b) => b.addEventListener("click", async () => {
    if (!(await megerosit({ cim: "Törli ezt a céget?", szoveg: "A munkamenet és a feltöltött dokumentumok véglegesen törlődnek.", igen: "Törlés", veszely: true }))) return;
    try { await api(`/api/ugyfelek/${encodeURIComponent(b.dataset.torol)}`, { method: "DELETE" }); } catch (e) { hiba(e); return; }
    if (b.dataset.torol === A.sid) { tarol("esg_sid", null); A.sid = null; A.eredmeny = null; frissit(); ugras(1); }
    toast("Törölve."); ugyfelLap();
  }));
  lapNyit($("#ugyfel-panel"));
}

// ---------------------------------------------------------------- Kalauz
const KALAUZ = [
  ["Fenntarthatósági jelentés, szakértelem nélkül.", "A cég saját számláiból elkészítjük a VSME-jelentést és a beszállítói kérdőívet."],
  ["Feltölti a dokumentumokat.", "Áram-, gáz-, vízszámlák, tankolások, bérszámfejtés. Az egész mappát egyszerre."],
  ["Válaszol pár kérdésre.", "Amit a papírokból nem látunk, igen/nem kérdésekkel kérdezzük meg."],
  ["Mindig látja, mi hiányzik.", "A piros pont jelzi, hol van teendő. Egy koppintás, és ott vagyunk."],
  ["Jóváhagyja, letölti.", "PDF-jelentés, kitöltött kérdőív, gépi formátum. Az adatok végig a gépén maradnak."],
];
let kIdx = 0;
function kalauzRajz() {
  const [cim, sz] = KALAUZ[kIdx], ut = kIdx === KALAUZ.length - 1;
  $("#kalauz-tartalom").innerHTML = `<p class="kalauz-szam" aria-hidden="true">${kIdx + 1}</p><h2 id="kalauz-cim">${esc(cim)}</h2><p>${esc(sz)}</p>
    <div class="potyok" aria-hidden="true">${KALAUZ.map((_, i) => `<i class="${i === kIdx ? "most" : i < kIdx ? "kesz" : ""}"></i>`).join("")}</div>
    <div class="kalauz-gombok">${kIdx ? `<button type="button" class="gomb" id="k-vissza">Vissza</button>` : `<button type="button" class="gomb" id="k-kihagy">Kihagyom</button>`}<button type="button" class="gomb gomb-fo" id="k-tovabb">${ut ? "Kezdjük" : "Tovább"}</button></div>`;
  $("#k-tovabb").addEventListener("click", () => { if (ut) kalauzZar(); else { kIdx++; kalauzRajz(); } });
  const v = $("#k-vissza"); if (v) v.addEventListener("click", () => { kIdx--; kalauzRajz(); });
  const kh = $("#k-kihagy"); if (kh) kh.addEventListener("click", kalauzZar);
  $("#k-tovabb").focus();
}
function kalauzNyit() { kIdx = 0; kalauzRajz(); $("#kalauz").showModal(); document.body.classList.add("zarva"); $("#k-tovabb").focus(); }
function kalauzZar() { tarol("esg_kalauz", "1"); $("#kalauz").close(); }

// ---------------------------------------------------------------- indulás
function frissit() {
  const nev = A.eredmeny?.ceg?.cegnev;
  document.title = nev ? `${nev} – ESG Partner` : "ESG Partner – fenntarthatósági jelentés KKV-knak";
  adatChip(); lepesSav(); if (A.eredmeny && A.eredmeny._demo) toast("DEMÓ-üzem: a számítási motor nincs bekötve.", true); }
async function indul() {
  dialogusok(); fogalmak(); feltoltesBeallit();
  const fej = $(".fej"); addEventListener("scroll", () => fej.classList.toggle("gorgetve", scrollY > 4), { passive: true });
  $$("#lepesek .lepes").forEach((b) => b.addEventListener("click", () => ugras(Number(b.dataset.lepes))));
  $$("[data-ugras]").forEach((b) => b.addEventListener("click", () => ugras(Number(b.dataset.ugras))));
  $("#valasz-gomb").addEventListener("click", valaszokKuld);
  $("#kerdes-vissza").addEventListener("click", () => { if (A.kerdesIdx > 0) { A.kerdesIdx--; rajz2("vissza"); } });
  $("#nezet-valto").addEventListener("click", () => { $$("#kerdesek [data-szam]").forEach(szamValasz); A.listaNezet = !A.listaNezet; rajz2(""); });
  $("#adat-chip").addEventListener("click", adatLap);
  $("#ugyfel-gomb").addEventListener("click", ugyfelLap);
  $("#kalauz-gomb").addEventListener("click", kalauzNyit);
  $("#kalauz").addEventListener("close", () => { tarol("esg_kalauz", "1"); if (!$$("dialog[open]").length) document.body.classList.remove("zarva"); });
  document.addEventListener("keydown", (e) => {
    if (A.lepes !== 2 || A.listaNezet || $$("dialog[open]").length || e.metaKey || e.ctrlKey || e.altKey) return;
    if (["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName)) return;
    const k = (A.eredmeny?.kerdesek || [])[A.kerdesIdx];
    if (!k || k.tipus !== "igen_nem") return;
    if (e.key === "i" || e.key === "I") { e.preventDefault(); valaszt(k.id, true); }
    if (e.key === "n" || e.key === "N") { e.preventDefault(); valaszt(k.id, false); }
  });
  try { A.meta = await api("/api/meta"); } catch (e) { hiba(e); }
  const sid = olvas("esg_sid");
  if (sid) { try { A.eredmeny = await api(`/api/eredmeny?sid=${encodeURIComponent(sid)}`); A.sid = sid; await naploBetolt(); } catch { tarol("esg_sid", null); } }
  frissit();
  const m = Number(olvas("esg_lepes")) || 0;
  ugras(!A.eredmeny ? 1 : m >= 2 ? m : nyitottKerdesek().length ? 2 : 3, { fokusz: false });
  if (!olvas("esg_kalauz")) setTimeout(kalauzNyit, MOZGAS ? 350 : 0);
}
indul();
