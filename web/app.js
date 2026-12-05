const form = document.querySelector("#design-form");
const switchList = document.querySelector("#switch-inputs");
const cameraList = document.querySelector("#camera-inputs");
const status = document.querySelector("#status");
const calculateButton = document.querySelector("#calculate");
const exportButton = document.querySelector("#export");
const sampleButton = document.querySelector("#load-example");
const report = document.querySelector("#report");
const staleNotice = document.querySelector("#stale-notice");

const levels = ["Detection", "Observation", "Recognition", "Identification"];
const idPattern = "[A-Za-z0-9][A-Za-z0-9_\\-]{0,31}";
const switchFields = [
  ["id", "Switch ID", { pattern: idPattern }],
  ["model", "Model"],
  ["poe_ports", "PoE ports", { min: 1, max: 512, step: 1 }],
  ["poe_budget_w", "PoE budget (W)", { min: 0.01, max: 100000 }],
  ["max_port_w", "Max per port (W)", { min: 0.01, max: 1000 }],
];
const cameraFields = [
  ["id", "Camera ID", { pattern: idPattern }],
  ["location", "Location"],
  ["model", "Model"],
  ["target", "Target DORI", { options: levels, optional: true }],
  ["width_px", "Stream width (px)", { min: 1, max: 32768, step: 1 }],
  ["height_px", "Stream height (px)", { min: 1, max: 32768, step: 1 }],
  ["hfov_deg", "Horizontal FOV (°)", { min: 0.1, max: 179 }],
  ["distance_m", "Target distance (m)", { min: 0.01, max: 10000 }],
  ["fps", "Frames per second", { min: 0.01, max: 240 }],
  ["bits_per_pixel_frame", "Bits per pixel per frame", { min: 0.001, max: 8 }],
  ["bitrate_mbps", "Bitrate override (Mbps)", { min: 0.001, max: 100000, optional: true }],
  ["poe_w", "PoE demand (W)", { min: 0.01, max: 1000 }],
  ["switch_id", "PoE switch", { options: [] }],
];
const formatNumber = new Intl.NumberFormat("en", { maximumFractionDigits: 2 });
const formatPrecise = new Intl.NumberFormat("en", { maximumFractionDigits: 4 });

let revision = 0;
let calculationNumber = 0;
let lastPayload = null;

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function setStatus(message = "", isError = false) {
  status.textContent = message;
  status.dataset.error = String(isError);
}

function invalidate() {
  revision += 1;
  lastPayload = null;
  exportButton.disabled = true;
  staleNotice.hidden = report.hidden;
  setStatus();
}

function fieldValue(entry, name) {
  return entry.querySelector(`[name="${name}"]`).value;
}

function fillOptions(select, values, emptyLabel, selected = select.value) {
  select.replaceChildren(new Option(emptyLabel, ""), ...values.map(value => new Option(value, value)));
  select.value = values.includes(selected) ? selected : "";
}

function switchIds() {
  return Array.from(switchList.children, entry => fieldValue(entry, "id")).filter(Boolean);
}

function refreshSwitchOptions(before, after) {
  const ids = switchIds();
  for (const select of cameraList.querySelectorAll('[name="switch_id"]')) {
    const selected = before && select.value.toLowerCase() === before.toLowerCase()
      ? after : select.value;
    fillOptions(select, ids, "Select a switch", selected);
  }
}

function makeField([name, label, config = {}], value) {
  const wrapper = node("label", label, "field");
  const control = node(config.options ? "select" : "input");
  control.name = name;
  control.required = !config.optional;

  if (config.options) {
    const values = name === "switch_id" ? switchIds() : config.options;
    const selected = values.find(entry => entry.toLowerCase() === value?.toLowerCase());
    fillOptions(control, values, name === "target" ? "No target" : "Select a switch", selected);
  } else if (config.min !== undefined) {
    control.type = "number";
    control.min = config.min;
    control.max = config.max;
    control.step = config.step ?? "any";
    control.value = value ?? "";
    if (name === "bitrate_mbps") control.placeholder = "Use estimate";
  } else {
    control.maxLength = config.pattern ? 32 : 100;
    if (config.pattern) control.pattern = config.pattern;
    control.value = value ?? "";
  }
  wrapper.append(control);
  return wrapper;
}

