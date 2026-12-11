// Vezetői elemzés: havi trend, intenzitásmutatók, flotta (app/elemzes.py)
// Az app.js globális segédeit (esc, huSzam) használja; az app.js előtt töltődik be, de csak utána hívódik.
"use strict";

const VZ_STILUS = {
  fo: ["bg-emerald-50 border-emerald-400", "🎯"],
  figyel: ["bg-amber-50 border-amber-300", "⚠"],
  tipp: ["bg-sky-50 border-sky-300", "💡"],
  jo: ["bg-white border-emerald-200", "✓"],
  info: ["bg-white border-slate-200", "ⓘ"],
};
const VZ = { sorozat: null };

function vzPontok(pontok) {
  return `<div class="grid md:grid-cols-2 gap-3">${(pontok || []).map((p) => {
    const [osztaly, ikon] = VZ_STILUS[p.tipus] || VZ_STILUS.info;
    return `<div class="p-4 rounded-xl border-2 ${osztaly} ${p.tipus === "fo" ? "md:col-span-2" : ""}">
      <p class="font-semibold">${ikon} ${esc(p.cim)}</p><p class="mt-1">${esc(p.szoveg)}</p></div>`;
  }).join("")}</div>`;
}

function vzDiagram(s, honapok) {
  const W = 640, H = 200, bal = 8, also = 22, fent = 18;
  const max = Math.max(...s.ertekek, 1);
  const sav = (W - bal * 2) / 12;
  const oszlopok = s.ertekek.map((v, i) => {
    const h = (v / max) * (H - also - fent);
    const x = bal + i * sav + 4, y = H - also - h;
    const nincs = s.nincs_adat[i], potolt = s.potolt[i];
    const szin = nincs ? "#fca5a5" : potolt ? "#a7f3d0" : "#059669";
    const cimke = `${honapok[i]}: ${nincs ? "nincs adat" : huSzam(v, 0) + " " + s.egyseg}${potolt && !nincs ? " (pótolt)" : ""}`;
    return `<g><title>${esc(cimke)}</title>
      ${nincs ? `<rect x="${x}" y="${H - also - 6}" width="${sav - 8}" height="6" fill="${szin}"/>`
              : `<rect x="${x}" y="${y}" width="${sav - 8}" height="${h}" rx="3" fill="${szin}"/>`}
      <text x="${x + (sav - 8) / 2}" y="${H - 6}" text-anchor="middle" font-size="11" fill="#475569">${esc(honapok[i])}</text></g>`;
  }).join("");
  return `<svg viewBox="0 0 ${W} ${H}" class="w-full h-auto" role="img" aria-label="${esc(s.nev)} havonta">${oszlopok}</svg>`;
}

function vzHavi(h) {
  if (!h) return "";
  const sor = h.sorozatok;
  if (!sor.find((s) => s.kulcs === VZ.sorozat)) VZ.sorozat = (sor.find((s) => s.kulcs === "foldgaz_kwh") || sor[0]).kulcs;
  const akt = sor.find((s) => s.kulcs === VZ.sorozat);
  return `<div class="mb-5">
    <h4 class="text-lg font-bold mb-2">Havi trend</h4>
    <div class="flex flex-wrap gap-2 mb-3">${sor.map((s) =>
      `<button data-vz-sorozat="${esc(s.kulcs)}" class="px-3 py-1 rounded-full border-2 text-sm ${s.kulcs === VZ.sorozat ? "bg-emerald-700 text-white border-emerald-700" : "bg-white border-slate-300"}">${esc(s.nev)}</button>`).join("")}</div>
    <div class="p-3 rounded-xl border border-slate-200 bg-white">
      <p class="text-sm text-slate-600 mb-1">${esc(akt.nev)} – éves összesen <b>${huSzam(akt.osszes, 0)} ${esc(akt.egyseg)}</b></p>
      ${vzDiagram(akt, h.honapok)}
      <p class="text-xs text-slate-500 mt-1"><span class="inline-block w-3 h-3 align-middle rounded bg-emerald-600"></span> számla/bizonylat
        <span class="inline-block w-3 h-3 align-middle rounded bg-emerald-200 ml-3"></span> pótolt
        <span class="inline-block w-3 h-3 align-middle rounded bg-red-300 ml-3"></span> nincs adat</p>
    </div>
    <div class="mt-3">${vzPontok(h.pontok)}</div></div>`;
}

