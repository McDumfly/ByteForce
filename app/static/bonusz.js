// Jóváhagyás + bónuszfunkciók (javaslatok, előző év, célok, NAV-import, VSME/xBRL, saját kérdőív, tanácsadói nézet).
// Az app.js függvényeit használja ($, esc, api, postJson, huSzam, hiba, tolt, A).
"use strict";

const B_KULCS = [["G03", "Összes kibocsátás (Scope 1+2)"], ["G01", "Scope 1"], ["G02", "Scope 2"], ["E08", "Teljes energiafelhasználás"],
  ["E01", "Villamos energia"], ["V01", "Vízfogyasztás"], ["H01", "Hulladék összesen"]];

async function bFeltolt(url, mezok, szoveg) {
  const fd = new FormData();
  fd.append("sid", A.sid);
  for (const [k, v] of Object.entries(mezok)) fd.append(k, v);
  try {
    tolt(true, szoveg || "Feldolgozás…");
    A.eredmeny = await api(url, { method: "POST", body: fd });
    hiba(null); frissit(); rajzolEllenorzes(); rajzolLetoltes();
  } catch (e) { hiba(e.message); } finally { tolt(false); }
}
async function bPost(url, body, szoveg) {
  try {
    tolt(true, szoveg || "Mentés…");
    A.eredmeny = await postJson(url, { sid: A.sid, ...body });
    hiba(null); frissit(); rajzolEllenorzes(); rajzolLetoltes();
  } catch (e) { hiba(e.message); } finally { tolt(false); }
}
function bFajlGomb(felirat, accept, cb) {
  const id = "f" + Math.random().toString(36).slice(2);
  setTimeout(() => { const i = document.getElementById(id); if (i) i.addEventListener("change", () => i.files[0] && cb(i.files[0])); });
  return `<label class="gomb gomb-masodlagos gomb-kicsi cursor-pointer">${esc(felirat)}<input id="${id}" type="file" accept="${accept}" class="hidden"></label>`;
}

