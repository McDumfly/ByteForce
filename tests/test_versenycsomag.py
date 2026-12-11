"""Local API tests. Set MKIK_TEST_PACKAGE to the official ZIP to test its real data."""

import json
import os
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from app import app
from esg.formatum import FIELD_BY_ID, compare_reference, validate_document, values_match


# Typed responses entered in place of a participant reading the mock interviews.
# The production app never opens the interviews or takes values from scored references.
MANUAL_ANSWERS = {
    "01": {
        "T03": False, "C01": 0, "C02": 0,
        "P01": False, "P02": False, "P03": True, "P04": False, "P05": False, "P06": False,
    },
    "02": {
        "T03": False, "C01": 0, "C02": 0,
        "P01": True, "P02": False, "P03": True, "P04": True, "P05": False, "P06": True,
    },
    "03": {
        "T03": True, "C01": 0, "C02": 0,
        "P01": True, "P02": True, "P03": True, "P04": True, "P05": False, "P06": False,
    },
}


def _post_package(client, endpoint, package, **form):
    with BytesIO(package) as upload:
        response = client.post(endpoint, data={"file": (upload, "versenyzoi_csomag.zip"), **form})
    # Werkzeug spools the outer multipart request for the full-size fixture.
    response.request.environ["wsgi.input"].close()
    return response


def _fixture_package():
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr(
            "mintacegek/01_ceg/00_cegadatok.json",
            json.dumps({"cegnev": "Kovászos Kenyér Kft.", "targyev": 2025}),
        )
        archive.writestr(
            "fejlesztesi_referencia/04_ceg_referencia.json",
            json.dumps({"formatum": "MKIK-ESG-2026", "ceg": "04", "ertekek": {}}),
        )
    return stream.getvalue()


class FormatAndEndpointsTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_strict_types_and_missing_fields(self):
        document = {
            "formatum": "MKIK-ESG-2026", "ceg": "01",
            "ertekek": {"E01": "244.032", "C01": False, "P01": 0},
            "anomaliak": [],
        }
        validation = validate_document(document)
        self.assertFalse(validation["valid"])
        self.assertFalse(validation["complete"])
        self.assertEqual(len(validation["errors"]), 3)
        self.assertEqual(len(validation["missing"]), 51)

    def test_numeric_comparison_uses_catalog_precision(self):
        field = FIELD_BY_ID["E01"]
        self.assertTrue(values_match(123.4565, 123.456, field))
        self.assertFalse(values_match(123.4566, 123.456, field))
        self.assertFalse(values_match("123.456", 123.456, field))

    def test_reference_mismatches_carry_expected_value(self):
        document = {"formatum": "MKIK-ESG-2026", "ceg": "01",
                     "ertekek": {"E01": 120.0, "P01": True, "C01": 0}}
        reference = {"formatum": "MKIK-ESG-2026", "ceg": "01",
                     "ertekek": {"E01": 123.456, "P01": False, "C01": "nulla"}}
        result = compare_reference(document, reference)
        mismatches = {item["id"]: item for item in result["mismatches"]}
        self.assertEqual(mismatches["E01"], {"id": "E01", "has_value": True, "comparable": True, "expected": 123.456})
        self.assertEqual(mismatches["P01"]["expected"], False)
        self.assertEqual(mismatches["C01"], {"id": "C01", "has_value": True, "comparable": False, "expected": None})
        self.assertFalse(mismatches["E02"]["comparable"])
        self.assertEqual(document["ertekek"], {"E01": 120.0, "P01": True, "C01": 0})
        self.assertIsNone(compare_reference(document, {**reference, "ceg": "02"}))

    def test_only_uploaded_company_documents_make_a_company_available(self):
        package = _fixture_package()
        listing = _post_package(self.client, "/api/companies", package)
        self.assertEqual(listing.status_code, 200, listing.get_json())
        self.assertEqual(listing.get_json()["companies"], [
            {"id": "01", "name": "Kovászos Kenyér Kft.", "year": 2025, "has_reference": False},
        ])
        hidden = _post_package(self.client, "/api/process", package, ceg="04")
        self.assertEqual(hidden.status_code, 422)
        self.assertIn("nem található", hidden.get_json()["error"])

    def test_rejects_wrong_manual_answer_types(self):
        package = _fixture_package()
        for answers in ({"P01": "false"}, {"C01": False}, {"C02": 0.1}, {"C02": -1}):
            with self.subTest(answers=answers):
                response = _post_package(
                    self.client, "/api/process", package, ceg="01", valaszok=json.dumps(answers),
                )
                self.assertEqual(response.status_code, 422)
                self.assertIn(next(iter(answers)), response.get_json()["error"])

    def test_rejects_invalid_archive(self):
        response = _post_package(self.client, "/api/companies", b"not a zip")
        self.assertEqual(response.status_code, 422)


class ContestPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configured_path = os.environ.get("MKIK_TEST_PACKAGE")
        if not configured_path:
            raise unittest.SkipTest("MKIK_TEST_PACKAGE nincs megadva.")
        path = Path(configured_path)
        if not path.is_file():
            raise unittest.SkipTest(f"A versenyzői ZIP nem található: {path}")
        cls.package = path.read_bytes()

    def setUp(self):
        self.client = app.test_client()

    def _process(self, company, answers):
        response = _post_package(
            self.client, "/api/process", self.package, ceg=company, valaszok=json.dumps(answers),
        )
        self.assertEqual(response.status_code, 200, response.get_json())
        return response.get_json()

    def test_package_lists_three_samples_with_references(self):
        response = _post_package(self.client, "/api/companies", self.package)
        self.assertEqual(response.status_code, 200, response.get_json())
        companies = response.get_json()["companies"]
        self.assertEqual([company["id"] for company in companies], ["01", "02", "03"])
        self.assertTrue(all(company["year"] == 2025 and company["has_reference"] for company in companies))

    def test_owner_answers_are_not_imported_or_reused(self):
        answered = self._process("01", MANUAL_ANSWERS["01"])
        self.assertTrue(answered["validation"]["complete"], answered["validation"])
        self.assertIs(answered["document"]["ertekek"]["P03"], True)

        with patch("app.compute_invoice_metrics", side_effect=AssertionError("Az azonos csomagot újraszámolta.")):
            payload = self._process("01", {})
        self.assertTrue(payload["validation"]["valid"], payload)
        self.assertFalse(payload["validation"]["complete"])
        self.assertCountEqual(payload["validation"]["missing"], MANUAL_ANSWERS["01"])
        self.assertEqual(payload["verification"]["matching"], 45)
        for missing in MANUAL_ANSWERS["01"]:
            self.assertNotIn(missing, payload["document"]["ertekek"])
            self.assertNotIn(missing, payload["document"]["forrasok"])

    def test_all_samples_match_after_human_answers(self):
        for company, answers in MANUAL_ANSWERS.items():
            with self.subTest(company=company):
                payload = self._process(company, answers)
                document = payload["document"]
                self.assertEqual(document["formatum"], "MKIK-ESG-2026")
                self.assertEqual(document["ceg"], company)
                self.assertTrue(payload["validation"]["complete"], (payload["validation"], payload["warnings"]))
                self.assertEqual(payload["verification"]["matching"], 54, payload["verification"])
                self.assertEqual(payload["verification"]["points"], 30.0)
                self.assertEqual(set(document["ertekek"]), set(document["forrasok"]))
                self.assertTrue(all(source.strip() for source in document["forrasok"].values()))
                for field in answers:
                    self.assertIn("Ügyvezetői válasz a felületen", document["forrasok"][field])


if __name__ == "__main__":
    unittest.main()
