# Adatvédelmi tájékoztató (GDPR-szempontú összefoglaló)

Az esgs (ESG segéd) a KKV saját gépén (vagy saját szerverén) fut. Az adatkezelő maga a KKV; az eszköz
fejlesztője nem fér hozzá az adatokhoz. Ez a leírás segít a KKV-nak a saját adatkezelési nyilvántartásához.

> Az eszköz mesterséges intelligenciát használ, az eredmény nem szakértői tanácsadás.

## Kezelt adatkategóriák

| Kategória | Példa | Hol kerül feldolgozásra |
|---|---|---|
| Cégadatok | cégnév, árbevétel, létszám (`00_cegadatok.json`) | helyben |
| Számlák (szerződéses partnerek adatai) | vevő/szállító neve, címe, adószáma, POD, mérőszám, fogyasztás | helyben; szkennelt oldal csak hozzájárulással, **kitakarva** |
| Munkavállalói (HR) adatok | bérszámfejtési összesítő, baleseti nyilvántartás | **kizárólag helyben**, soha nem kerül AI-hoz |
| Flotta, hulladék | rendszám, mennyiségek | helyben (rendszám a kitakart képen látható maradhat) |
| Tulajdonosi válaszok | igen/nem, számok | helyben |

## Cél és jogalap

- **Cél:** a VSME-alapú ESG-jelentés és a beszállítói kérdőív elkészítése a cég saját dokumentumaiból.
- **Jogalap:** *[a KKV tölti ki – jellemzően GDPR 6. cikk (1) f) jogos érdek (üzleti partneri adatszolgáltatás),
  illetve c) jogi kötelezettség, ha jogszabály vagy szerződés írja elő a jelentést]*. HR-adatoknál csak
  összesített (nem egyéni) adatokat használjunk, ahol lehet.

## Megőrzés és törlés

- A feltöltött fájlok, az eredmény, az AI-gyorsítótár és a napló a munkamenettel együtt **`ESG_MEGORZES_ORA`
  (alapból 24) óra után automatikusan törlődik**.
- Az „Adataim végleges törlése” gomb (`POST /api/torles`) azonnal töröl mindent.
- A letöltött jelentések (PDF, XLSX, JSON, CSV) a felhasználó gépén maradnak; ezek kezelése a KKV felelőssége.

## Adatbiztonság

- Tárolás AES-256-GCM titkosítással; kulcs `ESG_KULCS` vagy `./kulcs/esg.kulcs` (0600), a munka-mappán kívül.
- Feldolgozás privát (0700) ideiglenes mappában, ami a futás után azonnal törlődik.
- A felület alapból csak a helyi gépről érhető el (`127.0.0.1`), külső forrást nem tölt be; opcionális jelszó (`ESG_JELSZO`).

## Adatfeldolgozók (harmadik felek)

- **Alapbeállításban nincs.** Minden szövegfelismerés helyben (tesseract) történik.
- Ha a KKV beállít egy AI-szolgáltatót (`LLM_BASE_URL`) **és** a felületen kifejezetten engedélyezi az
  AI-kiolvasást, akkor a helyben ki nem olvasható szkennelt oldalak **kitakart képe** a szolgáltatóhoz kerül.
  Ilyenkor a szolgáltató adatfeldolgozó: a KKV-nak adatfeldolgozói szerződést (DPA) kell kötnie, és
  EU-n kívüli szolgáltatónál a harmadik országba továbbítás feltételeit (pl. SCC) is biztosítania kell.
- Minden külső hívás bekerül az **adatkezelési naplóba** (idő, szolgáltató, modell, dokumentum neve,
  bájtméret, ujjlenyomat – tartalom nélkül), amely a felületen és a PDF-jelentésben is megjelenik.

## Helyi vagy EU-s modell (ajánlott)

Helyi modell Ollamával – az adat nem hagyja el a gépet:

```bash
# docker-compose.yml: vegye ki a megjegyzésjeleket az ollama szolgáltatás elől, majd
docker compose up -d
docker compose exec ollama ollama pull qwen2.5vl:7b
# .env
LLM_BASE_URL=http://ollama:11434/v1
LLM_MODEL=qwen2.5vl:7b
```

Docker nélkül: `ollama serve`, majd `LLM_BASE_URL=http://localhost:11434/v1`. EU-s szolgáltatónál
adjon meg EU-ban üzemeltetett, OpenAI-kompatibilis végpontot; a felület megmutatja a hostot és jelzi,
hogy külső szolgáltatóról van szó.

## Érintetti jogok

A KKV mint adatkezelő biztosítja a hozzáférés, helyesbítés, törlés, korlátozás és tiltakozás jogát. Az eszközben:
- **hozzáférés / helyesbítés:** a 3. lépésben minden érték és forrása látható, kézzel javítható;
- **törlés:** „Adataim végleges törlése” gomb, illetve automatikus törlés a megőrzési idő után;
- **átláthatóság:** a „Hová kerülnek az adatok?” panel és az adatkezelési napló.