// ---------------------------------------------------------------- 3. lépés: javaslatok, előző év, célok, NAV
function bonuszEllenorzes() {
  const e = A.eredmeny; const hely = $("#bonusz-3");
  if (!e || !hely) return;
  const js = e.javaslatok || [];
  const jav = js.map((j) => `<div class="p-4 bg-white rounded-xl border border-emerald-200">
      <div class="font-semibold">${esc(j.cim)} <span class="chip chip-zold ml-2">${esc(j.becsult_megtakaritas_szoveg)}</span></div>
      <p class="mt-1">${esc(j.magyarazat)}</p>
      <details class="mt-1 text-sm text-slate-600"><summary class="cursor-pointer">Hogyan számoltuk?</summary>
        <p class="mt-1"><b>Képlet:</b> ${esc(j.keplet)}</p>
        <ul class="list-disc ml-5">${(j.feltetelezesek || []).map((f) => `<li>${esc(f)}</li>`).join("")}</ul></details>
      <p class="mt-1 text-sm text-slate-600"><b>Kapcsolódó támogatási lehetőség:</b> ${esc(j.tamogatas)}</p></div>`).join("");
  const ev = e.elozo_ev;
  const tabla = ev ? `<p class="text-sm text-amber-800 mb-2">${esc(ev.megjegyzes || "")}</p>
    <div class="overflow-x-auto bg-white rounded-xl border border-slate-200"><table class="w-full text-sm">
    <thead class="bg-slate-100 text-left"><tr><th class="p-2">Mutató</th><th class="p-2">${esc(ev.ev || "Előző év")}</th><th class="p-2">2025</th><th class="p-2">Változás</th></tr></thead><tbody>
    ${ev.sorok.map((s) => `<tr class="border-t border-slate-100"><td class="p-2">${esc(s.megnevezes)} <span class="text-slate-500">(${esc(s.mertekegyseg)})</span></td>
      <td class="p-2">${s.elozo === null ? "–" : huSzam(s.elozo, 2)}</td><td class="p-2 font-semibold">${s.ertek === null ? "–" : huSzam(s.ertek, 2)}</td>
      <td class="p-2 ${s.jo_irany === true ? "text-emerald-700" : s.jo_irany === false ? "text-red-700" : ""}">${esc(s.irany)} ${s.valtozas_szazalek === null ? "" : huSzam(s.valtozas_szazalek, 1) + " %"}</td></tr>`).join("")}
    </tbody></table></div>` : `<p class="text-slate-600">Töltse fel a tavalyi MKIK-ESG-2026 JSON-t (vagy ennek az eszköznek a korábbi exportját), és megmutatjuk a változást.</p>`;
  const celok = (e.celok || []).map((c) => `<li>${esc(c.szoveg)}</li>`).join("");
  hely.innerHTML = `
  <div class="mt-8 p-5 rounded-2xl bg-emerald-50 border border-emerald-200">
    <h3 class="text-xl font-bold mb-1">Fejlesztési javaslatok és kapcsolódó támogatások</h3>
    <p class="text-sm text-slate-600 mb-3">A cég saját számaiból, kóddal becsülve (a feltételezéseket mindenhol leírjuk). Bekerül a PDF-jelentés B2 részébe.</p>
    <div class="space-y-3">${jav || "<p>Nincs javaslat.</p>"}</div>
    <p class="mt-3 text-sm text-amber-800">⚠ ${esc(e.tamogatas_figyelmeztetes || "")}</p>
  </div>
  <div class="mt-6 p-5 rounded-2xl bg-white border border-slate-200">
    <h3 class="text-xl font-bold mb-2">Évről évre összehasonlítás és célok</h3>
    <div class="flex flex-wrap gap-2 mb-3">${bFajlGomb("Előző évi JSON feltöltése", ".json", (f) => bFeltolt("/api/elozo_ev", { file: f }, "Előző év beolvasása…"))}
      <button id="b-elozo-demo" class="gomb gomb-masodlagos gomb-kicsi">FIKTÍV előző év betöltése (demó)</button></div>
    ${tabla}
    <div class="mt-4"><b>Célok</b> (bekerülnek a PDF-be):
      <ul class="list-disc ml-5 my-2">${celok || "<li class='text-slate-500'>Még nincs cél.</li>"}</ul>
      <div class="flex flex-wrap gap-2 items-center">
        <select id="b-cel-mezo" class="border rounded-lg px-2 py-2">${B_KULCS.map(([k, n]) => `<option value="${k}">${esc(n)} (${k})</option>`).join("")}</select>
        <input id="b-cel-szazalek" class="border rounded-lg px-2 py-2 w-24" value="-10" aria-label="változás %"> %-kal
        <input id="b-cel-ev" class="border rounded-lg px-2 py-2 w-24" value="2027" aria-label="cél év"> -ig (bázis: 2025)
        <button id="b-cel-gomb" class="gomb gomb-masodlagos gomb-kicsi">Cél hozzáadása</button>
        ${(e.celok || []).length ? `<button id="b-cel-torol" class="gomb gomb-masodlagos gomb-kicsi">Célok törlése</button>` : ""}</div></div>
  </div>
  <div class="mt-6 p-5 rounded-2xl bg-white border border-slate-200">
    <h3 class="text-xl font-bold mb-1">Beszerzési számlák a NAV Online Számlából</h3>
    <p class="text-sm text-slate-600 mb-3">Töltse fel a NAV Online Számla XML-exportját: a felismerhető energiatételeket (gázolaj, benzin, földgáz, villamos energia, PB-gáz) hozzáadjuk.
      Ha egy számla PDF-ben is megvan (azonos számlaszám), nem számoljuk kétszer. Minta: <code>data/demo_nav/</code> (fiktív).</p>
    ${bFajlGomb("NAV XML feltöltése", ".xml", (f) => bFeltolt("/api/nav", { file: f }, "NAV-számlák beolvasása…"))}
  </div>`;
  $("#b-elozo-demo").addEventListener("click", () => bFeltolt("/api/elozo_ev", { demo: "1" }, "Demó előző év betöltése…"));
  $("#b-cel-gomb").addEventListener("click", () => {
    const uj = { mezo: $("#b-cel-mezo").value, valtozas_szazalek: $("#b-cel-szazalek").value, bazis_ev: 2025, cel_ev: $("#b-cel-ev").value };
    const regi = (A.eredmeny.celok || []).map((c) => ({ mezo: c.mezo, valtozas_szazalek: c.valtozas_szazalek, bazis_ev: c.bazis_ev, cel_ev: c.cel_ev }));
    bPost("/api/celok", { celok: [...regi, uj] });
  });
  const t = $("#b-cel-torol"); if (t) t.addEventListener("click", () => bPost("/api/celok", { celok: [] }));
}

