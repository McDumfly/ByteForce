"use strict";

const elements = Object.fromEntries([
  "import-form", "pick-file", "archive-file", "file-name", "company-select",
  "process-button", "import-status", "import-error", "empty-state", "results",
  "report-period", "company-title", "export-button", "export-vsme", "export-questionnaire",
  "export-note", "export-status", "export-error", "metric-cards",
  "coverage-number", "coverage-progress", "validation-status", "verification-status",
  "validation-errors", "notices-count", "notices-content", "answers-panel",
  "answers-status", "answers-form", "answers-list", "answers-button", "questionnaire-answer",
  "questionnaire-control", "field-search",
  "field-filter", "table-count", "metrics-body",
].map((id) => [id, document.getElementById(id)]));

const state = {
  file: null,
  data: null,
  busy: false,
  drafts: new Map(),
  appliedAnswers: new Map(),
};

const featuredFields = [
  ["E08", "Teljes energiafelhasználás"],
  ["G03", "Összes Scope 1 és 2 kibocsátás"],
  ["V01", "Vízkivétel"],
  ["M01", "Év végi létszám"],
];

const pdfExports = {
  vsme: {button: "export-vsme", filename: "VSME"},
  questionnaire: {button: "export-questionnaire", filename: "ESG-kerdoiv"},
};

const anomalyLabels = {
  HIANYZO_SZAMLA: "Hiányzó számla",
  HELYESBITO_SZAMLA: "Helyesbítő számla",
  IDOSZAK_ATNYULIK: "Tárgyéven átnyúló számlázási időszak",
  KIUGRO_ERTEK: "Kiugró érték",
  SZKENNELT_DOKUMENTUM: "Szkennelt dokumentum",
  NEM_UZEMANYAG_TETEL: "Kizárt, nem üzemanyag jellegű tétel",
  FLOTTA_VALTOZAS: "Év közbeni flottaváltozás",
  MERTEKEGYSEG_MJ: "MJ-ban elszámolt földgáz",
  MERTEKEGYSEG_GJ: "GJ-ban elszámolt távhő",
  MERTEKEGYSEG_TONNA: "Tonnában megadott hulladék",
  MERTEKEGYSEG_DARAB_KG: "Darabról kilogrammra átváltott PB-palack",
  MINIMALBER_ALATT: "Minimálbér alatti alapbér",
};

