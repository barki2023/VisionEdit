const form = document.querySelector("#generation-form");
const promptInput = document.querySelector("#prompt");
const charCount = document.querySelector("#char-count");
const modeButtons = [...document.querySelectorAll(".mode")];
const uploadPanel = document.querySelector("#image-upload");
const imageInput = document.querySelector("#image-file");
const imagePreview = document.querySelector("#image-preview");
const previewImage = document.querySelector("#preview-img");
const message = document.querySelector("#form-message");
const generateButton = document.querySelector("#generate");
const jobsContainer = document.querySelector("#jobs");
const connection = document.querySelector("#connection");
const modelProfile = document.querySelector("#model-profile");
const resolutionSelect = document.querySelector("#resolution");
const engineTag = document.querySelector("#engine-tag");
let mode = "text-to-video";
let selectedImage = null;
let editorClips = [];
function updateTextPreview() {
  previewTitle.textContent = editorTitle.value.trim();
  previewSubtitle.textContent = editorSubtitle.value.trim();
  previewTitle.style.fontSize = (Number(titleSize.value) * 0.55) + "px";
  previewSubtitle.style.fontSize = (Number(subtitleSize.value) * 0.55) + "px";
  const colors = { white: "#ffffff", yellow: "#ffe36e", cyan: "#72e8ff", pink: "#ff9acb" };
  previewTitle.style.color = colors[titleColor.value] || "#ffffff";
  previewSubtitle.style.color = colors[subtitleColor.value] || "#ffffff";
  previewTitle.dataset.position = titlePosition.value;
  previewSubtitle.dataset.position = subtitlePosition.value;
  previewTitle.classList.toggle("visible", Boolean(previewTitle.textContent));
  previewSubtitle.classList.toggle("visible", Boolean(previewSubtitle.textContent));
}
[editorTitle, editorSubtitle, titleSize, titleColor, subtitleSize, subtitleColor, titlePosition, subtitlePosition].forEach(control => control.addEventListener("input", updateTextPreview));
const polling = new Set();

promptInput.addEventListener("input", () => { charCount.textContent = `${promptInput.value.length} / 2000`; });