// ---------------------------------------------------------------- 4. lépés: jóváhagyás, további exportok, saját kérdőív
function bonuszLetoltes() {
  const e = A.eredmeny; const hely = $("#jovahagyas");
  if (!e || !hely) return;
  const j = e.jovahagyas;
  const kezi = (e.mezok || []).filter((m) => m.kezi).length;
  hely.innerHTML = j
    ? `<div class="p-5 rounded-2xl bg-emerald-50 border-2 border-emerald-400 flex flex-wrap gap-3 items-center justify-between">
        <div><b class="text-emerald-800">✔ Jóváhagyva:</b> ${esc(j.ido.replace("T", " "))} – ${esc(j.nev)}. A jelentésben ez szerepel.</div>
        <button id="b-visszavon" class="gomb gomb-masodlagos gomb-kicsi">Jóváhagyás visszavonása</button></div>`
    : `<div class="p-5 rounded-2xl bg-amber-50 border-2 border-amber-400">
        <p class="font-semibold text-lg">Jóváhagyás a letöltés előtt</p>
        <p class="text-slate-700 mb-3">Átnézte az értékeket (${kezi} kézzel módosított)? A jóváhagyás nélkül letöltött PDF-en ez áll: <b>„NINCS JÓVÁHAGYVA – tervezet”</b>.</p>
        <div class="flex flex-wrap gap-2"><input id="b-nev" class="border rounded-lg px-3 py-2" placeholder="Jóváhagyó neve" value="${esc(olvas("esg_jovahagyo") || "")}">
        <button id="b-jovahagy" class="gomb gomb-fo">Jóváhagyom az értékeket</button></div></div>`;
  const g = $("#b-jovahagy");
  if (g) g.addEventListener("click", () => { tarol("esg_jovahagyo", $("#b-nev").value); bPost("/api/jovahagyas", { nev: $("#b-nev").value }, "Jóváhagyás…"); });
  const v = $("#b-visszavon"); if (v) v.addEventListener("click", () => bPost("/api/jovahagyas", { visszavon: true }));
  document.querySelectorAll("[data-export]").forEach((a) => a.classList.toggle("opacity-60", !j));
  const x = $("#bonusz-4"); if (!x) return;
  const s = encodeURIComponent(A.sid);
  x.innerHTML = `<h3 class="text-xl font-bold mt-8 mb-3">EFRAG VSME digitális sablon (egyszerűsített, nem hivatalos taxonómia)</h3>
    <div class="grid sm:grid-cols-2 gap-4">
      <a class="letolt" href="/api/export/vsme_xlsx?sid=${s}"><span class="text-3xl">📗</span><span><b>VSME-sablon (Excel)</b><br><span class="text-sm text-slate-600">B1–B11 munkalapok, adatpont, érték, egység, forrás</span></span></a>
      <a class="letolt" href="/api/export/xbrl?sid=${s}"><span class="text-3xl">🧩</span><span><b>xBRL-JSON</b><br><span class="text-sm text-slate-600">OIM-stílus, vsme:* fogalmak – egyszerűsített, nem hivatalos</span></span></a>
    </div>
    <div class="mt-6 p-4 bg-white rounded-2xl border border-slate-200">
      <b>Saját kérdőívsablon</b> – ha a partnere más kérdéseket kér: JSON <code>{"kerdesek":[{"id","kerdes","mezo","mertekegyseg"}]}</code>.
      Most használt: <b>${esc(e.kerdoiv_sablon_nev || (A.meta && A.meta.kerdoiv_sablon) || "alap")}</b>
      <div class="flex flex-wrap gap-2 mt-2">${bFajlGomb("Kérdőív-JSON feltöltése", ".json", (f) => bFeltolt("/api/kerdoiv_sablon", { file: f }, "Sablon betöltése…"))}
      ${e.kerdoiv_sablon_nev ? `<button id="b-sablon-torol" class="gomb gomb-masodlagos gomb-kicsi">Vissza az alap sablonra</button>` : ""}</div></div>`;
  const st = $("#b-sablon-torol"); if (st) st.addEventListener("click", () => bFeltolt("/api/kerdoiv_sablon", { torles: "1" }));
}

