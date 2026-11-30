const statusLine = document.getElementById("health");

async function requestJson(path, options) {
  const response = await fetch(path, { ...options, signal: AbortSignal.timeout(10000) });
  if (!response.ok) throw new Error(`Request failed (HTTP ${response.status}).`);
  return response.json();
}

requestJson("/health").then((health) => {
  const model = health.delay_model_loaded ? "Delay model loaded" : "Delay model unavailable";
  statusLine.textContent = `${model} · ${health.knowledge_base_chunks} knowledge sections`;
}).catch(() => {
  statusLine.textContent = "Service status unavailable.";
});

for (const form of document.querySelectorAll("form[data-endpoint]")) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const result = form.querySelector("pre");
    const button = form.querySelector("button");
    const payload = Object.fromEntries(new FormData(form));
    for (const field of form.querySelectorAll('input[type="number"]')) {
      payload[field.name] = field.valueAsNumber;
    }
    button.disabled = true;
    result.textContent = "Working…";
    try {
      const data = await requestJson(form.dataset.endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      result.textContent = JSON.stringify(data, null, 2);
    } catch (error) {
      result.textContent = error.name === "TimeoutError" ? "The request timed out." : error.message;
    } finally {
      button.disabled = false;
    }
  });
}

const access = document.getElementById("shipment-access");
const token = document.getElementById("shipment-token");
const shipmentTools = document.getElementById("shipment-tools");
const shipmentSelect = document.getElementById("shipment-select");
const exceptionList = document.getElementById("shipment-exceptions");
const feedback = document.getElementById("shipment-feedback");
const report = document.getElementById("report-exception");
let staff;

function staffRequest(path, body, write = false) {
  return requestJson(path, {
    method: write ? "POST" : "GET",
    headers: { Authorization: `Bearer ${token.value}`, "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

async function staffAction(control, task) {
  if (token.disabled) return;
  token.disabled = true;
  shipmentSelect.disabled = true;
  control.disabled = true;
  feedback.textContent = "Working…";
  try {
    feedback.textContent = (await task()) ?? "";
  } catch (error) {
    feedback.textContent = error.message;
  } finally {
    control.disabled = false;
    shipmentSelect.disabled = false;
    token.disabled = false;
  }
}

async function showExceptions() {
  exceptionList.replaceChildren();
  const path = `/shipments/${encodeURIComponent(shipmentSelect.value)}/exceptions`;
  const exceptions = await staffRequest(path);
  if (!exceptions.length) {
    const item = document.createElement("li");
    item.textContent = "No exceptions recorded.";
    exceptionList.append(item);
  }
  for (const exception of exceptions) {
    const item = document.createElement("li");
    item.textContent = `${exception.exception_type.replaceAll("_", " ")} · ${exception.severity} · ${exception.status.replaceAll("_", " ")}. ${exception.description}`;
    if (exception.resolution_notes) item.append(` Resolution: ${exception.resolution_notes}`);
    if (staff.role === "manager" && (exception.status === "open" ||
        (exception.status === "in_review" && exception.assigned_reviewer === staff.actor))) {
      const button = document.createElement("button");
      const claim = exception.status === "open";
      button.textContent = claim ? "Claim for review" : "Resolve";
      button.addEventListener("click", () => {
        const notes = claim ? null : window.prompt("Resolution notes");
        if (!claim && !notes?.trim()) return;
        staffAction(button, async () => {
          await staffRequest(`${path}/${exception.id}/${claim ? "claim" : "resolve"}`,
            claim ? undefined : { notes }, true);
          await showExceptions();
        });
      });
      item.append(" ", button);
    }
    exceptionList.append(item);
  }
}

access.addEventListener("submit", (event) => {
  event.preventDefault();
  shipmentTools.hidden = true;
  staffAction(event.submitter, async () => {
    const shipments = await staffRequest("/shipments");
    if (!shipments.length) {
      return "No shipments are available for this account.";
    }
    staff = await staffRequest("/shipments/session");
    report.hidden = !["operator", "manager"].includes(staff.role);
    shipmentSelect.replaceChildren(...shipments.map(shipment => new Option(
      `${shipment.origin} → ${shipment.destination} · ${shipment.status} · ${shipment.id}`, shipment.id)));
    await showExceptions();
    shipmentTools.hidden = false;
  });
});
token.addEventListener("input", () => { shipmentTools.hidden = true; exceptionList.replaceChildren(); });
shipmentSelect.addEventListener("change", () => staffAction(shipmentSelect, showExceptions));
report.addEventListener("submit", (event) => {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(report));
  staffAction(event.submitter, async () => {
    await staffRequest(`/shipments/${encodeURIComponent(shipmentSelect.value)}/exceptions`, payload, true);
    report.reset();
    await showExceptions();
  });
});
