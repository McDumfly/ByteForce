import json
from pathlib import PurePosixPath
from zipfile import BadZipFile, ZipFile

from flask import Flask, request

from esg.bundle import Bundle, BundleError
from esg.formatum import (
    ANOMALIES, FACTORS, FIELDS, FIELD_BY_ID, FORMAT, QUESTIONS,
    compare_reference, fill_questionnaire, validate_document, value_has_type,
)
from esg.invoices import compute_invoice_metrics
from esg.workbooks import compute_workbook_metrics


app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=32 * 1024 * 1024)
app.json.ensure_ascii = False


def _upload():
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        raise BundleError("Válaszd ki a versenyzői ZIP-csomagot.")
    return upload


def _read_answers():
    try:
        values = json.loads(request.form.get("valaszok", "{}"))
    except json.JSONDecodeError:
        raise BundleError("A megadott válaszok formátuma érvénytelen.") from None
    if not isinstance(values, dict):
        raise BundleError("A megadott válaszok formátuma érvénytelen.")
    for code, value in values.items():
        if code not in QUESTIONS:
            raise BundleError(f"{code}: ehhez a mezőhöz nem tartozik hiánypótló kérdés.")
        if not value_has_type(value, FIELD_BY_ID[code]["type"]):
            raise BundleError(f"{code}: a válasz típusa érvénytelen.")
        if type(value) is int and value < 0:
            raise BundleError(f"{code}: pozitív számot vagy nullát adj meg.")
    return values


@app.get("/")
def dashboard():
    return app.send_static_file("index.html")


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/companies")
def companies():
    upload = _upload()
    with ZipFile(upload.stream) as archive:
        bundle = Bundle(archive)
        details = [bundle.company_details(code) for code in sorted(bundle.companies)]
    filename = PurePosixPath(upload.filename.replace("\\", "/")).name
    return {"companies": details, "filename": filename}


@app.post("/api/process")
def process():
    upload = _upload()
    code = request.form.get("ceg", "")
    answers = _read_answers()
    with ZipFile(upload.stream) as archive:
        bundle = Bundle(archive)
        metadata, documents = bundle.read_company(code)
        company = bundle.company_details(code)
        parts = (
            compute_invoice_metrics(documents, metadata, FACTORS),
            compute_workbook_metrics(documents, metadata),
        )
        reference = bundle.read_reference(code)

    values = {}
    sources = {}
    anomalies = []
    warnings = []
    for part in parts:
        values.update(part["ertekek"])
        sources.update(part["forrasok"])
        anomalies.extend(part["anomaliak"])
        warnings.extend(part["figyelmeztetesek"])

    values.update(answers)
    sources.update({code: f"Ügyvezetői válasz a felületen: {QUESTIONS[code]}" for code in answers})
    document = {
        "formatum": FORMAT, "ceg": code, "ertekek": values,
        "anomaliak": list(dict.fromkeys(anomalies)), "forrasok": sources,
    }
    return {
        "document": document, "company": company, "fields": FIELDS,
        "warnings": list(dict.fromkeys(warnings)), "anomaly_labels": ANOMALIES,
        "questionnaire": fill_questionnaire(values),
        "validation": validate_document(document),
        "verification": compare_reference(document, reference) if reference is not None else None,
    }


@app.errorhandler(BundleError)
def invalid_bundle(error):
    return {"error": str(error)}, 422


@app.errorhandler(BadZipFile)
def invalid_zip(_error):
    return {"error": "A kiválasztott ZIP nem olvasható vagy sérült."}, 422


@app.errorhandler(413)
def oversized_upload(_error):
    return {"error": "A teljes feltöltés legfeljebb 32 MB lehet."}, 413


@app.after_request
def local_content(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; connect-src 'self'; img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    )
    return response