// ---------------------------------------------------------------- tanácsadói nézet
async function tanacsadoNezet() {
  const p = $("#tanacsado");
  if (!p.classList.contains("hidden")) { p.classList.add("hidden"); return; }
  try {
    const lista = await api("/api/ugyfelek");
    p.innerHTML = `<div class="flex justify-between items-center mb-3"><h2 class="text-2xl font-bold">Ügyfelek ezen a gépen</h2>
      <button id="b-tan-bezar" class="gomb gomb-masodlagos gomb-kicsi">Bezárás</button></div>
      <p class="text-sm text-slate-600 mb-3">Csak ezen a számítógépen tárolt munkamenetek (a <code>munka/</code> mappában). Semmi nem kerül máshová.</p>
      <div class="overflow-x-auto bg-white rounded-2xl border border-slate-200"><table class="w-full text-sm"><thead class="bg-slate-100 text-left"><tr>
      <th class="p-2">Cég</th><th class="p-2">Dátum</th><th class="p-2">Készültség</th><th class="p-2">Nyitott kérdés</th><th class="p-2">Észrevétel</th><th class="p-2">Jóváhagyva</th><th class="p-2"></th></tr></thead><tbody>
      ${lista.map((u) => `<tr class="border-t border-slate-100"><td class="p-2 font-semibold">${esc(u.cegnev)}</td><td class="p-2">${esc(u.datum.replace("T", " "))}</td>
        <td class="p-2">${u.keszultseg} %</td><td class="p-2">${u.nyitott_kerdesek}</td><td class="p-2">${u.anomaliak}</td><td class="p-2">${u.jovahagyva ? "✔ " + esc(u.jovahagyva.replace("T", " ")) : "–"}</td>
        <td class="p-2 whitespace-nowrap"><button class="gomb gomb-masodlagos gomb-kicsi" data-nyit="${u.sid}">Megnyitás</button> <button class="gomb gomb-masodlagos gomb-kicsi" data-torol="${u.sid}">Törlés</button></td></tr>`).join("") || `<tr><td class="p-2" colspan="7">Még nincs munkamenet.</td></tr>`}
      </tbody></table></div>`;
    p.classList.remove("hidden");
    $("#b-tan-bezar").addEventListener("click", () => p.classList.add("hidden"));
    p.querySelectorAll("[data-nyit]").forEach((b) => b.addEventListener("click", async () => {
      try { A.eredmeny = await api(`/api/eredmeny?sid=${b.dataset.nyit}`); A.sid = b.dataset.nyit; tarol("esg_sid", A.sid); p.classList.add("hidden"); frissit(); ugras(3); }
      catch (e) { hiba(e.message); }
    }));
    p.querySelectorAll("[data-torol]").forEach((b) => b.addEventListener("click", async () => {
      if (!confirm("Biztosan törli ezt a munkamenetet és a feltöltött dokumentumokat erről a gépről?")) return;
      try { await api(`/api/ugyfelek/${b.dataset.torol}`, { method: "DELETE" }); if (A.sid === b.dataset.torol) { tarol("esg_sid", null); } p.classList.add("hidden"); tanacsadoNezet(); }
      catch (e) { hiba(e.message); }
    }));
  } catch (e) { hiba(e.message); }
}

// ---------------------------------------------------------------- bekötés az app.js rajzolóiba
(function () {
  const r3 = rajzolEllenorzes, r4 = rajzolLetoltes;
  rajzolEllenorzes = function () { r3(); bonuszEllenorzes(); };
  rajzolLetoltes = function () { r4(); bonuszLetoltes(); };
  const g = $("#tanacsado-gomb"); if (g) g.addEventListener("click", tanacsadoNezet);
})();