function vzIntenzitas(lista) {
  if (!(lista || []).length) return "";
  return `<div class="mb-5"><h4 class="text-lg font-bold mb-2">Intenzitásmutatók</h4>
    <div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">${lista.map((m) => `
      <div class="p-4 rounded-xl border-2 border-slate-200 bg-white">
        <p class="text-sm text-slate-600">${esc(m.nev)}</p>
        <p class="text-2xl font-bold text-emerald-800">${esc(m.szoveg)} <span class="text-base font-normal">${esc(m.egyseg)}</span></p>
        <p class="text-xs text-slate-500 mt-1">${esc(m.magyarazat)} Alapja: ${(m.mezok || []).map(esc).join(", ")}</p>
      </div>`).join("")}</div></div>`;
}

function vzFlotta(f) {
  if (!f) return "";
  return `<div><h4 class="text-lg font-bold mb-2">Flotta-elemzés</h4>
    <div class="mb-3">${vzPontok(f.pontok)}</div>
    <div class="overflow-x-auto"><table class="w-full text-sm bg-white rounded-xl border border-slate-200">
      <thead class="bg-slate-100 text-left"><tr>
        <th class="p-2">#</th><th class="p-2">Rendszám</th><th class="p-2">Típus</th><th class="p-2">Üzemanyag</th>
        <th class="p-2">Év</th><th class="p-2">Tulajdon</th><th class="p-2 text-right">Liter</th><th class="p-2 text-right">Ft</th>
        <th class="p-2 text-right">t CO₂e</th><th class="p-2 text-right">Flotta %</th></tr></thead>
      <tbody>${f.jarmuvek.map((j, i) => `<tr class="border-t border-slate-100">
        <td class="p-2">${i + 1}</td><td class="p-2 font-semibold">${esc(j.rendszam)}</td><td class="p-2">${esc(j.tipus)}</td>
        <td class="p-2">${esc(j.uzemanyag)}</td><td class="p-2">${esc(j.gyartasi_ev ?? "–")}</td><td class="p-2">${esc(j.tulajdon)}</td>
        <td class="p-2 text-right">${j.kartyas ? huSzam(j.liter, 0) : "–"}</td><td class="p-2 text-right">${j.kartyas ? huSzam(j.ft, 0) : "–"}</td>
        <td class="p-2 text-right">${j.kartyas ? huSzam(j.co2_t, 1) : "–"}</td><td class="p-2 text-right">${j.kartyas ? huSzam(j.co2_arany, 1) : "–"}</td></tr>`).join("")}
      </tbody></table></div>
    <p class="text-xs text-slate-500 mt-1">Sorrend: kibocsátás × életkor (elöl a cserére leginkább érdemes járművek). A kártyás tankolások és a flottalista alapján.</p></div>`;
}

function vezetoiHtml(v) {
  if (!v) return "";
  return `<div class="bg-white rounded-2xl border-2 border-slate-300 p-5 shadow-sm">
    <h3 class="text-xl font-bold text-emerald-800 mb-3">Vezetői elemzés: hol lehet spórolni?</h3>
    ${vzHavi(v.havi)}${vzIntenzitas(v.intenzitas)}${vzFlotta(v.flotta)}
    <p class="text-xs text-slate-500 mt-3">${esc(v.megjegyzes)}</p></div>`;
}

function vezetoiRajzol(hely, v) {
  hely.innerHTML = vezetoiHtml(v);
  hely.querySelectorAll("[data-vz-sorozat]").forEach((b) => b.addEventListener("click", () => {
    VZ.sorozat = b.dataset.vzSorozat;
    vezetoiRajzol(hely, v);
  }));
}
