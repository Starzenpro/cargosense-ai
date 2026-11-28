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
