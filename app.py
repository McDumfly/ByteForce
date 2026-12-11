import json
from hashlib import file_digest
from io import BytesIO
from pathlib import PurePosixPath
from secrets import token_bytes
from time import monotonic
from zipfile import BadZipFile, ZipFile

from flask import Flask, request, send_file
from itsdangerous import BadSignature, URLSafeSerializer

from esg.bundle import Bundle, BundleError
from esg.formatum import (
    ANOMALIES, FACTORS, FIELDS, FIELD_BY_ID, FORMAT, QUESTIONS,
    compare_reference, validate_document, value_has_type,
)
from esg.invoices import compute_invoice_metrics
from esg.pdf_reports import render_questionnaire, render_vsme
from esg.report_data import has_current_year_conviction, questionnaire_status, report_model, reporting_metadata
from esg.workbooks import compute_workbook_metrics


app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=32 * 1024 * 1024)
app.json.ensure_ascii = False
_last_calculation = None
_export_signer = URLSafeSerializer(token_bytes(32), salt="esg-pdf-export")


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
        if code == "K20":
            if not value_has_type(value, "logikai"):
                raise BundleError("K20: válassz igen vagy nem választ.")
            continue
        if code not in QUESTIONS:
            raise BundleError(f"{code}: ehhez a mezőhöz nem tartozik hiánypótló kérdés.")
        if not value_has_type(value, FIELD_BY_ID[code]["type"]):
            raise BundleError(f"{code}: a válasz típusa érvénytelen.")
        if type(value) is int and value < 0:
            raise BundleError(f"{code}: pozitív számot vagy nullát adj meg.")
    if values.get("K20") is False and has_current_year_conviction(values):
        raise BundleError("K20: a hároméves válasz igen, mert a tárgyévben elítélés vagy bírság szerepel.")
    return values


def _calculate(key, documents, metadata):
    global _last_calculation
    cached = _last_calculation
    if cached is not None:
        cached_key, created, parts = cached
        if cached_key == key and monotonic() - created < 180:
            return parts
    parts = (
        compute_invoice_metrics(documents, metadata, FACTORS),
        compute_workbook_metrics(documents, metadata),
    )
    if sum(len(part["ertekek"]) for part in parts) == len(FIELDS) - len(QUESTIONS):
        # A hiánypótláskor újra felhasznált mutatók. A nyers fájlok és a kézi válaszok kimaradnak.
        _last_calculation = (key, monotonic(), parts)
    return parts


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
    answer_k20 = answers.pop("K20", None)
    fingerprint = file_digest(upload.stream, "sha256").digest()
    upload.stream.seek(0)
    with ZipFile(upload.stream) as archive:
        bundle = Bundle(archive)
        metadata, documents = bundle.read_company(code)
        company = bundle.company_details(code)
        reference = bundle.read_reference(code)

    parts = _calculate((fingerprint, code), documents, metadata)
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
    validation = validate_document(document)
    questionnaire = questionnaire_status(values, answer_k20)
    export_token = None
    if validation["complete"]:
        export_token = _export_signer.dumps({
            "company": company, "metadata": reporting_metadata(metadata),
            "document": document, "k20": questionnaire["answer"],
        })
    return {
        "document": document, "company": company, "fields": FIELDS,
        "warnings": list(dict.fromkeys(warnings)), "anomaly_labels": ANOMALIES,
        "validation": validation,
        "verification": compare_reference(document, reference) if reference is not None else None,
        "exports": {"token": export_token, "questionnaire": questionnaire},
    }


@app.post("/api/export/<any(vsme,questionnaire):kind>")
def export_pdf(kind):
    payload = request.get_json(silent=True)
    token = payload.get("token") if isinstance(payload, dict) else None
    if not isinstance(token, str) or not token:
        raise BundleError("A PDF-hez előbb dolgozd fel az adatcsomagot és töltsd ki a hiányzó mezőket.")
    try:
        snapshot = _export_signer.loads(token)
    except BadSignature:
        raise BundleError("A PDF-hez tartozó adatok már nem érhetők el. Dolgozd fel újra az adatcsomagot.") from None
    if kind == "questionnaire" and snapshot["k20"] is None:
        raise BundleError("Az ESG-kérdőívhez add meg a korrupcióra és vesztegetésre vonatkozó hároméves választ (K20).")

    model = report_model(snapshot)
    renderer, prefix = (render_vsme, "VSME") if kind == "vsme" else (render_questionnaire, "ESG-kerdoiv")
    filename = f"{prefix}-{snapshot['document']['ceg']}.pdf"
    return send_file(BytesIO(renderer(model)), mimetype="application/pdf", as_attachment=True,
                     download_name=filename)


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
