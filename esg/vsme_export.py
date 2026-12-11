"""VSME digitális sablon jellegű XLSX és egyszerű xBRL-JSON (OIM) kimenet.

FIGYELEM: egyszerűsített, NEM hivatalos taxonómia – az EFRAG VSME digitális sablon mintájára,
a fogalomnevek (vsme:...) saját elnevezések, nem a hivatalos EFRAG/ESEF taxonómia elemei.
"""
from __future__ import annotations

import io
import re

MEGJEGYZES = "Egyszerűsített, nem hivatalos taxonómia – EFRAG VSME digitális sablon mintájára"
IDOSZAK = ("2025-01-01", "2025-12-31")
NAMESPACE = "https://example.invalid/vsme-egyszerusitett/2025"

CONCEPTS = {
    "E01": "ElectricityFromGrid", "E02": "SelfGeneratedSolarElectricityConsumed", "E03": "NaturalGasConsumption",
    "E04": "DistrictHeatingConsumption", "E05": "DieselConsumption", "E06": "PetrolConsumption", "E07": "LpgConsumption",
    "E08": "EnergyConsumptionTotal", "E09": "EnergyConsumptionRenewable", "E10": "EnergyConsumptionNonRenewable",
    "E11": "RenewableEnergyShare",
    "G01": "GrossScope1GhgEmissions", "G02": "GrossLocationBasedScope2GhgEmissions", "G03": "GrossScope1And2GhgEmissions",
    "G04": "GhgIntensityPerRevenue",
    "T01": "TotalSiteArea", "T02": "SealedArea", "T03": "SiteInOrNearBiodiversitySensitiveArea",
    "V01": "TotalWaterWithdrawal",
    "H01": "TotalWasteGenerated", "H02": "HazardousWasteGenerated", "H03": "NonHazardousWasteGenerated",
    "H04": "WasteDivertedToRecycling", "H05": "WasteDivertedToEnergyRecovery", "H06": "WasteDirectedToDisposal",
    "H07": "WasteRecyclingRate",
    "M01": "NumberOfEmployeesHeadcount", "M02": "NumberOfMaleEmployees", "M03": "NumberOfFemaleEmployees",
    "M04": "ShareOfFemaleEmployees", "M05": "NumberOfPermanentEmployees", "M06": "NumberOfTemporaryEmployees",
    "M07": "NumberOfFullTimeEmployees", "M08": "NumberOfPartTimeEmployees", "M09": "NumberOfEmployeesWhoLeft",
    "M10": "EmployeeTurnoverRate",
    "S01": "NumberOfRecordableWorkRelatedAccidents", "S02": "NumberOfFatalitiesWorkRelatedInjuries",
    "S03": "NumberOfHoursWorked", "S04": "RateOfRecordableWorkRelatedAccidents",
    "J01": "AllEmployeesPaidAtLeastMinimumWage", "J02": "GenderPayGap", "J03": "CollectiveBargainingCoverage",
    "J04": "AverageTrainingHoursMale", "J05": "AverageTrainingHoursFemale", "J06": "AverageTrainingHoursTotal",
    "C01": "NumberOfConvictionsForCorruptionAndBribery", "C02": "AmountOfFinesForCorruptionAndBribery",
    "P01": "HasEnvironmentalPolicy", "P02": "HasCertifiedEnvironmentalManagementSystem", "P03": "HasHealthAndSafetyPolicy",
    "P04": "HasAntiCorruptionPolicyOrCodeOfConduct", "P05": "HasWhistleblowingMechanism", "P06": "HasSupplierCodeOfConduct",
}

# mezőazonosító-előtag → VSME alapmodul közzététel
PREFIX_B = {"E": "B3", "G": "B3", "T": "B5", "V": "B6", "H": "B7", "M": "B8", "S": "B9", "J": "B10", "C": "B11", "P": "B2"}
B_CIMEK = {
    "B1": "Az elkészítés alapja (cégadatok)", "B2": "Gyakorlatok, szabályzatok, jövőbeli kezdeményezések",
    "B3": "Energia és üvegházhatású gázok", "B4": "Levegő-, víz- és talajszennyezés", "B5": "Biodiverzitás",
    "B6": "Víz", "B7": "Erőforrás-felhasználás, körforgásos gazdaság, hulladék", "B8": "Munkavállalók – általános jellemzők",
    "B9": "Munkavállalók – egészség és biztonság", "B10": "Munkavállalók – javadalmazás, kollektív szerződés, képzés",
    "B11": "Korrupció és vesztegetés miatti elítélések és bírságok",
}

_UNITS = {"MWh": "unit:MWh", "tCO2e": "unit:tCO2e", "tCO2e / millió Ft árbevétel": "unit:tCO2e-per-MHUF", "m²": "unit:m2",
          "m³": "unit:m3", "t": "unit:t", "fő": "unit:pers", "%": "unit:pure", "db": "unit:pure", "óra": "unit:h",
          "eset / 1 000 000 óra": "unit:pure", "óra/fő": "unit:h-per-pers", "Ft": "iso4217:HUF"}


def _mezok(eredmeny: dict) -> list[dict]:
    return [m for m in eredmeny.get("mezok", []) if m.get("id") in CONCEPTS]