function addEntry(type, data, open = false) {
  const isCamera = type === "Camera";
  const list = isCamera ? cameraList : switchList;
  const fields = isCamera ? cameraFields : switchFields;
  const entry = node("details", undefined, "entry");
  const summary = node("summary");
  const body = node("div", undefined, "entry-body");
  const grid = node("div", undefined, "field-grid");
  const actions = node("div", undefined, "entry-actions");
  const remove = node("button", `Remove ${type.toLowerCase()}`, "button secondary remove");
  const updateTitle = () => {
    const id = fieldValue(entry, "id") || type;
    const description = fieldValue(entry, isCamera ? "location" : "model");
    summary.textContent = description ? `${id} · ${description}` : id;
  };

  for (const field of fields) grid.append(makeField(field, data[field[0]]));
  remove.type = "button";
  remove.addEventListener("click", () => {
    entry.remove();
    if (!isCamera) refreshSwitchOptions();
    invalidate();
    document.querySelector(isCamera ? "#add-camera" : "#add-switch").focus();
  });
  actions.append(remove);
  body.append(grid, actions);
  entry.append(summary, body);
  entry.open = open;
  entry.addEventListener("input", updateTitle);
  if (!isCamera) {
    const idInput = entry.querySelector('[name="id"]');
    let previous = idInput.value;
    idInput.addEventListener("change", () => {
      refreshSwitchOptions(previous, idInput.value);
      previous = idInput.value;
    });
  }
  updateTitle();
  list.append(entry);
  if (!isCamera) refreshSwitchOptions();
  if (open) entry.querySelector("input").focus();
}

function nextId(prefix, list) {
  const existing = new Set(Array.from(list.children, entry => fieldValue(entry, "id").toLowerCase()));
  let number = 1;
  let id = `${prefix}-01`;
  while (existing.has(id.toLowerCase())) {
    number += 1;
    id = `${prefix}-${String(number).padStart(2, "0")}`;
  }
  return id;
}

function readEntry(entry) {
  return Object.fromEntries(Array.from(entry.querySelectorAll("input, select"), control => {
    const value = control.type === "number" ? control.valueAsNumber : control.value.trim();
    return [control.name, control.value === "" ? null : value];
  }));
}

function readDesign() {
  return {
    name: form.elements.name.value.trim(),
    retention_days: form.elements.retention_days.valueAsNumber,
    recording_hours_per_day: form.elements.recording_hours_per_day.valueAsNumber,
    storage_margin_percent: form.elements.storage_margin_percent.valueAsNumber,
    switches: Array.from(switchList.children, readEntry),
    cameras: Array.from(cameraList.children, readEntry),
  };
}

async function request(path, payload) {
  const response = await fetch(path, payload ? {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  } : undefined);
  if (response.ok) return response;
  if (response.status !== 422) throw new Error(`Request failed (${response.status}). Try again.`);
  const { detail } = await response.json();
  const error = detail[0];
  const [, section, index, field] = error.loc;
  const pathLabel = typeof index === "number"
    ? `${section === "cameras" ? "Camera" : "Switch"} ${index + 1}${field ? ` · ${field.replaceAll("_", " ")}` : ""}: `
    : section ? `${section.replaceAll("_", " ")}: ` : "";
  throw new Error(pathLabel + error.msg.replace(/^Value error, /, ""));
}

function card(label, value, detail) {
  const item = node("div", undefined, "metric");
  item.append(node("p", label, "label"), node("strong", value), node("small", detail));
  return item;
}

function scheduleRow(row) {
  const tr = node("tr");
  const camera = node("td");
  camera.append(node("strong", row.camera.id), node("small", row.camera.location));
  const dori = node("td");
  dori.append(node("span", row.dori, `pill${row.dori === "Below detection" ? " warn" : ""}`));
  const target = node("td", row.camera.target ?? "—");
  if (row.meets_target !== null) {
    target.append(node("small", row.meets_target ? "Meets target" : "Below target"));
    if (!row.meets_target) target.className = "warn";
  }
  const bitrate = node("td", `${formatPrecise.format(row.bitrate_mbps)} Mbps`);
  bitrate.append(node("small", row.bitrate_source));
  tr.append(
    camera, node("td", `${formatNumber.format(row.scene_width_m)} m`),
    node("td", `${formatNumber.format(row.pixel_density_px_m)} px/m`),
    dori, target, bitrate, node("td", `${formatPrecise.format(row.storage_tb)} TB`),
  );
  return tr;
}

function budgetCard(row) {
  const { switch: sw, within_limits: passed } = row;
  const item = node("article", undefined, "budget-card");
  item.dataset.check = String(passed);
  const title = node("div", undefined, "budget-title");
  title.append(node("strong", sw.id), node("span", passed ? "Within limits" : "Review required", passed ? "pill good" : "pill warn"));
  const bar = node("progress");
  bar.max = sw.poe_budget_w;
  bar.value = Math.min(row.load_w, sw.poe_budget_w);
  bar.setAttribute("aria-label", `${sw.id} power budget used`);
  const values = node("div", undefined, "budget-values");
  values.append(
    node("span", `${formatNumber.format(row.load_w)} / ${formatNumber.format(sw.poe_budget_w)} W`),
    node("span", `${row.used_ports} / ${sw.poe_ports} PoE ports`),
  );
  item.append(title, node("p", sw.model), bar, values);
  if (row.cameras_over_port_limit.length) {
    item.append(node("p", `Over ${sw.max_port_w} W/port: ${row.cameras_over_port_limit.join(", ")}`));
  }
  return item;
}