function updateModelControls() {
  const lite = modelProfile.value === "lite";
  if (lite && mode === "image-to-video") {
    mode = "text-to-video";
    modeButtons.forEach(item => item.classList.toggle("active", item.dataset.mode === mode));
  }
  modeButtons.find(item => item.dataset.mode === "image-to-video").disabled = lite;
  uploadPanel.classList.toggle("hidden", mode !== "image-to-video");
  resolutionSelect.innerHTML = lite ? '<option value="480p">480p</option>' : '<option value="720p">720p</option>';
  engineTag.textContent = lite ? "WAN-AI / T2V-1.3B" : "WAN-AI / TI2V-5B";
  if (lite) { selectedImage = null; imageInput.value = ""; imagePreview.classList.add("hidden"); previewImage.removeAttribute("src"); }
}
updateModelControls();
modelProfile.addEventListener("change", () => {
  updateModelControls();
  message.textContent = modelProfile.value === "lite" ? "Lite uses text-to-video at 480p. Image-to-video is unavailable in this profile." : "High Quality supports text-to-video and image-to-video at 720p.";
});
modeButtons.forEach(button => button.addEventListener("click", () => {
  if (modelProfile.value === "lite" && button.dataset.mode === "image-to-video") return;
  mode = button.dataset.mode;
  modeButtons.forEach(item => item.classList.toggle("active", item === button));
  uploadPanel.classList.toggle("hidden", mode !== "image-to-video");
  if (mode === "text-to-video") { selectedImage = null; imageInput.value = ""; imagePreview.classList.add("hidden"); previewImage.removeAttribute("src"); }
  message.textContent = "";
}));
imageInput.addEventListener("change", () => {
  const file = imageInput.files?.[0];
  if (!file) return;
  if (file.size > 20 * 1024 * 1024) { message.textContent = "That image is larger than 20 MB."; imageInput.value = ""; return; }
  selectedImage = file; previewImage.src = URL.createObjectURL(file); imagePreview.classList.remove("hidden");
});
document.querySelector("#remove-image").addEventListener("click", () => {
  selectedImage = null; imageInput.value = ""; imagePreview.classList.add("hidden"); previewImage.removeAttribute("src");
});
async function api(path, options = {}) {
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Something went wrong.");
  return data;
}
async function checkHealth() {
  try {
    const health = await api("/api/health"); const config = await api("/api/config");
    connection.classList.toggle("online", health.gpu_connected);
    connection.innerHTML = health.gpu_connected ? "<i></i> GPU connected" : "<i></i> GPU not connected";
    const states = config.models || {};
    modelProfile.options[0].textContent = states.high_quality?.ready ? "High Quality · Wan 2.2 5B · Ready" : "High Quality · Wan 2.2 5B · Not installed";
    modelProfile.options[1].textContent = states.lite?.ready ? "Lite · Wan 2.1 1.3B · Ready" : "Lite · Wan 2.1 1.3B · Not installed";
  } catch { connection.classList.remove("online"); connection.innerHTML = "<i></i> API unavailable"; }
}
function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" })[char]);
}
function formatDate(value) {
  if (!value) return "Date unavailable";
  const parsed = new Date(value.includes("T") ? value : value.replace(" ", "T") + "Z");
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}
function renderJob(job) {
  const status = job.status || "queued"; const progress = Math.max(0, Math.min(100, Number(job.progress || 0)));
  const card = document.createElement("article"); card.className = "job-card"; card.dataset.jobId = job.id;
  const modelName = job.model_profile === "lite" ? "Wan 2.1 Lite" : "Wan 2.2 High Quality";
  const video = job.video_url ? `<div class="video-preview"><video controls preload="metadata" src="${escapeHtml(job.video_url)}">Your browser does not support video playback.</video><a class="video-link" href="${escapeHtml(job.video_url)}" target="_blank" rel="noopener" download>↓ Download video</a></div>` : "";
  card.innerHTML = `<div class="job-top"><div class="job-prompt">${escapeHtml(job.prompt)}</div><span class="job-status status-${escapeHtml(status)}">${escapeHtml(status.replaceAll("_", " "))}</span></div><div class="progress"><span style="width:${progress}%"></span></div><div class="job-meta"><span>${escapeHtml(modelName)} · ${escapeHtml(job.mode)}</span><span>${progress}%</span></div><div class="job-details"><span>${escapeHtml(job.resolution || "720p")} · ${escapeHtml(job.aspect_ratio || "16:9")} · ${escapeHtml(job.duration_seconds || 5)} sec</span><span>${escapeHtml(formatDate(job.created_at))}</span></div>${video}${job.error ? `<div class="job-error">${escapeHtml(job.error)}</div>` : ""}<div class="job-actions"><button class="delete-job" type="button" data-delete-id="${escapeHtml(job.id)}">Delete from history</button></div>`;
  return card;
}
function showJobs(items) {
  jobsContainer.replaceChildren();
  if (!items.length) { jobsContainer.innerHTML = '<div class="empty-state"><div class="empty-orbit">✦</div><strong>Your next idea starts here.</strong><span>Generated videos will appear in this workspace.</span></div>'; return; }
  items.forEach(job => jobsContainer.appendChild(renderJob(job)));
}
async function loadJobs() {
  try {
    const data = await api("/api/generations?limit=50"); showJobs(data.items || []);
    (data.items || []).filter(job => !["completed", "failed"].includes(job.status)).forEach(job => pollJob(job.id));
  } catch (error) { message.textContent = error.message; }
}
async function pollJob(id) {
  if (polling.has(id)) return; polling.add(id);
  try {
    let finished = false; let attempts = 0;
    while (!finished && attempts < 450) {
      await new Promise(resolve => setTimeout(resolve, 4000)); attempts += 1;
      const job = await api(`/api/generations/${encodeURIComponent(id)}`);
      const card = renderJob(job); const existing = jobsContainer.querySelector(`[data-job-id="${CSS.escape(id)}"]`);
      if (existing) existing.replaceWith(card); else jobsContainer.prepend(card);
      finished = ["completed", "failed"].includes(job.status);
    }
    if (!finished) message.textContent = "This generation is taking a while. Refresh the workspace to check it again.";
  } catch (error) { message.textContent = error.message; }
  finally { polling.delete(id); }
}
jobsContainer.addEventListener("click", async event => {
  const button = event.target.closest("[data-delete-id]"); if (!button) return;
  if (!confirm("Remove this generation from your history? This does not delete a video file already stored by the worker.")) return;
  button.disabled = true;
  try {
    await api(`/api/generations/${encodeURIComponent(button.dataset.deleteId)}`, { method: "DELETE" });
    button.closest(".job-card")?.remove(); if (!jobsContainer.querySelector(".job-card")) showJobs([]);
  } catch (error) { message.textContent = error.message; button.disabled = false; }
});
form.addEventListener("submit", async event => {
  event.preventDefault(); message.textContent = "";
  if (mode === "image-to-video" && !selectedImage) { message.textContent = "Choose an image first."; return; }
  generateButton.disabled = true; generateButton.textContent = "Submitting generation…";
  const body = new FormData();
  body.append("prompt", promptInput.value.trim()); body.append("model_profile", modelProfile.value);
  body.append("mode", mode); body.append("aspect_ratio", document.querySelector("#aspect").value);
  body.append("resolution", document.querySelector("#resolution").value); body.append("duration_seconds", document.querySelector("#duration").value);
  if (selectedImage) body.append("image", selectedImage);
  try {
    const result = await api("/api/generations", { method: "POST", body });
    message.textContent = "Generation submitted. Live status will appear below.";
    promptInput.value = ""; charCount.textContent = "0 / 2000"; await loadJobs(); pollJob(result.id);
  } catch (error) { message.textContent = error.message; }
  finally { generateButton.disabled = false; generateButton.innerHTML = '<span>✦</span> Generate video <span class="button-arrow">↗</span>'; checkHealth(); }
});

