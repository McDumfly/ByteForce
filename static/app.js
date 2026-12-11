"use strict";

const elements = Object.fromEntries([
  "import-form", "pick-file", "archive-file", "file-name", "company-select",
  "process-button", "import-status", "import-error", "empty-state", "results",
  "report-period", "company-title", "export-button", "export-note", "metric-cards",
  "coverage-number", "coverage-progress", "validation-status", "verification-status",
  "validation-errors", "notices-count", "notices-content", "answers-panel",
  "answers-status", "answers-form", "answers-list", "answers-button", "field-search",
  "field-filter", "table-count", "metrics-body", "print-button", "questionnaire-status",
  "questionnaire-body", "print-report",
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

const areaLabels = {E: "Környezet", S: "Társadalom", G: "Irányítás"};

function formatValue(value, field) {
  if (typeof value === "boolean") return value ? "Igen" : "Nem";
  if (typeof value !== "number") return "—";

  const decimals = Number.isInteger(field.decimals) ? field.decimals : 0;
  return new Intl.NumberFormat("hu-HU", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

function displayValue(value, field) {
  const unit = typeof value === "number" ? unitFor(field) : "";
  return formatValue(value, field) + (unit ? " " + unit : "");
}

function showError(message) {
  elements["import-error"].textContent = message;
  elements["import-error"].hidden = !message;
}

function setBusy(message = "") {
  state.busy = Boolean(message);
  elements["import-status"].textContent = message;
  elements["import-status"].hidden = !message;
  elements["pick-file"].disabled = state.busy;
  elements["archive-file"].disabled = state.busy;

  const canChoose = Boolean(elements["company-select"].value);
  elements["company-select"].disabled = state.busy || !canChoose;
  elements["process-button"].disabled = state.busy || !canChoose;
  elements["results"].setAttribute("aria-busy", String(state.busy));

  for (const control of elements["answers-form"].elements) {
    control.disabled = state.busy;
  }

  updateExport();
}

async function submitFile(endpoint, fields = {}) {
  const body = new FormData();
  body.append("file", state.file);
  for (const [name, value] of Object.entries(fields)) body.append(name, value);

  let response;
  try {
    response = await fetch(endpoint, {method: "POST", body});
  } catch {
    throw new Error("A helyi alkalmazás nem érhető el. Ellenőrizze, hogy fut-e, majd próbálja újra.");
  }

  const payload = await response.json().catch(() => null);
  if (!response.ok || !payload) {
    const message = payload?.error ?? payload?.message ?? payload?.detail;
    throw new Error(typeof message === "string" ? message : "A feldolgozás nem sikerült. Próbálja újra.");
  }
  return payload;
}

function resetResult() {
  state.data = null;
  elements["results"].hidden = true;
  elements["empty-state"].hidden = false;
  elements["field-search"].value = "";
  elements["field-filter"].value = "all";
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
  renderQuestionnaire();
  renderTable();
  renderPrintReport();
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
  const {company, fields, document: report} = state.data;
  const questions = fields.filter((field) => field.question);
  const drafts = state.drafts.get(company.id) ?? {};
  const missing = questions.filter((field) => !hasValue(report.ertekek, field.id)).length;
  elements["answers-panel"].hidden = !questions.length;
  elements["answers-status"].textContent = missing
    ? missing + " adatponthoz kérünk vállalati választ."
    : "A kérdésekhez tartozó adatpontok ki vannak töltve.";
  elements["answers-list"].replaceChildren(...questions.map((field) => answerControl(field, drafts[field.id])));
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
  for (const input of elements["answers-list"].querySelectorAll("input, select")) {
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
  return invalidInput || Object.keys(draft).length !== Object.keys(applied).length
    || Object.entries(draft).some(([field, value]) => value !== applied[field]);
}

function updateExport() {
  const exportButton = elements["export-button"];
  const note = elements["export-note"];
  const {company, validation} = state.data ?? {};
  if (!validation) {
    exportButton.disabled = true;
    elements["print-button"].disabled = true;
    note.textContent = "";
    return;
  }

  const pending = hasPendingAnswers(company.id);
  elements["print-button"].disabled = state.busy || pending;
  exportButton.disabled = state.busy || pending || !validation.valid || !validation.complete;
  if (pending) {
    note.textContent = "Alkalmazza a megadott válaszokat.";
  } else if (!validation.valid) {
    note.textContent = "Ellenőrizze a formátumhibákat.";
  } else if (!validation.complete) {
    note.textContent = "A letöltéshez töltse ki a hiányzó mezőket.";
  } else {
    note.textContent = "";
  }
}

function searchable(text) {
  return text.toLocaleLowerCase("hu-HU").normalize("NFD").replace(/\p{Diacritic}/gu, "");
}

function renderTable() {
  if (!state.data) return;

  const {document: report, fields, verification} = state.data;
  const {ertekek: values, forrasok: sources} = report;
  const mismatches = new Set((verification?.mismatches ?? []).map(({id}) => id));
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
    let status = badge("Hiányzik", "warn");
    if (present) {
      status = mismatches.has(field.id)
        ? badge("Eltérés", "warn")
        : verification ? badge("Egyezik", "good") : badge("Kitöltve", "good");
    }
    return metricRow(field, values[field.id], sources?.[field.id], status);
  }));

  if (!visible.length) {
    const row = node("tr");
    const cell = node("td", "A szűréshez nem tartozik mező.", "empty-table");
    cell.colSpan = 4;
    row.append(cell);
    elements["metrics-body"].append(row);
  }
}

function metricRow(field, value, source, status) {
  const row = node("tr");
  const title = node("th");
  title.scope = "row";
  title.append(node("span", field.id, "metric-id"), document.createTextNode(field.label));

  const valueCell = node("td", displayValue(value, field), "metric-value");
  const statusCell = node("td");
  statusCell.append(status);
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

function hasAnswer(item) {
  return item.valasz !== null && item.valasz !== undefined;
}

function questionnaireRow(item, fields) {
  const row = node("tr");
  const title = node("th");
  title.scope = "row";
  title.append(node("span", item.id, "metric-id"), document.createTextNode(item.kerdes));
  if (item.megjegyzes) title.append(node("small", item.megjegyzes, "row-note"));

  let answer = "Válaszra vár";
  if (hasAnswer(item)) {
    const field = fields.find((candidate) => candidate.id === item.mezok[0]);
    answer = typeof item.valasz === "boolean"
      ? formatValue(item.valasz, field)
      : formatValue(item.valasz, field) + (item.mertekegyseg ? " " + item.mertekegyseg : "");
  }
  row.append(
    title,
    node("td", answer, hasAnswer(item) ? "metric-value" : "metric-value muted"),
    node("td", areaLabels[item.terulet] ?? item.terulet),
    node("td", item.mezok.join(", ") || "—"),
  );
  return row;
}

function renderQuestionnaire() {
  const {questionnaire = [], fields} = state.data;
  const open = questionnaire.filter((item) => !hasAnswer(item)).length;
  elements["questionnaire-status"].textContent = open
    ? open + " kérdés válaszra vár. A hiánypótlásban adhatja meg."
    : "Mind a " + questionnaire.length + " kérdés ki van töltve.";
  elements["questionnaire-body"].replaceChildren(...questionnaire.map((item) => questionnaireRow(item, fields)));
}

function printTable(headers, rows, className = "") {
  const table = node("table", "", className);
  const head = node("tr");
  head.append(...headers.map((header) => {
    const cell = node("th", header);
    cell.scope = "col";
    return cell;
  }));
  const thead = node("thead");
  thead.append(head);
  const tbody = node("tbody");
  tbody.append(...rows);
  table.append(thead, tbody);
  return table;
}

function printSection(title, ...children) {
  const section = node("section", "", "print-section");
  section.append(node("h2", title), ...children);
  return section;
}

function renderPrintReport() {
  const {
    company, document: report, fields, validation, warnings = [],
    anomaly_labels: labels = {}, questionnaire = [],
  } = state.data;
  const values = report.ertekek;

  const header = node("header", "", "print-header");
  const meta = [
    company.year ? "Tárgyév: " + company.year : "",
    "Cégazonosító: " + company.id,
    "Készült: " + new Date().toLocaleDateString("hu-HU"),
  ].filter(Boolean).join(" · ");
  header.append(node("p", "ESG Iránytű · VSME alapmodul jelentés", "report-period"), node("h1", company.name), node("p", meta));
  if (!validation.complete) {
    header.append(node("p", "Hiányos jelentés. Hiányzó adatpontok: " + validation.missing.join(", ") + ".", "print-warning"));
  }

  const summary = node("dl", "", "print-summary");
  for (const [id, title] of featuredFields) {
    const field = fields.find((item) => item.id === id);
    const entry = node("div");
    entry.append(node("dt", title), node("dd", field ? displayValue(values[id], field) : "—"));
    summary.append(entry);
  }

  const notices = report.anomaliak.map((code) => (labels[code] ?? anomalyLabels[code] ?? code) + " (" + code + ")");
  notices.push(...warnings);
  const noticeContent = notices.length
    ? listFeedback([...new Set(notices)])
    : node("p", "A feldolgozás során nem érkezett jelzés.");

  const dataRows = fields.map((field) => {
    const row = node("tr");
    const title = node("th");
    title.scope = "row";
    title.append(node("span", field.id, "metric-id"), document.createTextNode(field.label));
    const source = report.forrasok?.[field.id];
    row.append(
      title,
      node("td", hasValue(values, field.id) ? displayValue(values[field.id], field) : "Hiányzik", "metric-value"),
      node("td", source ? (Array.isArray(source) ? source.join("\n") : source) : "—", "source-text"),
    );
    return row;
  });

  elements["print-report"].replaceChildren(
    header,
    printSection("Összefoglaló", summary),
    printSection("Ellenőrzést igénylő jelzések", noticeContent),
    printSection("Beszállítói ESG-kérdőív", printTable(
      ["Kérdés", "Válasz", "Terület", "Forrásmező"],
      questionnaire.map((item) => questionnaireRow(item, fields)),
    )),
    printSection("Adatpontok forrással és képlettel", printTable(["Mező", "Érték", "Forrás és számítás"], dataRows, "data-table")),
    node("p", "MI-vel támogatott, helyben futó feldolgozás. A jelentés nem minősül szakértői tanácsadásnak; "
      + "a számokat a forrásdokumentumokkal együtt ellenőrizze.", "print-disclaimer"),
  );
}

function exportReport() {
  if (elements["export-button"].disabled || !state.data) return;

  const report = state.data.document;
  const blob = new Blob([JSON.stringify(report, null, 2) + "\n"], {
    type: "application/json;charset=utf-8",
  });
  const url = URL.createObjectURL(blob);
  const link = node("a");
  link.href = url;
  link.download = "MKIK-ESG-2026-" + report.ceg + ".json";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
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
elements["print-button"].addEventListener("click", () => {
  if (!state.data) return;
  renderPrintReport();
  window.print();
});