function node(tagName, text = "", className = "") {
  const element = document.createElement(tagName);
  if (text) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function badge(text, variant = "") {
  return node("span", text, variant ? "badge badge-" + variant : "badge");
}

function hasValue(values, id) {
  return Object.hasOwn(values, id) && values[id] !== null && values[id] !== undefined;
}

function unitFor(field) {
  return ["", "-", "–", "—", null, undefined].includes(field.unit) ? "" : field.unit;
}

function formatValue(value, field) {
  if (typeof value === "boolean") return value ? "Igen" : "Nem";
  if (typeof value !== "number") return "—";

  const decimals = Number.isInteger(field.decimals) ? field.decimals : 0;
  return new Intl.NumberFormat("hu-HU", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

function showError(message, target = elements["import-error"]) {
  target.textContent = message;
  target.hidden = !message;
}

function setBusy(message = "", status = elements["import-status"]) {
  state.busy = Boolean(message);
  for (const element of [elements["import-status"], elements["export-status"]]) {
    element.textContent = element === status ? message : "";
    element.hidden = !element.textContent;
  }
  elements["pick-file"].disabled = state.busy;
  elements["archive-file"].disabled = state.busy;

  const canChoose = Boolean(elements["company-select"].value);
  elements["company-select"].disabled = state.busy || !canChoose;
  elements["process-button"].disabled = state.busy || !canChoose;
  elements["results"].setAttribute("aria-busy", String(state.busy && status !== elements["export-status"]));

  for (const control of elements["answers-form"].elements) {
    control.disabled = state.busy;
  }

  updateExport();
}

async function post(endpoint, body, headers) {
  try {
    return await fetch(endpoint, {method: "POST", body, headers});
  } catch {
    throw new Error("A helyi alkalmazás nem érhető el. Ellenőrizze, hogy fut-e, majd próbálja újra.");
  }
}

function responseError(payload, fallback) {
  const message = payload?.error ?? payload?.message ?? payload?.detail;
  return new Error(typeof message === "string" ? message : fallback);
}

async function submitFile(endpoint, fields = {}) {
  const body = new FormData();
  body.append("file", state.file);
  for (const [name, value] of Object.entries(fields)) body.append(name, value);

  const response = await post(endpoint, body);
  const payload = await response.json().catch(() => null);
  if (!response.ok || !payload) {
    throw responseError(payload, "A feldolgozás nem sikerült. Próbálja újra.");
  }
  return payload;
}

function resetResult() {
  state.data = null;
  elements["results"].hidden = true;
  elements["empty-state"].hidden = false;
  elements["field-search"].value = "";
  elements["field-filter"].value = "all";
  showError("", elements["export-error"]);
  updateExport();
}

async function loadArchive(file) {
  state.file = file;
  state.drafts.clear();
  state.appliedAnswers.clear();
  resetResult();
  elements["file-name"].textContent = file.name;
  elements["file-name"].title = file.name;
  elements["company-select"].replaceChildren(new Option("Vállalatok keresése…", ""));
  showError("");
  setBusy("A csomag ellenőrzése…");

  let ready = false;
  try {
    const {companies} = await submitFile("/api/companies");
    if (!companies?.length) throw new Error("A csomagban nincs feldolgozható vállalat.");

    const options = companies.map((company) => new Option(company.name, company.id));
    elements["company-select"].replaceChildren(...options);
    ready = true;
  } catch (error) {
    elements["company-select"].replaceChildren(new Option("Válasszon adatcsomagot", ""));
    showError(error.message);
  } finally {
    setBusy();
  }

  if (ready) await processCompany();
}

async function processCompany() {
  const companySelect = elements["company-select"];
  const companyId = companySelect.value;
  if (state.busy || !state.file || !companyId) return;

  if (state.data?.company.id !== companyId) resetResult();
  const answers = {...state.drafts.get(companyId)};
  const companyName = companySelect.selectedOptions[0].textContent;
  showError("");
  showError("", elements["export-error"]);
  setBusy(companyName + " feldolgozása…");

  try {
    state.data = await submitFile("/api/process", {
      ceg: companyId,
      valaszok: JSON.stringify(answers),
    });
    state.appliedAnswers.set(companyId, answers);
    renderResult();
  } catch (error) {
    showError(error.message);
  } finally {
    setBusy();
  }
}

function renderResult() {
  const {company, document: report, fields} = state.data;
  const period = company.year ? company.year + " · " : "";
  elements["report-period"].textContent = period + "Cégazonosító " + company.id;
  elements["company-title"].textContent = company.name;
  elements["metric-cards"].replaceChildren(...featuredFields.map(([id, title]) => {
    const field = fields.find((item) => item.id === id);
    const card = node("article", "", "metric-card");
    card.append(node("h3", title));
    const value = node("p", field ? formatValue(report.ertekek[id], field) : "—");
    if (field && hasValue(report.ertekek, id) && unitFor(field)) {
      value.append(node("span", unitFor(field), "metric-unit"));
    }
    card.append(value);
    return card;
  }));
  renderValidation();
  renderNotices();
  renderAnswers();
  renderTable();
  elements["empty-state"].hidden = true;
  elements["results"].hidden = false;
}

function renderValidation() {
  const {document: report, fields, validation, verification} = state.data;
  const total = fields.length;
  const known = fields.filter((field) => hasValue(report.ertekek, field.id)).length;
  elements["coverage-number"].textContent = known + " / " + total;
  elements["coverage-progress"].max = total || 1;
  elements["coverage-progress"].value = known;

  const schemaBadge = !validation.valid
    ? badge("Hiba", "error")
    : validation.complete ? badge("Ellenőrzött", "good") : badge("Hiányos", "warn");
  elements["validation-status"].replaceChildren(schemaBadge);
  const errors = validation.errors ?? [];
  elements["validation-errors"].replaceChildren(...errors.map((error) => node("li", error)));
  elements["validation-errors"].hidden = !errors.length;

  if (!verification) {
    elements["verification-status"].textContent = "Nincs referencia";
    return;
  }

  const matched = verification.matching + " / " + verification.total + " egyezik";
  const points = typeof verification.points === "number"
    ? " · " + new Intl.NumberFormat("hu-HU", {maximumFractionDigits: 2}).format(verification.points) + " / 30 pont"
    : "";
  elements["verification-status"].textContent = matched + points;
}

function listFeedback(items) {
  const list = node("ul", "", "feedback-list");
  list.append(...items.map((item) => node("li", item)));
  return list;
}

function renderNotices() {
  const {document: report, warnings = [], anomaly_labels: labels = {}} = state.data;
  const anomalyMessages = report.anomaliak.map((code) => {
    const label = labels[code] ?? anomalyLabels[code];
    return label ? label + " (" + code + ")" : code;
  });
  const notices = [...new Set([...anomalyMessages, ...warnings])];

  elements["notices-count"].textContent = String(notices.length);
  const content = elements["notices-content"];
  if (!notices.length) {
    content.replaceChildren(node("p", "A feldolgozás során nem érkezett jelzés."));
    return;
  }

  content.replaceChildren(listFeedback(notices.slice(0, 4)));
  if (notices.length > 4) {
    const more = node("details", "", "more-notices");
    more.append(node("summary", "További jelzések (" + (notices.length - 4) + ")"));
    more.append(listFeedback(notices.slice(4)));
    content.append(more);
  }
}

function renderAnswers() {
  const {company, fields, document: report, exports} = state.data;
  const questions = fields.filter((field) => field.question);
  const drafts = state.drafts.get(company.id) ?? {};
  const extraQuestion = exports?.questionnaire?.question;
  const missing = questions.filter((field) => !hasValue(report.ertekek, field.id)).length;
  elements["answers-panel"].hidden = !questions.length && !extraQuestion;
  elements["answers-status"].textContent = missing
    ? missing + " adatponthoz kérünk vállalati választ."
    : "A kérdésekhez tartozó adatpontok ki vannak töltve.";
  elements["answers-list"].replaceChildren(...questions.map((field) => answerControl(field, drafts[field.id])));
  elements["questionnaire-answer"].hidden = !extraQuestion;
  const questionnaireControl = elements["questionnaire-control"];
  questionnaireControl.replaceChildren();
  if (extraQuestion) {
    const field = {id: "K20", question: extraQuestion, type: "logikai"};
    questionnaireControl.append(answerControl(field, drafts.K20));
  }
}

function answerControl(field, answer) {
  const wrapper = node("div", "", "answer-control");
  const label = node("label", field.question + " (" + field.id + ")");
  label.htmlFor = "answer-" + field.id;
  const input = node(field.type === "logikai" ? "select" : "input");
  input.name = field.id;
  input.id = label.htmlFor;
  input.dataset.type = field.type;

  if (field.type === "logikai") {
    input.add(new Option("Nincs megadva", ""));
    input.add(new Option("Igen", "true"));
    input.add(new Option("Nem", "false"));
  } else {
    input.type = "number";
    input.step = field.type === "egesz" ? "1" : "any";
    input.min = "0";
    input.placeholder = unitFor(field) || "Adja meg az értéket";
  }
  input.value = answer === undefined ? "" : String(answer);

  wrapper.append(label, input);
  return wrapper;
}

function getDraftAnswers() {
  const answers = {};
  for (const input of elements["answers-form"].querySelectorAll("input, select")) {
    if (input.value === "" || !input.validity.valid) continue;
    answers[input.name] = input.dataset.type === "logikai"
      ? input.value === "true"
      : input.valueAsNumber;
  }
  return answers;
}

function updateDraft() {
  if (!state.data) return;
  state.drafts.set(state.data.company.id, getDraftAnswers());
  updateExport();
}

function hasPendingAnswers(companyId) {
  const draft = state.drafts.get(companyId) ?? {};
  const applied = state.appliedAnswers.get(companyId) ?? {};
  const invalidInput = [...elements["answers-list"].querySelectorAll("input")].some((input) => !input.validity.valid);
  const fields = new Set([...Object.keys(draft), ...Object.keys(applied)]);
  fields.delete("K20");
  return invalidInput || [...fields].some((field) => draft[field] !== applied[field]);
}

function updateExport() {
  const exportButton = elements["export-button"];
  const vsmeButton = elements["export-vsme"];
  const questionnaireButton = elements["export-questionnaire"];
  const note = elements["export-note"];
  const {company, validation, exports} = state.data ?? {};
  note.replaceChildren();
  if (!validation) {
    exportButton.disabled = true;
    vsmeButton.disabled = true;
    questionnaireButton.disabled = true;
    note.hidden = true;
    return;
  }

  const pending = hasPendingAnswers(company.id);
  const questionnaire = exports?.questionnaire;
  const questionnairePending = questionnaire?.question
    && state.drafts.get(company.id)?.K20 !== state.appliedAnswers.get(company.id)?.K20;
  const canExport = !state.busy && !pending && validation.valid && validation.complete;
  exportButton.disabled = !canExport;
  vsmeButton.disabled = !canExport || !exports?.token;
  questionnaireButton.disabled = vsmeButton.disabled || questionnairePending || !questionnaire?.complete;
  if (pending) {
    note.textContent = "Alkalmazza a megadott válaszokat.";
  } else if (!validation.valid) {
    note.textContent = "Ellenőrizze a formátumhibákat.";
  } else if (!validation.complete) {
    note.textContent = "A letöltéshez töltse ki a hiányzó mezőket.";
  } else if (questionnairePending) {
    note.textContent = "Alkalmazza a kérdőívhez megadott választ.";
  } else if (questionnaire?.question && !questionnaire.complete) {
    const link = node("a", "hároméves kérdésre");
    link.href = "#answer-K20";
    note.append("Az ESG-kérdőívhez válaszoljon a ", link, ".");
  }
  note.hidden = !note.hasChildNodes();
}

function searchable(text) {
  return text.toLocaleLowerCase("hu-HU").normalize("NFD").replace(/\p{Diacritic}/gu, "");
}

function renderTable() {
  if (!state.data) return;

  const {document: report, fields, verification} = state.data;
  const {ertekek: values, forrasok: sources} = report;
  const mismatches = new Map((verification?.mismatches ?? []).map((item) => [item.id, item]));
  const query = searchable(elements["field-search"].value.trim());
  const filter = elements["field-filter"].value;
  const visible = fields.filter((field) => {
    const present = hasValue(values, field.id);
    if (filter === "available" && !present) return false;
    if (filter === "missing" && present) return false;
    if (filter === "mismatch" && (!present || !mismatches.has(field.id))) return false;
    return query === "" || searchable(field.id + " " + field.label).includes(query);
  });

  elements["table-count"].textContent = visible.length + " / " + fields.length + " mező";
  elements["metrics-body"].replaceChildren(...visible.map((field) => {
    const present = hasValue(values, field.id);
    const mismatch = present ? mismatches.get(field.id) : undefined;
    let status = badge("Hiányzik", "warn");
    if (mismatch) {
      status = mismatch.comparable === false ? badge("Nem összevethető") : badge("Eltérés", "warn");
    } else if (present) {
      status = verification ? badge("Egyezik", "good") : badge("Kitöltve", "good");
    }
    return metricRow(field, values[field.id], sources?.[field.id], status, mismatch);
  }));

  if (!visible.length) {
    const row = node("tr");
    const cell = node("td", "A szűréshez nem tartozik mező.", "empty-table");
    cell.colSpan = 4;
    row.append(cell);
    elements["metrics-body"].append(row);
  }
}

function displayValue(value, field) {
  const unit = typeof value === "number" ? unitFor(field) : "";
  return formatValue(value, field) + (unit ? " " + unit : "");
}

function referenceComparison(field, value, mismatch) {
  const box = node("div", "", "reference-compare");
  if (mismatch.comparable === false) {
    box.append(node("span", "A mintában nincs érvényes érték, ezért ez a mező nem vethető össze. Ellenőrizze a versenycsomag referenciafájlját."));
    return box;
  }
  box.append(node("span", "Minta: " + displayValue(mismatch.expected, field)));
  if (typeof value === "number" && typeof mismatch.expected === "number") {
    const difference = value - mismatch.expected;
    const sign = difference > 0 ? "+" : "";
    box.append(node("span", "Különbség: " + sign + displayValue(difference, field)));
  }
  return box;
}

function mismatchHint(field) {
  const hint = node("p", "", "mismatch-hint");
  if (field.question) {
    const link = node("a", "Javítsa a hiánypótlásban");
    link.href = "#answer-" + field.id;
    hint.append("Vállalati válaszból származik. ", link, ", majd alkalmazza a válaszokat.");
  } else {
    hint.textContent = "Ellenőrizze a forrásdokumentumot és a számítást.";
  }
  return hint;
}

function metricRow(field, value, source, status, mismatch) {
  const row = node("tr");
  const title = node("th");
  title.scope = "row";
  title.append(node("span", field.id, "metric-id"), document.createTextNode(field.label));

  const valueCell = node("td", displayValue(value, field), "metric-value");
  const statusCell = node("td");
  statusCell.append(status);
  if (mismatch) {
    valueCell.append(referenceComparison(field, value, mismatch));
    if (mismatch.comparable !== false) statusCell.append(mismatchHint(field));
  }
  const sourceCell = node("td");
  if (source) {
    const details = node("details");
    details.append(node("summary", "Forrás és képlet", "source-summary"));
    details.append(node("p", Array.isArray(source) ? source.join("\n") : source, "source-text"));
    sourceCell.append(details);
  } else {
    sourceCell.append(node("span", "—", "muted"));
  }
  row.append(title, valueCell, statusCell, sourceCell);
  return row;
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = node("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function exportReport() {
  if (elements["export-button"].disabled || !state.data) return;

  const report = state.data.document;
  const blob = new Blob([JSON.stringify(report, null, 2) + "\n"], {
    type: "application/json;charset=utf-8",
  });
  downloadBlob(blob, "MKIK-ESG-2026-" + report.ceg + ".json");
}

async function downloadPdf(kind) {
  const {button, filename} = pdfExports[kind];
  if (elements[button].disabled || !state.data?.exports?.token) return;

  const {company, exports} = state.data;
  const fallback = "A PDF letöltése nem sikerült. Próbálja újra.";
  showError("", elements["export-error"]);
  setBusy("PDF készítése…", elements["export-status"]);
  try {
    const response = await post("/api/export/" + kind, JSON.stringify({token: exports.token}), {
      "Content-Type": "application/json",
    });
    if (!response.ok) {
      const payload = await response.json().catch(() => null);
      throw responseError(payload, fallback);
    }
    const blob = await response.blob();
    if (blob.type !== "application/pdf" || !blob.size) throw new Error(fallback);
    downloadBlob(blob, filename + "-" + company.id + ".pdf");
  } catch (error) {
    showError(error.message, elements["export-error"]);
  } finally {
    setBusy();
  }
}

elements["pick-file"].addEventListener("click", () => elements["archive-file"].click());
elements["archive-file"].addEventListener("change", (event) => {
  const [file] = event.target.files;
  event.target.value = "";
  if (file) void loadArchive(file);
});
elements["import-form"].addEventListener("submit", (event) => {
  event.preventDefault();
  void processCompany();
});
elements["company-select"].addEventListener("change", () => void processCompany());
elements["answers-form"].addEventListener("input", updateDraft);
elements["answers-form"].addEventListener("submit", (event) => {
  event.preventDefault();
  updateDraft();
  void processCompany();
});
elements["field-search"].addEventListener("input", renderTable);
elements["field-filter"].addEventListener("change", renderTable);
elements["export-button"].addEventListener("click", exportReport);
for (const [kind, {button}] of Object.entries(pdfExports)) {
  elements[button].addEventListener("click", () => void downloadPdf(kind));
}
