const statusEl = document.getElementById("status");
const resultsEl = document.getElementById("results");
const runBtn = document.getElementById("runBtn");
const apiBaseEl = document.getElementById("apiBase");

function setStatus(html) {
  statusEl.innerHTML = html;
}

runBtn.addEventListener("click", async () => {
  const inputPath = document.getElementById("inputPath").value.trim();
  const outputRoot = document.getElementById("outputRoot").value.trim();
  const apiBase = apiBaseEl.value.trim();

  runBtn.disabled = true;
  resultsEl.textContent = "";

  // Elapsed timer
  const start = Date.now();
  const timer = setInterval(() => {
    const elapsed = ((Date.now() - start) / 1000).toFixed(1);
    setStatus(`<span class="spinner"></span>Running pipeline… ${elapsed}s elapsed`);
  }, 100);

  setStatus(`<span class="spinner"></span>Running pipeline… 0.0s elapsed`);

  try {
    const createResp = await fetch(`${apiBase}/runs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ input_path: inputPath, output_root: outputRoot, symbol: "NQ" }),
    });

    if (!createResp.ok) {
      clearInterval(timer);
      setStatus(`Failed: ${createResp.status}`);
      resultsEl.textContent = await createResp.text();
      runBtn.disabled = false;
      return;
    }

    const created = await createResp.json();
    const runId = created.run_id;
    const elapsed = ((Date.now() - start) / 1000).toFixed(1);
    setStatus(`<span class="spinner"></span>Fetching results… ${elapsed}s`);

    const resultResp = await fetch(`${apiBase}/runs/${runId}/results`);
    const resultData = await resultResp.json();

    clearInterval(timer);
    const total = ((Date.now() - start) / 1000).toFixed(1);
    setStatus(`Completed in ${total}s — run ID: ${runId}`);
    resultsEl.textContent = JSON.stringify(resultData, null, 2);
  } catch (err) {
    clearInterval(timer);
    setStatus(`Error: ${err.message}`);
  } finally {
    runBtn.disabled = false;
  }
});