def _adoszam(eredmeny: dict) -> str:
    a = ((eredmeny.get("ceg") or {}).get("adatok") or {}).get("adoszam") or ""
    m = re.search(r"\d{8}-\d-\d{2}", str(a))
    return m.group(0) if m else "00000000-0-00"


def _forras(m: dict) -> str:
    reszek = [m.get("keplet") or ""]
    for f in (m.get("forrasok") or [])[:3]:
        reszek.append(f"{f.get('dokumentum', '')}: {f.get('reszlet', '')}".strip(": "))
    return " | ".join(r for r in reszek if r)[:1000]


def vsme_xlsx(eredmeny: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    ceg = eredmeny.get("ceg") or {}
    adatok = ceg.get("adatok") or {}
    wb = Workbook()
    ws = wb.active
    ws.title = "Leírás"
    for sor in (["VSME alapmodul – digitális sablon (egyszerűsített)"], [MEGJEGYZES], [],
                ["Cégnév", ceg.get("cegnev", "")], ["Adószám", _adoszam(eredmeny)],
                ["Időszak", f"{IDOSZAK[0]} – {IDOSZAK[1]}"], ["Fogalom-névtér", NAMESPACE],
                [], ["Készült az ESG-asszisztens KKV-knak eszközzel; az értékek forrása az MKIK-ESG-2026 mezők."]):
        ws.append(sor)
    ws["A1"].font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 70

    fej = ["Adatpont (datapoint id)", "MKIK mező", "Megnevezés", "Érték", "Mértékegység", "Forrás"]
    lapok = {}
    for b, cim in B_CIMEK.items():
        s = wb.create_sheet(b)
        s.append([f"{b} – {cim}"])
        s["A1"].font = Font(bold=True, size=12)
        s.append(fej)
        for c in s[2]:
            c.font = Font(bold=True)
        for col, w in zip("ABCDEF", (44, 11, 46, 16, 16, 90)):
            s.column_dimensions[col].width = w
        lapok[b] = s

    b1 = [("vsme:EntityName", "Cégnév", ceg.get("cegnev"), ""), ("vsme:EntityTaxIdentifier", "Adószám", _adoszam(eredmeny), ""),
          ("vsme:LegalForm", "Jogi forma", adatok.get("jogi_forma"), ""),
          ("vsme:NaceCode", "Fő tevékenység (TEÁOR'08)", adatok.get("fo_tevekenyseg_teaor08"), ""),
          ("vsme:Country", "Ország", adatok.get("orszag"), ""),
          ("vsme:Revenue", "Nettó árbevétel", adatok.get("netto_arbevetel_mft"), "millió Ft"),
          ("vsme:BalanceSheetTotal", "Mérlegfőösszeg", adatok.get("merlegfoosszeg_mft"), "millió Ft"),
          ("vsme:ReportingPeriod", "Tárgyidőszak", f"{IDOSZAK[0]} – {IDOSZAK[1]}", ""),
          ("vsme:ReportingBasis", "Elkészítés alapja", "VSME alapmodul (B1–B11)", "")]
    for cid, nev, ert, egys in b1:
        lapok["B1"].append([cid, "", nev, ert, egys, "00_cegadatok.json"])
    lapok["B4"].append(["vsme:PollutionDisclosure", "", "Levegő-, víz- és talajszennyezés", "nincs adat a csomagban", "", ""])

    for m in _mezok(eredmeny):
        v = m.get("ertek")
        if isinstance(v, bool):
            v = "igen" if v else "nem"
        lapok[PREFIX_B.get(m["id"][0], "B2")].append(
            [f"vsme:{CONCEPTS[m['id']]}", m["id"], m.get("megnevezes", ""), v if v is not None else "nincs adat",
             m.get("mertekegyseg", ""), _forras(m)])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def xbrl_json(eredmeny: dict) -> dict:
    entity = f"scheme:{_adoszam(eredmeny)}"
    period = f"{IDOSZAK[0]}T00:00:00/2026-01-01T00:00:00"
    facts = {}
    for m in _mezok(eredmeny):
        v = m.get("ertek")
        if v is None:
            continue
        dims = {"concept": f"vsme:{CONCEPTS[m['id']]}", "entity": entity, "period": period}
        fact = {"dimensions": dims}
        if isinstance(v, bool) or m.get("tipus") == "logikai":
            fact["value"] = "true" if v else "false"
        else:
            dims["unit"] = _UNITS.get(m.get("mertekegyseg", ""), "unit:pure")
            if m.get("tipus") == "egesz":
                fact["value"] = str(int(round(float(v))))
                fact["decimals"] = 0
            else:
                d = m.get("tizedes") or 0
                fact["value"] = f"{float(v):.{d}f}"
                fact["decimals"] = d
        facts[f"f-{m['id']}"] = fact
    return {
        "documentInfo": {
            "documentType": "https://xbrl.org/2021/xbrl-json",
            "namespaces": {"vsme": NAMESPACE, "iso4217": "http://www.xbrl.org/2003/iso4217",
                           "xbrli": "http://www.xbrl.org/2003/instance", "unit": f"{NAMESPACE}/unit",
                           "scheme": "https://example.invalid/hu-adoszam"},
            "taxonomy": [f"{NAMESPACE}/vsme-egyszerusitett.xsd"],
            "megjegyzes": "egyszerűsített, nem hivatalos taxonómia – " + MEGJEGYZES,
        },
        "facts": facts,
    }
