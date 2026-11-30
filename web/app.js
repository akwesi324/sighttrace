"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
document.getElementById("year").textContent = new Date().getFullYear();

const SCOPE_TEMPLATE = `engagement: "My authorized engagement"
authorized_by: "Name / authorization reference"
attestation: >
  I am authorized in writing to test the targets listed below,
  and I will stay within them.
domains:
  - example.com
cidrs: []
`;
$("#recon-scope").value = SCOPE_TEMPLATE;

// Holds the selected file(s) per input key as { name, dataUrl }.
const files = {};

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg; t.classList.remove("hidden");
  setTimeout(() => t.classList.add("hidden"), 3200);
}

async function api(path, body) {
  const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({ error: "Invalid response" }));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function readFile(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve({ name: file.name, dataUrl: r.result });
    r.onerror = () => reject(new Error("Could not read file"));
    r.readAsDataURL(file);
  });
}

/* -------- file inputs (click + drag/drop) -------- */
$$(".drop").forEach((drop) => {
  const key = drop.dataset.input;
  const input = $("input", drop);
  const label = $("span", drop);
  const base = label.textContent;

  const handle = async (fileList) => {
    const multiple = input.multiple;
    if (multiple) {
      files[key] = [];
      for (const f of fileList) files[key].push(await readFile(f));
      label.textContent = `${files[key].length} image(s) selected`;
    } else {
      files[key] = await readFile(fileList[0]);
      label.textContent = files[key].name;
    }
    drop.classList.add("filled");
  };

  drop.addEventListener("click", () => input.click());
  input.addEventListener("change", (e) => { if (e.target.files.length) handle(e.target.files); });
  ["dragover", "dragenter"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("dragover"); }));
  ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, () => drop.classList.remove("dragover")));
  drop.addEventListener("drop", (e) => { e.preventDefault(); if (e.dataTransfer.files.length) handle(e.dataTransfer.files); });
  drop._reset = () => { label.textContent = base; drop.classList.remove("filled"); delete files[key]; };
});

/* -------- tab switching -------- */
$$(".tool").forEach((tab) => tab.addEventListener("click", () => {
  $$(".tool").forEach((t) => t.classList.toggle("active", t === tab));
  $$(".tool-form").forEach((f) => f.classList.toggle("hidden", f.dataset.form !== tab.dataset.tool));
  $("#results").innerHTML = `<div class="placeholder">Results appear here.</div>`;
}));

/* -------- runners -------- */
const runners = {
  async privacy() {
    requireFile("privacy-file");
    return api("/api/privacy", { image: files["privacy-file"].dataUrl, filename: files["privacy-file"].name, reverse_search: $("#privacy-reverse").checked });
  },
  async deepfake() {
    requireFile("deepfake-file");
    return api("/api/deepfake", { image: files["deepfake-file"].dataUrl, filename: files["deepfake-file"].name });
  },
  async liveness() {
    requireFile("liveness-file");
    return api("/api/liveness", { image: files["liveness-file"].dataUrl, filename: files["liveness-file"].name, basic: $("#liveness-basic")?.checked });
  },
  async verify() {
    requireFile("verify-ref", "a reference image");
    requireFile("verify-cand", "a candidate image");
    return api("/api/verify", {
      reference: files["verify-ref"].dataUrl, reference_name: files["verify-ref"].name,
      candidate: files["verify-cand"].dataUrl, candidate_name: files["verify-cand"].name,
      basic: $("#verify-basic").checked,
    });
  },
  async reid() {
    if (!files["reid-files"] || !files["reid-files"].length) throw new Error("Select one or more images.");
    return api("/api/reid", { images: files["reid-files"].map((f) => ({ image: f.dataUrl, filename: f.name })) });
  },
  async recon() {
    return api("/api/recon", { scope_yaml: $("#recon-scope").value, active: $("#recon-active").checked, hibp_key: $("#recon-hibp").value });
  },
};

function requireFile(key, what = "an image") {
  if (!files[key]) throw new Error(`Please choose ${what} first.`);
}

$$(".run").forEach((btn) => btn.addEventListener("click", async () => {
  const tool = btn.dataset.run;
  btn.disabled = true;
  const original = btn.textContent;
  btn.textContent = "Working…";
  $("#results").innerHTML = `<div class="placeholder">Running ${tool}…</div>`;
  try {
    const report = await runners[tool]();
    renderReport(report);
  } catch (e) {
    $("#results").innerHTML = `<div class="placeholder">—</div>`;
    toast(e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = original;
  }
}));

/* -------- render -------- */
function renderReport(report) {
  const order = { high: 3, medium: 2, low: 1, info: 0 };
  const findings = [...(report.findings || [])].sort((a, b) => order[b.level] - order[a.level]);
  const summaryChips = Object.entries(report.summary || {})
    .map(([k, v]) => `<span class="chip">${esc(k)}: <b>${esc(v)}</b></span>`).join("");
  const highest = report.highest_level || "info";

  const findingsHtml = findings.length ? findings.map((f) => {
    const data = Object.entries(f.data || {}).map(([k, v]) => {
      const val = /^https?:\/\//.test(String(v)) ? `<a href="${esc(v)}" target="_blank" rel="noopener">${esc(v)}</a>` : esc(v);
      return `<div><b>${esc(k)}</b>: ${val}</div>`;
    }).join("");
    return `<div class="finding ${esc(f.level)}">
      <div class="ftitle"><span class="level ${esc(f.level)}">${esc(f.level)}</span>${esc(f.title)}</div>
      ${f.detail ? `<div class="detail">${esc(f.detail)}</div>` : ""}
      ${data ? `<div class="data">${data}</div>` : ""}
    </div>`;
  }).join("") : `<div class="placeholder">No findings.</div>`;

  $("#results").innerHTML = `
    <div class="result-head">
      <h3>${esc(report.tool)}</h3>
      <span class="target">${esc(report.target || "")}</span>
    </div>
    <div class="summary">${summaryChips}
      <span class="chip">highest: <b class="highest-${esc(highest)}">${esc(highest)}</b></span>
    </div>
    ${findingsHtml}`;
}

/* -------- health -------- */
(async function health() {
  try {
    const r = await (await fetch("/api/health")).json();
    $("#status-dot").classList.add("ok");
    $("#status-text").textContent = `ready · face backend: ${r.face_backend}${r.face_backend_robust ? "" : " (baseline)"}`;
  } catch {
    $("#status-dot").classList.add("bad");
    $("#status-text").textContent = "backend unreachable";
  }
})();