function render(result, settings) {
  document.querySelector("#project-heading").textContent = result.name;
  document.querySelector("#project-details").textContent =
    `${settings.retention_days}-day retention · ${settings.recording_hours_per_day} h/day · IEC 62676-4:2014 DORI`;
  const targetsMet = result.cameras.filter(row => row.meets_target === true).length;
  const targetsSet = result.cameras.filter(row => row.meets_target !== null).length;
  document.querySelector("#metrics").replaceChildren(
    card("Cameras", String(result.cameras.length), targetsSet ? `${targetsMet} of ${targetsSet} DORI targets met` : "No DORI targets set"),
    card("Aggregate bitrate", `${formatNumber.format(result.total_bitrate_mbps)} Mbps`, "All recording streams"),
    card("Planned storage", `${formatNumber.format(result.planned_storage_tb)} TB`, `Includes ${settings.storage_margin_percent}% margin`),
    card("Camera PoE demand", `${formatNumber.format(result.total_poe_load_w)} W`, `Across ${result.switches.length} switches`),
  );
  document.querySelector("#schedule").replaceChildren(...result.cameras.map(scheduleRow));
  document.querySelector("#budgets").replaceChildren(...result.switches.map(budgetCard));
  report.hidden = false;
  staleNotice.hidden = true;
}

async function calculate() {
  const submittedCalculation = ++calculationNumber;
  const submittedRevision = revision;
  const payload = readDesign();
  calculateButton.disabled = true;
  setStatus("Calculating…");
  try {
    const result = await (await request("/api/calculate", payload)).json();
    if (submittedRevision !== revision || submittedCalculation !== calculationNumber) return;
    render(result, payload);
    lastPayload = payload;
    exportButton.disabled = false;
    setStatus("Report updated.");
  } catch (error) {
    if (submittedRevision === revision && submittedCalculation === calculationNumber) {
      setStatus(error.message, true);
    }
  } finally {
    if (submittedCalculation === calculationNumber) calculateButton.disabled = false;
  }
}

async function loadExample() {
  const requestedRevision = revision;
  sampleButton.disabled = true;
  try {
    const sample = await (await request("/api/example")).json();
    if (requestedRevision !== revision) return;
    invalidate();
    for (const name of ["name", "retention_days", "recording_hours_per_day", "storage_margin_percent"]) {
      form.elements[name].value = sample[name];
    }
    cameraList.replaceChildren();
    switchList.replaceChildren();
    for (const data of sample.switches) addEntry("Switch", data);
    for (const data of sample.cameras) addEntry("Camera", data);
    await calculate();
  } catch (error) {
    if (requestedRevision === revision) setStatus(error.message, true);
  } finally {
    sampleButton.disabled = false;
  }
}

form.addEventListener("input", invalidate);
form.addEventListener("invalid", event => {
  const entry = event.target.closest("details");
  if (entry) entry.open = true;
}, true);
form.addEventListener("submit", event => {
  event.preventDefault();
  if (!calculateButton.disabled) calculate();
});
sampleButton.addEventListener("click", loadExample);
document.querySelector("#add-switch").addEventListener("click", () => {
  invalidate();
  addEntry("Switch", {
    id: nextId("SW", switchList), poe_ports: 8, poe_budget_w: 90, max_port_w: 30,
  }, true);
});
document.querySelector("#add-camera").addEventListener("click", () => {
  invalidate();
  addEntry("Camera", {
    id: nextId("CAM", cameraList), width_px: 1920, height_px: 1080, hfov_deg: 90,
    fps: 15, bits_per_pixel_frame: 0.08, switch_id: switchIds()[0],
  }, true);
});
exportButton.addEventListener("click", async () => {
  const payload = lastPayload;
  if (!payload) return;
  exportButton.disabled = true;
  try {
    const response = await request("/api/export", payload);
    const blob = await response.blob();
    if (lastPayload !== payload) return;
    const url = URL.createObjectURL(blob);
    const link = node("a");
    link.href = url;
    link.download = "cctv-design.xlsx";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    setStatus("Excel workbook downloaded.");
  } catch (error) {
    if (lastPayload === payload) setStatus(error.message, true);
  } finally {
    if (lastPayload === payload) exportButton.disabled = false;
  }
});

loadExample();
