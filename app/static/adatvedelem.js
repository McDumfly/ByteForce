// Adatvédelmi panel: AI-hozzájárulás (alapból ki), adatkezelési napló, végleges törlés.
"use strict";
(function () {
  const q = (s) => document.querySelector(s);
  const e = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  async function hiv(url, opt = {}) {
    const r = await fetch(url, { headers: { "Content-Type": "application/json" }, credentials: "same-origin", ...opt });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.hiba || "Hiba történt.");
    return j;
  }
  // az app.js globális állapota (A) – ugyanabban a globális hatókörben
  const sid = () => (typeof A !== "undefined" && A.sid) || (() => { try { return localStorage.getItem("esg_sid"); } catch { return null; } })();

  function naploRajz(n, hj) {
    const kapcs = q("#ai-kapcsolo");
    kapcs.checked = !!hj;
    q("#ai-hozzajarulas-ido").textContent = hj ? `Hozzájárulás rögzítve: ${hj.ido} (${hj.host}, ${hj.modell})` : "";
    const sorok = (n || []).filter((x) => x.kuldve || x.mi);
    q("#naplo").innerHTML = !sorok.length ? "Még nem került adat harmadik félhez." :
      `<div class="overflow-x-auto"><table class="w-full text-left"><tr><th>Idő</th><th>Szolgáltató</th><th>Modell</th><th>Dokumentum</th><th>Mi került át</th><th>Méret</th><th>Ujjlenyomat</th></tr>` +
      sorok.map((x) => `<tr class="border-t border-slate-100"><td>${e(x.ido)}</td><td>${e(x.host)}${x.helyi ? " (helyi)" : ""}</td><td>${e(x.modell)}</td><td>${e(x.dokumentum)}</td><td>${e(x.mi)}${x.megjegyzes ? " – " + e(x.megjegyzes) : ""}</td><td>${x.bajt ? e(x.bajt) + " B" : "–"}</td><td>${e((x.sha256 || []).join(", "))}</td></tr>`).join("") +
      `</table></div>`;
  }

  async function frissit() {
    const s = sid();
    if (!s) return;
    try { const r = await hiv(`/api/naplo?sid=${encodeURIComponent(s)}`); naploRajz(r.adatkezelesi_naplo, r.ai_hozzajarulas); } catch { /* nincs munkamenet */ }
  }

  async function indul() {
    try {
      const m = await hiv("/api/meta");
      q("#megorzes").textContent = m.megorzes_ora;
      const ai = m.ai || {};
      const kapcs = q("#ai-kapcsolo");
      if (ai.szolgaltato === "nincs") { kapcs.disabled = true; }
      else {
        q("#ai-reszletek").innerHTML = `Szolgáltató: <b>${e(ai.host)}</b> · modell: <b>${e(ai.modell)}</b> · ` +
          (ai.szolgaltato === "helyi" ? "<b>helyi</b> (az adat nem hagyja el a gépet/hálózatot)" : "<b>külső szolgáltató</b> – a kitakart oldalképek elhagyják a gépet") +
          `.<br>Mi kerül át: kizárólag a helyben ki nem olvasható szkennelt oldalak képe, kitakart személyes és cégazonosító adatokkal.`;
      }
      kapcs.addEventListener("change", async () => {
        const s = sid();
        if (!s) { kapcs.checked = false; alert("Előbb töltse fel a dokumentumokat (1. lépés)."); return; }
        if (kapcs.checked && !confirm("Engedélyezi, hogy a helyben ki nem olvasható szkennelt oldalak kitakart képe a megadott AI-szolgáltatóhoz kerüljön? Ezután futtassa újra a feldolgozást.")) { kapcs.checked = false; return; }
        try { const r = await hiv("/api/ai-hozzajarulas", { method: "POST", body: JSON.stringify({ sid: s, engedely: kapcs.checked }) }); naploRajz(r.adatkezelesi_naplo, r.ai_hozzajarulas); }
        catch (x) { kapcs.checked = false; alert(x.message); }
      });
      q("#torles-gomb").addEventListener("click", async () => {
        const s = sid();
        if (!s) { alert("Nincs törölhető munkamenet."); return; }
        if (!confirm("Biztosan véglegesen törli az összes feltöltött fájlt, az eredményt, a gyorsítótárat és a naplót? Ez nem vonható vissza.")) return;
        try { await hiv("/api/torles", { method: "POST", body: JSON.stringify({ sid: s }) }); } catch { /* már törölve */ }
        try { localStorage.removeItem("esg_sid"); } catch { /* */ }
        alert("Az adatai törölve.");
        location.reload();
      });
    } catch { /* a fő felület jelzi a hibát */ }
    frissit();
    setInterval(frissit, 15000);
  }
  indul();
})();
