import json
import re
import unittest
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

from pypdf import PdfReader

from app import app
from esg.formatum import FIELD_BY_ID, QUESTIONS


COMPANY = "Kőműves Őr Kft."
ENERGY = 321.456
SOURCE = "energia_osszesito.xlsx"

OWNER_ANSWERS = {
    "T03": False, "C01": 0, "C02": 0,
    "P01": False, "P02": False, "P03": True, "P04": False, "P05": False, "P06": False,
}


def _package():
    with BytesIO() as data:
        with ZipFile(data, "w") as archive:
            archive.writestr(
                "01_export/00_cegadatok.json",
                json.dumps({"cegnev": COMPANY, "targyev": 2025, "jogi_forma": "Kft."}),
            )
        return data.getvalue()


def _calculation(values, anomalies=None):
    return {
        "ertekek": values,
        "forrasok": {key: f"{SOURCE} – ellenőrzött tesztérték." for key in values},
        "anomaliak": anomalies or [],
        "figyelmeztetesek": [],
    }


class PdfExportsTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.package = _package()
        totals = {
            code: False if field["type"] == "logikai" else 0
            for code, field in FIELD_BY_ID.items()
            if code not in QUESTIONS
        }
        totals.update(E08=ENERGY, G01=45.67, V01=725)
        finance = {code: value for code, value in totals.items() if code[0] in "EGV"}
        workforce = {code: value for code, value in totals.items() if code[0] not in "EGV"}

        for stub in (
            patch("app._last_calculation", None),
            patch("app.compute_invoice_metrics", return_value=_calculation(finance, ["HIANYZO_SZAMLA"])),
            patch("app.compute_workbook_metrics", return_value=_calculation(workforce)),
        ):
            stub.start()
            self.addCleanup(stub.stop)

    def _submit(self, answers):
        with BytesIO(self.package) as upload:
            return self.client.post("/api/process", data={
                "file": (upload, "pdf-teszt.zip"), "ceg": "01", "valaszok": json.dumps(answers),
            })

    def _snapshot(self, answers):
        response = self._submit(answers)
        self.assertEqual(response.status_code, 200, response.get_json())
        return response.get_json()

    def _export(self, name, token):
        return self.client.post(f"/api/export/{name}", json={"token": token})

    def _pdf_text(self, response):
        self.assertEqual(response.status_code, 200, response.get_json(silent=True))
        self.assertEqual(response.mimetype, "application/pdf")
        self.assertIn("attachment;", response.headers["Content-Disposition"])
        self.assertIn(".pdf", response.headers["Content-Disposition"])
        with BytesIO(response.data) as data:
            return "\n".join(page.extract_text() for page in PdfReader(data).pages)

    def test_vsme_uses_the_validated_json_values_without_the_extra_answer(self):
        snapshot = self._snapshot(OWNER_ANSWERS)
        self.assertTrue(snapshot["validation"]["complete"])
        self.assertEqual(snapshot["document"]["ertekek"]["E08"], ENERGY)
        self.assertFalse(snapshot["exports"]["questionnaire"]["complete"])
        self.assertIsNone(snapshot["exports"]["questionnaire"]["answer"])
        self.assertIn("3 év", snapshot["exports"]["questionnaire"]["question"])

        token = snapshot["exports"]["token"]
        report = self._pdf_text(self._export("vsme", token))
        self.assertIn(COMPANY, report)
        self.assertIn("321,456", report)
        self.assertIn(SOURCE, report)
        self.assertEqual(self._export("questionnaire", token).status_code, 422)

    def test_explicit_no_completes_all_22_questions_without_changing_the_json(self):
        initial = self._snapshot(OWNER_ANSWERS)
        snapshot = self._snapshot({**OWNER_ANSWERS, "K20": False})
        self.assertEqual(snapshot["document"], initial["document"])
        self.assertTrue(snapshot["exports"]["questionnaire"]["complete"])
        self.assertIs(snapshot["exports"]["questionnaire"]["answer"], False)

        report = self._pdf_text(self._export("questionnaire", snapshot["exports"]["token"]))
        self.assertIn(COMPANY, report)
        self.assertIn("321,456", report)
        self.assertEqual(set(re.findall(r"\bK\d{2}\b", report)), {f"K{number:02}" for number in range(1, 23)})
        k20_answer = re.search(r"\bK20\b(.*?)\bK21\b", report, re.S)
        self.assertIsNotNone(k20_answer)
        self.assertRegex(k20_answer.group(1), r"\bNem\b")

    def test_positive_current_year_answer_derives_yes_and_rejects_a_contradiction(self):
        for code in ("C01", "C02"):
            with self.subTest(field=code):
                positive = {**OWNER_ANSWERS, code: 1}
                snapshot = self._snapshot(positive)
                self.assertTrue(snapshot["exports"]["questionnaire"]["complete"])
                self.assertIs(snapshot["exports"]["questionnaire"]["answer"], True)
                response = self._submit({**positive, "K20": False})
                self.assertEqual(response.status_code, 422, response.get_json())
                self.assertIn("K20", response.get_json()["error"])
        self.assertEqual(self._submit({**OWNER_ANSWERS, "K20": "false"}).status_code, 422)

    def test_incomplete_or_tampered_snapshot_is_rejected(self):
        incomplete = self._snapshot({})
        self.assertFalse(incomplete["validation"]["complete"])
        self.assertIsNone(incomplete["exports"]["token"])
        token = self._snapshot(OWNER_ANSWERS)["exports"]["token"]
        position = len(token) // 2
        replacement = "A" if token[position] != "A" else "B"
        tampered = token[:position] + replacement + token[position + 1:]
        for invalid_token in (None, "invalid-snapshot", tampered):
            with self.subTest(token_type=type(invalid_token).__name__):
                response = self._export("vsme", invalid_token)
                self.assertEqual(response.status_code, 422)
                self.assertIn("error", response.get_json())


if __name__ == "__main__":
    unittest.main()
