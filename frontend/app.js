/* Ash Upwork Job Hunter (By Jamil Mollick) — Upwork-Style Frontend with Lucide SVG Icons */

const SVG_ICONS = {
  pause: `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="14" y="4" width="4" height="16" rx="1"/><rect x="6" y="4" width="4" height="16" rx="1"/></svg>`,
  play: `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="6 3 20 12 6 21 6 3"/></svg>`,
  badgeCheck: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="var(--blue-verified)" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76Z"/><path d="m9 12 2 2 4-4"/></svg>`,
  circleAlert: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--warn-text)" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/></svg>`,
  alertTriangle: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--warn-text)" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/></svg>`,
  mapPin: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--text-secondary)" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/></svg>`,
  link: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--text-secondary)" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>`,
  clock: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>`,
  externalLink: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>`,
  check: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>`,
  copy: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>`,
  sparkles: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/></svg>`,
  starFilled: `<svg width="13" height="13" viewBox="0 0 24 24" fill="#DF7A00" stroke="#DF7A00" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>`,
  starEmpty: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#DF7A00" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>`,
  arrowRight: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#14A800" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>`,
  fileText: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#14A800" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/></svg>`,
  video: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#14A800" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m16 13 5.223 3.482a.5.5 0 0 0 .777-.416V7.87a.5.5 0 0 0-.752-.432L16 10.5"/><rect x="2" y="6" width="14" height="12" rx="2"/></svg>`,
  image: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#14A800" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/></svg>`,
  paperclip: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="var(--text-secondary)" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48"/></svg>`,
  eye: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/></svg>`,
  messageSquare: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`,
  send: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></svg>`,
  x: `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>`,
  refresh: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/></svg>`,
  trophy: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22"/><path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/></svg>`,
};

const state = {
  activeTab: "feed",
  activeDetailMode: "details",
  activeCategoryFilter: "",
  activeProposalSubView: "tracker",
  activeTrainingSubtab: "hired",
  jobs: [],
  selectedJobId: null,
  selectedJob: null,
  chatMessages: [],
  chatSending: false,
  chatLearnedRules: [],
  proposals: [],
  savedJobs: [],
  hiredJobs: [],
  pastWorkLinks: [],
  voiceSnippets: [],
  syncState: { proposals: {}, daily: {} },
  rejected: [],
  portfolioItems: [],
  portfolioNiches: [],
  portfolioRules: [],
  styleRules: [],
  playbooks: [],
  trainingExamples: [],
  scheduler: { paused: false, seconds_remaining: 600, is_scanning: false },
  mcp: { status: "disconnected" },
  preferences: { windows_notifications_enabled: true, sound_enabled: true, minimize_to_tray: false, scan_interval_minutes: 10, theme: "light" },
  availableModels: [],
  countdownTargetMs: null,
  eventSource: null,
  hasSeenOnboarding: false,
};

// ---------------- Core Helpers ----------------

async function apiFetch(url, options = {}) {
  const opts = {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  };
  const resp = await fetch(url, opts);
  if (resp.status === 401) {
    showPinOverlay();
    throw new Error("PIN required");
  }
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `Request failed (${resp.status})`);
  }
  return data;
}

function showToast(msg, duration = 3200) {
  const wrap = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = "toast";
  el.innerHTML = `${SVG_ICONS.check}<span>${escapeHtml(msg)}</span>`;
  wrap.appendChild(el);
  setTimeout(() => el.remove(), duration);
}

function toggleSecretVisibility(inputId, btn) {
  const inp = document.getElementById(inputId);
  if (!inp) return;
  if (inp.type === "password") {
    inp.type = "text";
    btn.textContent = "Hide";
  } else {
    inp.type = "password";
    btn.textContent = "Show";
  }
}

function closeModal(modalId) {
  const el = document.getElementById(modalId);
  if (el) el.classList.add("hidden");
}
window.closeModal = closeModal;

function playUpworkChime(force = false) {
  if (!force && !state.preferences.sound_enabled) return;
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    const ctx = new AudioCtx();
    const now = ctx.currentTime;
    const notes = [
      { freq: 880.0, start: 0.0, dur: 0.24, vol: 0.09 },
      { freq: 1318.5, start: 0.09, dur: 0.34, vol: 0.10 },
    ];
    notes.forEach((n) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(n.freq, now + n.start);
      gain.gain.setValueAtTime(0.0001, now + n.start);
      gain.gain.exponentialRampToValueAtTime(n.vol, now + n.start + 0.018);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + n.start + n.dur);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + n.start);
      osc.stop(now + n.start + n.dur + 0.02);
    });
  } catch (_e) {}
}

async function openExternalUrl(url) {
  if (!url) return;
  if (window.pywebview && window.pywebview.api && window.pywebview.api.open_external) {
    try {
      await window.pywebview.api.open_external(url);
      return;
    } catch (_e) {}
  }
  try {
    const res = await apiFetch("/api/open-url", {
      method: "POST",
      body: JSON.stringify({ url }),
    });
    if (res.opened === "remote_client") {
      window.open(url, "_blank", "noopener,noreferrer");
    }
  } catch (_e) {
    window.open(url, "_blank", "noopener,noreferrer");
  }
}
window.openExternalUrl = openExternalUrl;

async function copyToClipboard(text, label = "Copied") {
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    showToast(label);
  } catch (_e) {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
    showToast(label);
  }
}

function applyTheme(theme) {
  const normalized = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = normalized;
  state.preferences.theme = normalized;
  try {
    localStorage.setItem("ash_upwork_theme", normalized);
  } catch (_e) {}
  document.querySelectorAll(".theme-seg-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.themeValue === normalized);
  });
}

async function setAndSaveTheme(theme) {
  const normalized = theme === "dark" ? "dark" : "light";
  applyTheme(normalized);
  try {
    const res = await apiFetch("/api/settings/preferences", {
      method: "POST",
      body: JSON.stringify({ theme: normalized }),
    });
    state.preferences = { ...state.preferences, ...res };
    showToast(normalized === "dark" ? "Dark mode enabled." : "Light mode enabled.");
  } catch (e) {
    showToast(`Could not save theme: ${e.message}`, 4000);
  }
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function stripLeadingWarningEmoji(str) {
  return String(str || "").replace(/^[\u26A0\uFE0F\s]+/, "").trim();
}

function formatBytes(bytes) {
  const n = Number(bytes);
  if (!n || isNaN(n) || n <= 0) return "";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

function formatProposalBadge(status) {
  const map = {
    sent: { cls: "prop-status-sent", label: "Sent", icon: "" },
    viewed: { cls: "prop-status-viewed", label: "Viewed by Client", icon: SVG_ICONS.eye },
    message_received: { cls: "prop-status-message_received", label: "Message Received", icon: SVG_ICONS.messageSquare },
    hired: { cls: "prop-status-hired", label: "Hired", icon: SVG_ICONS.trophy },
    declined: { cls: "prop-status-declined", label: "Declined / Archived", icon: "" },
  };
  const cfg = map[status] || map.sent;
  return `<span class="prop-badge ${cfg.cls}">${cfg.icon}<span>${cfg.label}</span></span>`;
}

function setBanner(elId, text, type = "info") {
  const el = document.getElementById(elId);
  if (!el) return;
  el.textContent = text;
  el.className = `status-banner status-${type} mt-10`;
  el.classList.remove("hidden");
}

function renderStarsSvg(rating) {
  const r = Number(rating || 0);
  if (!r) return "";
  const full = Math.min(5, Math.max(1, Math.round(r)));
  let html = '<span class="stars-row">';
  for (let i = 0; i < 5; i++) {
    html += i < full ? SVG_ICONS.starFilled : SVG_ICONS.starEmpty;
  }
  html += `</span> <span>${r.toFixed(1)}</span>`;
  return html;
}

// ---------------- PIN Lock ----------------

function showPinOverlay() {
  document.getElementById("pin-overlay").classList.remove("hidden");
  setTimeout(() => document.getElementById("pin-unlock-input").focus(), 50);
}
function hidePinOverlay() {
  document.getElementById("pin-overlay").classList.add("hidden");
}

// ---------------- Init & SSE ----------------

async function initApp() {
  bindUIEvents();
  try {
    const auth = await fetch("/api/auth/status", { credentials: "same-origin" }).then((r) => r.json());
    if (auth.pin_required && !auth.unlocked) {
      showPinOverlay();
      return;
    }
  } catch (_e) {}
  await bootstrapData();
  connectSSE();
  setInterval(tickCountdown, 1000);
}

async function bootstrapData() {
  const data = await apiFetch("/api/state");
  state.availableModels = data.available_models || [];
  state.preferences = data.preferences || state.preferences;
  applyTheme(state.preferences.theme || "light");

  populateModelDropdowns(data.gemini_model);
  renderMcpStatus(data.mcp);
  renderSchedulerState(data.scheduler);
  renderSyncState(data.sync_state);
  renderCloudSyncState(data.cloud_sync);
  renderUsage(data.usage);

  document.getElementById("stat-active-model").textContent = data.gemini_model || "--";
  document.getElementById("settings-data-dir").textContent = data.data_dir || "%APPDATA%\\AshUpworkJobHunter\\";

  const verText = `v${data.app_version || "1.10.0"}`;
  const v1 = document.getElementById("stat-app-version");
  const v2 = document.getElementById("settings-app-version");
  if (v1) v1.textContent = verText;
  if (v2) v2.textContent = verText;

  renderNodeEnvironment(data.environment);
  const updaterBtn = document.getElementById("btn-launch-updater");
  if (updaterBtn) updaterBtn.classList.toggle("hidden", !data.app_update_helper_installed);

  if (!data.has_gemini_key && !state.hasSeenOnboarding) {
    state.hasSeenOnboarding = true;
    document.getElementById("onboarding-modal").classList.remove("hidden");
  }

  await loadCurrentTab();
}

function connectSSE() {
  if (state.eventSource) state.eventSource.close();
  const es = new EventSource("/api/events");
  state.eventSource = es;

  es.addEventListener("mcp_status", (e) => renderMcpStatus(JSON.parse(e.data)));
  es.addEventListener("scheduler_state", (e) => renderSchedulerState(JSON.parse(e.data)));
  es.addEventListener("new_job", (e) => {
    const payload = JSON.parse(e.data);
    // On desktop, winsound plays bundled upwork_notify.wav; keep WebAudio for remote mobile browsers
    if (!payload.native_sound_handled || !window.pywebview) {
      playUpworkChime();
    }
    if (payload.usage) renderUsage(payload.usage);
    showToast(`New Upwork job: ${payload.job?.title || ""}`, 4500);
    if (state.activeTab === "feed") loadJobs("feed");
  });
  es.addEventListener("job_updated", (e) => {
    const payload = JSON.parse(e.data);
    if (payload.usage) renderUsage(payload.usage);
    if (state.selectedJobId && payload.job && payload.job.job_id === state.selectedJobId) {
      state.selectedJob = payload.job;
      renderJobDetail(payload.job);
    }
  });
  es.addEventListener("scan_complete", (e) => {
    const payload = JSON.parse(e.data);
    if (payload.scheduler) renderSchedulerState(payload.scheduler);
    if (payload.usage) renderUsage(payload.usage);
    if (payload.mcp) renderMcpStatus(payload.mcp);
    if (state.activeTab === "feed") {
      loadJobs("feed");
    } else if (state.activeTab === "proposals") {
      loadProposals();
    } else if (state.activeTab === "rejected") {
      loadRejected();
    }
  });
  es.addEventListener("proposal_status_changed", (e) => {
    const payload = JSON.parse(e.data);
    if (!payload.native_sound_handled || !window.pywebview) {
      playUpworkChime();
    }
    if (payload.usage) renderUsage(payload.usage);
    showToast(`${payload.title || "Proposal Updated"}: ${payload.message || ""}`, 5500);
    if (state.activeTab === "proposals") loadProposals();
    if (state.activeTab === "training" && payload.new_status === "hired") loadTrainingCenter();
  });
  es.addEventListener("focus_job", async (e) => {
    const payload = JSON.parse(e.data);
    const targetTab = payload.tab || "feed";
    switchTab(targetTab);
    if (targetTab === "feed" && payload.job_id) {
      await loadJobs("feed");
      selectJob(payload.job_id, true);
    }
  });
  es.addEventListener("cloud_sync_state", (e) => {
    renderCloudSyncState(JSON.parse(e.data));
  });
  es.addEventListener("cloud_actions_applied", (e) => {
    const payload = JSON.parse(e.data);
    if (payload.usage) renderUsage(payload.usage);
    if (state.activeTab === "feed") loadJobs("feed");
    else if (state.activeTab === "proposals") loadProposals();
    else if (state.activeTab === "rejected") loadRejected();
    showToast(`Applied ${payload.count || 1} action(s) from your Android phone.`);
  });
  es.addEventListener("job_rescued", (e) => {
    const payload = JSON.parse(e.data);
    if (payload.usage) renderUsage(payload.usage);
    if (state.activeTab === "rejected") loadRejected();
    if (state.activeTab === "feed") loadJobs("feed");
    showToast(`Rescued job ready: ${(payload.job?.title || "").slice(0, 50)}`, 4500);
  });
  es.addEventListener("chat_rules_updated", (e) => {
    const payload = JSON.parse(e.data);
    if (payload.usage) renderUsage(payload.usage);
    if (state.activeTab === "training") loadTrainingCenter();
  });
  es.addEventListener("desktop_notification", (e) => {
    const payload = JSON.parse(e.data);
    const msg = payload.title ? `${payload.title}: ${payload.message || ""}` : (payload.message || "New alert");
    showToast(msg, 6000);
  });
  es.addEventListener("mcp_wizard_progress", (e) => {
    renderMcpWizardState(JSON.parse(e.data));
  });
  es.addEventListener("sync_progress", (e) => {
    const payload = JSON.parse(e.data);
    renderSyncState(payload);
    if (payload.usage) renderUsage(payload.usage);
  });
  es.addEventListener("daily_sync_complete", (e) => {
    const payload = JSON.parse(e.data);
    if (payload.sync_state) renderSyncState(payload.sync_state);
    if (payload.usage) renderUsage(payload.usage);
    const s = payload.summary || {};
    showToast(
      `Account & Chat Sync done: ${s.proposals_synced || 0} proposals, ${s.contracts_synced || 0} hired, ${s.links_extracted_new || 0} new work links.`,
      5000
    );
    if (state.activeTab === "proposals") loadProposals();
    else if (state.activeTab === "portfolio") loadPortfolio();
    else if (state.activeTab === "training") loadTrainingCenter();
  });
}

// ---------------- Status & Metrics Rendering ----------------

function renderMcpStatus(mcp) {
  state.mcp = mcp || { status: "disconnected" };
  const dot = document.getElementById("mcp-dot");
  const label = document.getElementById("mcp-btn-label");
  const chip = document.getElementById("active-account-chip");
  const sDot = document.getElementById("settings-mcp-dot");
  const sState = document.getElementById("settings-mcp-state");
  const sSource = document.getElementById("settings-mcp-source");

  const st = state.mcp.status || "disconnected";
  dot.className = `status-dot dot-${st}`;
  if (sDot) sDot.className = `status-dot dot-${st}`;

  const labels = {
    disconnected: "Connect Upwork",
    connecting: "Signing In...",
    connected: "Upwork Connected",
    error: "Reconnect Upwork",
  };
  label.textContent = labels[st] || "Connect Upwork";

  if (state.mcp.org_name || state.mcp.org_uid) {
    const name = state.mcp.org_name || `Account (${String(state.mcp.org_uid).slice(-4)})`;
    chip.textContent = name;
    chip.classList.remove("hidden");
    const sideName = document.getElementById("side-account-name");
    const sideRole = document.getElementById("side-account-role");
    if (sideName) sideName.textContent = name;
    if (sideRole) sideRole.textContent = `Upwork ${state.mcp.org_role || "Account"} · ${st === "connected" ? "Live" : "Saved"}`;
  } else {
    chip.classList.add("hidden");
  }

  if (sState) {
    const stateNames = {
      disconnected: "Disconnected",
      connecting: "Connecting (complete Upwork login in browser)...",
      connected: `Connected (${(state.mcp.tools || []).length} tools)`,
      error: "Connection Error",
    };
    sState.textContent = stateNames[st] || st;
  }
  if (sSource) {
    sSource.textContent = state.mcp.error
      ? state.mcp.error
      : state.mcp.message || state.mcp.source_path || "Official Upwork Sign-In (mcp-remote)";
  }

  renderAccountDropdown(state.mcp.accounts || [], state.mcp.org_uid || "");

  const bal = state.mcp.connects_balance;
  const balText = bal !== null && bal !== undefined ? String(bal) : "--";
  document.getElementById("connects-balance").textContent = balText;
  const sideConn = document.getElementById("side-connects");
  if (sideConn) sideConn.textContent = balText;

  renderMcpCapabilities(state.mcp.tool_capabilities);
}

function renderMcpCapabilities(caps) {
  const el = document.getElementById("settings-mcp-capabilities");
  if (!el) return;
  if (!caps) {
    el.innerHTML = "";
    return;
  }
  const items = [
    ["Jobs", caps.jobs],
    ["Proposals", caps.proposals],
    ["Contracts", caps.contracts],
    ["Messages", caps.messages],
    ["Attachments", caps.attachments],
  ];
  el.innerHTML = items
    .map(
      ([lbl, ok]) =>
        `<span class="tag ${ok ? "tag-applied" : ""}">${ok ? SVG_ICONS.check : ""} ${escapeHtml(lbl)}${ok ? "" : " (N/A)"}</span>`
    )
    .join("");
}

function renderCloudSyncState(cs) {
  if (!cs) return;
  state.cloudSync = cs;
  const codeEl = document.getElementById("cloud-pairing-code");
  const dot = document.getElementById("cloud-sync-dot");
  const statusEl = document.getElementById("cloud-sync-status-text");
  const metaEl = document.getElementById("cloud-sync-meta-text");
  const toggleEl = document.getElementById("pref-cloud-sync-enabled");
  const syncBtn = document.getElementById("btn-cloud-sync-now");

  if (codeEl) {
    codeEl.textContent = cs.pairing_code || (cs.registered ? "Paired (Click Generate New)" : "Not Registered");
  }
  if (toggleEl) toggleEl.checked = cs.enabled !== false;
  if (syncBtn) syncBtn.disabled = !!cs.is_syncing;

  if (dot && statusEl && metaEl) {
    if (!cs.enabled) {
      dot.className = "status-dot dot-disconnected";
      statusEl.textContent = "Cloud Sync Paused";
      metaEl.textContent = "Enable toggle below to resume syncing with Android";
    } else if (cs.is_syncing) {
      dot.className = "status-dot dot-connecting";
      statusEl.textContent = "Syncing with jobs.diginovatech.com...";
      metaEl.textContent = "Pushing jobs & checking mobile actions";
    } else if (cs.last_error) {
      dot.className = "status-dot dot-error";
      statusEl.textContent = "Cloud Sync Waiting";
      metaEl.textContent = cs.last_error;
    } else if (cs.last_sync_seconds_ago != null) {
      dot.className = "status-dot dot-connected";
      const s = cs.last_sync_seconds_ago;
      const ago = s < 60 ? `${s}s ago` : `${Math.floor(s / 60)}m ago`;
      statusEl.textContent = `Synced ${ago}`;
      const c = cs.last_counts || {};
      metaEl.textContent = `${c.jobs ?? 0} jobs · ${c.proposals ?? 0} proposals · ${c.portfolio ?? 0} portfolio · ${c.rejected ?? 0} rejected synced`;
    } else {
      dot.className = "status-dot dot-disconnected";
      statusEl.textContent = cs.registered ? "Ready to sync" : "Connecting to Cloud Hub...";
      metaEl.textContent = "Polls mobile actions every 60 seconds";
    }
  }
}

function renderSyncState(syncState) {
  if (!syncState) return;
  state.syncState = syncState;
  const daily = syncState.daily || {};
  const propSync = syncState.proposals || {};

  const lastTxt = document.getElementById("settings-last-sync-text");
  if (lastTxt) {
    lastTxt.textContent = daily.last_sync_at_bd ? `Last synced: ${daily.last_sync_at_bd}` : "Auto-runs every 24h";
  }

  const propMeta = document.getElementById("proposals-sync-meta");
  if (propMeta && propSync.last_checked_bd) {
    propMeta.textContent = `Polls active Upwork proposals every 15 minutes (read-only) · Last checked: ${propSync.last_checked_bd}`;
  }

  const pct = Number(daily.progress_pct || 0);
  const label = daily.step_label || "Idle";
  const showBar = !!daily.is_syncing || (pct > 0 && pct < 100);

  const pairs = [
    ["training-sync-progress", "training-sync-label", "training-sync-pct", "training-sync-fill"],
    ["settings-sync-progress", "settings-sync-label", "settings-sync-pct", "settings-sync-fill"],
  ];
  pairs.forEach(([wrapId, lblId, pctId, fillId]) => {
    const w = document.getElementById(wrapId);
    if (!w) return;
    w.classList.toggle("hidden", !showBar);
    const l = document.getElementById(lblId);
    const p = document.getElementById(pctId);
    const f = document.getElementById(fillId);
    if (l) l.textContent = label;
    if (p) p.textContent = `${pct}%`;
    if (f) f.style.width = `${pct}%`;
  });

  ["btn-settings-daily-sync", "btn-training-daily-sync", "btn-portfolio-sync-chats"].forEach((id) => {
    const b = document.getElementById(id);
    if (b) b.disabled = !!daily.is_syncing;
  });
}

function renderAccountDropdown(accounts, activeOrgUid) {
  const sel = document.getElementById("settings-account-select");
  const meta = document.getElementById("settings-account-meta");
  if (!sel) return;

  if (!accounts || accounts.length === 0) {
    if (activeOrgUid) {
      sel.innerHTML = `<option value="${escapeHtml(activeOrgUid)}">${escapeHtml(state.mcp.org_name || "Active Account")} (${escapeHtml(activeOrgUid)})</option>`;
      sel.disabled = false;
    } else {
      sel.innerHTML = `<option value="">Connect Upwork MCP to load accounts...</option>`;
      sel.disabled = true;
    }
    return;
  }

  sel.disabled = false;
  sel.innerHTML = accounts
    .map((acc) => {
      const roleLabel = acc.role && acc.role !== "unknown" ? acc.role.charAt(0).toUpperCase() + acc.role.slice(1) : "Account";
      return `<option value="${escapeHtml(acc.org_uid)}">${escapeHtml(`${acc.name || "Upwork Account"} [${roleLabel}] · ${acc.org_uid}`)}</option>`;
    })
    .join("");
  if (activeOrgUid) sel.value = activeOrgUid;
  if (meta) {
    const active = accounts.find((a) => a.org_uid === activeOrgUid) || accounts[0];
    meta.textContent = `Active org_uid: ${active.org_uid} (${active.role || "account"}). Portfolio & Training Center rules stay active for all proposals.`;
  }
}

function renderSchedulerState(sch) {
  state.scheduler = sch || state.scheduler;
  document.getElementById("scan-status-line").textContent = sch.scan_message || "Ready to scan Upwork";

  const toggleBtn = document.getElementById("btn-toggle-scheduler");
  toggleBtn.innerHTML = sch.paused ? SVG_ICONS.play : SVG_ICONS.pause;
  toggleBtn.title = sch.paused ? "Resume 10-min auto-scan" : "Pause 10-min auto-scan";

  const scanBtn = document.getElementById("btn-scan-now");
  const backfillBtn = document.getElementById("btn-backfill");
  scanBtn.disabled = !!sch.is_scanning;
  backfillBtn.disabled = !!sch.is_scanning;
  scanBtn.textContent = sch.is_scanning && sch.scan_mode !== "backfill" ? "Scanning..." : "Scan Now";
  backfillBtn.textContent = sch.is_scanning && sch.scan_mode === "backfill" ? "Backfilling..." : "5-Hr Backfill";

  if (sch.paused) {
    state.countdownTargetMs = null;
    document.getElementById("countdown-timer").textContent = "PAUSED";
  } else if (sch.next_run_utc) {
    state.countdownTargetMs = Date.parse(sch.next_run_utc);
    tickCountdown();
  }
}

function tickCountdown() {
  const el = document.getElementById("countdown-timer");
  if (!el || state.scheduler.paused || !state.countdownTargetMs) return;
  const diffSec = Math.max(0, Math.floor((state.countdownTargetMs - Date.now()) / 1000));
  el.textContent = `${String(Math.floor(diffSec / 60)).padStart(2, "0")}:${String(diffSec % 60).padStart(2, "0")}`;
}

function renderUsage(usage) {
  if (!usage) return;
  const cost = Number(usage.today_cost_usd || 0);
  document.getElementById("today-cost").textContent = `$${cost.toFixed(4)}`;
  const pill = document.getElementById("cost-pill");
  pill.title =
    `Today (${usage.bd_date} BD): ${usage.today_calls} Gemini calls | ` +
    `Input: ${usage.today_prompt_tokens} (Cached: ${usage.today_cached_tokens}) | ` +
    `Output: ${usage.today_output_tokens} | All-time: $${Number(usage.total_cost_usd || 0).toFixed(4)}`;

  const c = usage.counts || {};
  document.getElementById("badge-feed").textContent = c.feed ?? 0;
  document.getElementById("badge-saved").textContent = (c.proposals || 0) + (c.saved_applied || 0);
  document.getElementById("badge-portfolio").textContent = (c.portfolio_items || 0) + (c.past_work_links || 0);
  document.getElementById("badge-training").textContent = (c.hired_jobs || 0) + (c.training_examples || 0) + (c.style_rules || 0) + (c.chat_learned_rules || 0);
  document.getElementById("badge-rejected").textContent = (c.rejected_local || 0) + (c.rejected_ai || 0);
  document.getElementById("stat-seen-total").textContent = c.seen_total ?? 0;

  const bh = document.getElementById("badge-hired-sub");
  if (bh) bh.textContent = c.hired_jobs ?? 0;

  const sp = document.getElementById("side-portfolio-count");
  const st = document.getElementById("side-training-count");
  if (sp) sp.textContent = `${c.portfolio_items ?? 0} items · ${c.past_work_links ?? 0} chat links`;
  if (st) st.textContent = `${c.hired_jobs ?? 0} hired · ${c.training_examples ?? 0} edits`;
}

function renderNodeEnvironment(env) {
  const banner = document.getElementById("node-missing-banner");
  if (!banner || !env) return;
  banner.classList.toggle("hidden", !!env.npx_available);
}

// ---------------- Navigation ----------------

function switchTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll(".top-nav-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabName);
  });

  document.getElementById("view-jobs").classList.toggle("hidden", tabName !== "feed");
  document.getElementById("view-proposals").classList.toggle("hidden", tabName !== "proposals");
  document.getElementById("view-portfolio").classList.toggle("hidden", tabName !== "portfolio");
  document.getElementById("view-training").classList.toggle("hidden", tabName !== "training");
  document.getElementById("view-rejected").classList.toggle("hidden", tabName !== "rejected");
  document.getElementById("view-settings").classList.toggle("hidden", tabName !== "settings");

  if (tabName === "feed") {
    document.getElementById("queue-title").textContent = "Jobs you might like";
  }

  loadCurrentTab();
}
window.switchTab = switchTab;

async function loadCurrentTab() {
  if (state.activeTab === "feed") {
    await loadJobs("feed");
  } else if (state.activeTab === "proposals") {
    await loadProposals();
  } else if (state.activeTab === "portfolio") {
    await loadPortfolio();
  } else if (state.activeTab === "training") {
    await loadTrainingCenter();
  } else if (state.activeTab === "rejected") {
    await loadRejected();
  } else if (state.activeTab === "settings") {
    await loadSettings();
  }
}

// ---------------- Jobs Feed & Inspector ----------------

async function loadJobs(tab) {
  const q = document.getElementById("global-search-input").value.trim();
  const cat = state.activeCategoryFilter || "";
  const res = await apiFetch(
    `/api/jobs?tab=${encodeURIComponent(tab)}&q=${encodeURIComponent(q)}&category=${encodeURIComponent(cat)}`
  );
  state.jobs = res.jobs || [];
  if (res.usage) renderUsage(res.usage);
  if (res.category_counts) {
    const cc = res.category_counts;
    const allEl = document.getElementById("cat-cnt-all");
    const docEl = document.getElementById("cat-cnt-doc");
    const saasEl = document.getElementById("cat-cnt-saas");
    if (allEl) allEl.textContent = String(cc.all ?? 0);
    if (docEl) docEl.textContent = String(cc["Documentary"] ?? 0);
    if (saasEl) saasEl.textContent = String(cc["SaaS Video"] ?? 0);
  }
  document.getElementById("queue-count-label").textContent = `${state.jobs.length} job${state.jobs.length === 1 ? "" : "s"}`;
  renderJobQueue();

  const stillThere = state.jobs.find((j) => j.job_id === state.selectedJobId);
  if (stillThere) {
    selectJob(stillThere.job_id, false);
  } else if (state.jobs.length > 0) {
    selectJob(state.jobs[0].job_id, false);
  } else {
    state.selectedJobId = null;
    state.selectedJob = null;
    document.getElementById("detail-content").classList.add("hidden");
    document.getElementById("detail-empty").classList.remove("hidden");
  }
}

function renderJobQueue() {
  const list = document.getElementById("job-queue-list");
  if (!state.jobs.length) {
    list.innerHTML = `<div class="meta-text" style="padding:36px 16px;text-align:center;">No passing jobs in this feed yet. Click <strong>Scan Now</strong>, <strong>5-Hr Backfill</strong>, or <strong>Run Demo Batch</strong>.</div>`;
    return;
  }

  list.innerHTML = state.jobs
    .map((job) => {
      const warnCount = (job.all_warnings || []).length;
      const isSel = job.job_id === state.selectedJobId;
      const skills = (job.skills || []).slice(0, 5);
      const subParts = [
        job.budget_text || "Budget N/A",
        job.experience_level || "",
        job.duration ? `Est. Time: ${job.duration}` : "",
      ].filter(Boolean);

      const pvBadge =
        job.client_payment_verified === true
          ? `<span class="verified-badge">${SVG_ICONS.badgeCheck}<span>Payment verified</span></span>`
          : job.client_payment_verified === false
          ? `<span class="unverified-badge">${SVG_ICONS.circleAlert}<span>Payment unverified</span></span>`
          : "";
      const starsHtml = job.client_rating ? `<span class="icon-inline">${renderStarsSvg(job.client_rating)}</span>` : "";
      const statusBadge =
        job.status === "applied"
          ? `<span class="tag tag-applied">${SVG_ICONS.check} Applied</span>`
          : job.status === "saved"
          ? `<span class="tag tag-saved">Saved</span>`
          : "";
      const warnBadge =
        warnCount > 0
          ? `<span class="tag tag-warn">${SVG_ICONS.alertTriangle} ${warnCount} warning${warnCount > 1 ? "s" : ""}</span>`
          : "";
      const attCount = (job.attachments || []).length;
      const attBadge =
        attCount > 0
          ? `<span class="tag">${SVG_ICONS.paperclip} ${attCount} file${attCount > 1 ? "s" : ""}</span>`
          : "";
      const rescuedBadge = job.is_rescued
        ? `<span class="tag tag-applied">${SVG_ICONS.sparkles} Rescued</span>`
        : "";
      const catBadge =
        job.category === "Documentary"
          ? `<span class="tag cat-badge-doc">Documentary</span>`
          : job.category === "SaaS Video"
          ? `<span class="tag cat-badge-saas">SaaS Video</span>`
          : "";

      return `
        <article class="job-card ${isSel ? "selected" : ""}" data-job-id="${escapeHtml(job.job_id)}">
          <div class="job-card-top">
            <span class="posted-pill">Posted ${escapeHtml(job.posted_time_bd || "Just now")} · Proposals: ${escapeHtml(job.proposals || "N/A")}</span>
            <div class="btn-group">${catBadge}${rescuedBadge}${attBadge}${warnBadge}${statusBadge}</div>
          </div>

          <div class="job-card-title">${escapeHtml(job.title)}</div>
          <div class="job-card-subline">${escapeHtml(subParts.join(" · "))}</div>

          ${job.description ? `<div class="job-card-snippet">${escapeHtml(job.description.slice(0, 220))}</div>` : ""}

          ${
            skills.length || job.niche
              ? `<div class="skill-chips">${job.niche ? `<span class="skill-chip">${escapeHtml(job.niche)}</span>` : ""}${skills
                  .map((s) => `<span class="skill-chip">${escapeHtml(s)}</span>`)
                  .join("")}</div>`
              : ""
          }

          <div class="job-card-footer">
            <div class="job-trust-meta">
              ${pvBadge}
              ${starsHtml}
              ${job.client_total_spent_text ? `<span><strong>${escapeHtml(job.client_total_spent_text)}</strong> spent</span>` : ""}
              <span class="icon-inline">${SVG_ICONS.mapPin}<span>${escapeHtml(job.country || "Unknown")}</span></span>
              ${job.connects_required != null ? `<span class="icon-inline">${SVG_ICONS.link}<span>${job.connects_required} Connects</span></span>` : ""}
            </div>
            <div class="btn-group" onclick="event.stopPropagation()">
              <button class="btn btn-primary btn-pill btn-xs" onclick="openExternalUrl('${escapeHtml(job.apply_url)}')">Apply now ${SVG_ICONS.externalLink}</button>
              <button class="btn btn-ghost btn-pill btn-xs" onclick="openExternalUrl('${escapeHtml(job.details_url)}')">Details</button>
            </div>
          </div>
        </article>
      `;
    })
    .join("");

  list.querySelectorAll(".job-card").forEach((el) => {
    el.addEventListener("click", () => selectJob(el.dataset.jobId, true));
  });
}

function selectJob(jobId, openMobileDetail = false) {
  const job = state.jobs.find((j) => j.job_id === jobId);
  if (!job) return;
  const changed = state.selectedJobId !== job.job_id;
  state.selectedJobId = job.job_id;
  state.selectedJob = job;

  document.querySelectorAll(".job-card").forEach((el) => {
    el.classList.toggle("selected", el.dataset.jobId === jobId);
  });

  renderJobDetail(job);
  if (changed) {
    setDetailMode("details", false);
    loadJobChat(job.job_id);
  }
  if (openMobileDetail) {
    document.getElementById("view-jobs").classList.add("mobile-showing-detail");
  }
}

function setDetailMode(mode, fetchIfChat = true) {
  state.activeDetailMode = mode === "chat" ? "chat" : "details";
  document.querySelectorAll(".detail-mode-tab").forEach((b) => {
    b.classList.toggle("active", b.dataset.detailmode === state.activeDetailMode);
  });
  document.getElementById("detail-pane-info").classList.toggle("hidden", state.activeDetailMode !== "details");
  document.getElementById("detail-pane-chat").classList.toggle("hidden", state.activeDetailMode !== "chat");
  if (state.activeDetailMode === "chat" && state.selectedJob) {
    updateChatContextHeader();
    if (fetchIfChat) loadJobChat(state.selectedJob.job_id);
    setTimeout(() => document.getElementById("chat-input-box")?.focus(), 40);
  }
}

function updateChatBadge(count) {
  const badge = document.getElementById("detail-chat-badge");
  if (!badge) return;
  const n = Number(count || 0);
  badge.textContent = String(n);
  badge.classList.toggle("hidden", n <= 0);
  if (state.selectedJob) state.selectedJob.chat_count = n;
}

function updateChatContextHeader() {
  const job = state.selectedJob;
  if (!job) return;
  const titleEl = document.getElementById("chat-ctx-title");
  const metaEl = document.getElementById("chat-ctx-meta");
  const txt = (document.getElementById("detail-cover-letter")?.value || job.cover_letter || "").trim();
  const words = txt ? txt.split(/\s+/).length : 0;
  if (titleEl) titleEl.textContent = job.title || "Selected Job";
  if (metaEl) {
    const parts = [job.budget_text || "Budget N/A", job.niche || "General", `Current draft: ${words} words`];
    metaEl.textContent = parts.join(" · ");
  }
}

async function loadJobChat(jobId) {
  if (!jobId) return;
  try {
    const res = await apiFetch(`/api/jobs/${encodeURIComponent(jobId)}/chat`);
    if (state.selectedJobId !== jobId) return;
    state.chatMessages = res.messages || [];
    updateChatBadge(res.count ?? state.chatMessages.length);
    updateChatContextHeader();
    renderChatMessages();
  } catch (_e) {
    state.chatMessages = [];
    updateChatBadge(0);
    renderChatMessages();
  }
}

function renderChatMessages() {
  const box = document.getElementById("chat-messages-list");
  if (!box) return;
  if (!state.chatMessages.length && !state.chatSending) {
    box.innerHTML = `
      <div class="chat-empty-state">
        <div class="chat-empty-title">Refine this cover letter with AI Chat</div>
        <p class="meta-text" style="line-height:1.55;">
          Ask for tweaks across multiple turns (tone, length, portfolio links, or rate).
          Click <strong>Apply to Draft &amp; Train AI</strong> to save any revision, and reusable preferences will be learned automatically for future jobs.
        </p>
      </div>`;
    return;
  }

  let html = state.chatMessages
    .map((m) => {
      if (m.role === "user") {
        return `
          <div class="chat-row chat-row-user">
            <div class="chat-bubble chat-bubble-user">${escapeHtml(m.message)}</div>
          </div>`;
      }

      const proposed = (m.proposed_letter || "").trim();
      const pWords = proposed ? proposed.split(/\s+/).length : 0;
      const draftCard = proposed
        ? `
          <div class="chat-draft-card">
            <div class="chat-draft-head">
              <span class="chat-draft-label">Proposed Cover Letter · ${pWords} words</span>
              <div class="btn-group">
                <button type="button" class="btn btn-outline btn-xs" onclick="copyChatDraft(${m.id})">${SVG_ICONS.copy} Copy</button>
                <button type="button" class="btn ${m.applied ? "btn-soft-green" : "btn-primary"} btn-xs" ${m.applied ? "disabled" : ""} onclick="applyChatDraft(${m.id}, this)">
                  ${m.applied ? `${SVG_ICONS.check} Applied` : `${SVG_ICONS.sparkles} Apply to Draft &amp; Train AI`}
                </button>
              </div>
            </div>
            <div class="chat-draft-body">${escapeHtml(proposed)}</div>
          </div>`
        : "";

      const rules = (m.learned_rules || []).filter((r) => r && r.id);
      const pillsHtml = rules.length
        ? `<div class="chat-learned-pills">${rules
            .map(
              (r) => `
              <span class="learned-rule-pill" data-rule-id="${r.id}">
                <span><strong>Rule Learned (${escapeHtml(r.niche || "global")}):</strong> ${escapeHtml(r.rule_text)}</span>
                <button type="button" class="rule-dismiss-btn" title="Dismiss rule (one-off for this job only)" onclick="dismissLearnedRule(${r.id}, this)">${SVG_ICONS.x}</button>
              </span>`
            )
            .join("")}</div>`
        : "";

      return `
        <div class="chat-row chat-row-assistant">
          <div class="chat-bubble chat-bubble-assistant">
            <div>${escapeHtml(m.message)}</div>
            ${draftCard}
          </div>
          ${pillsHtml}
        </div>`;
    })
    .join("");

  if (state.chatSending) {
    html += `
      <div class="chat-row chat-row-assistant">
        <div class="chat-bubble chat-bubble-assistant chat-bubble-thinking">Thinking &amp; refining draft...</div>
      </div>`;
  }

  box.innerHTML = html;
  box.scrollTop = box.scrollHeight;
}

async function sendJobChatMessage(overrideText = null) {
  if (!state.selectedJob || state.chatSending) return;
  const input = document.getElementById("chat-input-box");
  const msg = (overrideText !== null ? overrideText : input.value).trim();
  if (!msg) return;

  const jobId = state.selectedJob.job_id;
  const currentLetter = document.getElementById("detail-cover-letter")?.value || state.selectedJob.cover_letter || "";
  if (overrideText === null) input.value = "";

  // Optimistic user bubble
  state.chatMessages.push({ id: -Date.now(), job_id: jobId, role: "user", message: msg, proposed_letter: "", applied: false, learned_rules: [] });
  state.chatSending = true;
  document.getElementById("btn-chat-send").disabled = true;
  renderChatMessages();

  try {
    const res = await apiFetch(`/api/jobs/${encodeURIComponent(jobId)}/chat`, {
      method: "POST",
      body: JSON.stringify({ message: msg, current_cover_letter: currentLetter }),
    });
    // Replace optimistic turn with persisted user + assistant messages
    state.chatMessages.pop();
    if (res.user_message) state.chatMessages.push(res.user_message);
    if (res.assistant_message) state.chatMessages.push(res.assistant_message);
    updateChatBadge(state.chatMessages.length);
    if (res.usage) renderUsage(res.usage);
    if ((res.learned_rules || []).length > 0) {
      showToast(`Learned ${res.learned_rules.length} reusable rule(s) for future jobs.`);
    }
  } catch (e) {
    state.chatMessages.pop();
    if (overrideText === null) input.value = msg;
    showToast(`Chat error: ${e.message}`, 4500);
  } finally {
    state.chatSending = false;
    document.getElementById("btn-chat-send").disabled = false;
    renderChatMessages();
  }
}

window.copyChatDraft = function (msgId) {
  const m = state.chatMessages.find((x) => x.id === msgId);
  if (m && m.proposed_letter) copyToClipboard(m.proposed_letter, "Proposed cover letter copied.");
};

window.applyChatDraft = async function (msgId, btnEl) {
  if (!state.selectedJob) return;
  if (btnEl) {
    btnEl.disabled = true;
    btnEl.innerHTML = `${SVG_ICONS.refresh} Applying...`;
  }
  try {
    const res = await apiFetch(`/api/jobs/${encodeURIComponent(state.selectedJob.job_id)}/chat/${msgId}/apply`, {
      method: "POST",
    });
    if (res.job) {
      state.selectedJob = res.job;
      const idx = state.jobs.findIndex((j) => j.job_id === res.job.job_id);
      if (idx !== -1) state.jobs[idx] = { ...state.jobs[idx], ...res.job };
      document.getElementById("detail-cover-letter").value = res.job.cover_letter || "";
      updateCoverLetterStats();
      updateChatContextHeader();
    }
    const mIdx = state.chatMessages.findIndex((x) => x.id === msgId);
    if (mIdx !== -1 && res.message) state.chatMessages[mIdx] = res.message;
    if (res.usage) renderUsage(res.usage);
    renderChatMessages();
    showToast("Applied to draft, trained AI & synced to mobile!");
  } catch (e) {
    if (btnEl) {
      btnEl.disabled = false;
      btnEl.innerHTML = `${SVG_ICONS.sparkles} Apply to Draft &amp; Train AI`;
    }
    showToast(`Apply failed: ${e.message}`, 4500);
  }
};

window.dismissLearnedRule = async function (ruleId, btnEl) {
  try {
    const res = await apiFetch(`/api/training/rules/${ruleId}`, { method: "DELETE" });
    if (res.usage) renderUsage(res.usage);
    state.chatMessages.forEach((m) => {
      if (Array.isArray(m.learned_rules)) {
        m.learned_rules = m.learned_rules.filter((r) => r.id !== ruleId);
      }
    });
    if (btnEl) btnEl.closest(".learned-rule-pill")?.remove();
    showToast("Rule dismissed (kept as one-off for this job).");
  } catch (e) {
    showToast(`Could not dismiss rule: ${e.message}`, 4000);
  }
};

function renderJobDetail(job) {
  document.getElementById("detail-empty").classList.add("hidden");
  document.getElementById("detail-content").classList.remove("hidden");

  document.getElementById("detail-title").textContent = job.title;

  const catChip =
    job.category === "Documentary"
      ? `<span class="tag cat-badge-doc">Documentary</span>`
      : job.category === "SaaS Video"
      ? `<span class="tag cat-badge-saas">SaaS Video</span>`
      : "";
  const chipHtml = [
    catChip,
    `<span class="tag">${SVG_ICONS.clock} ${escapeHtml(job.posted_time_bd || "N/A")}</span>`,
    `<span class="tag">Proposals: ${escapeHtml(job.proposals || "N/A")}</span>`,
    `<span class="tag">${SVG_ICONS.mapPin} ${escapeHtml(job.country || "Unknown")}${job.state ? " (" + escapeHtml(job.state) + ")" : ""}</span>`,
    `<span class="tag">${escapeHtml(job.budget_text || "Not specified")}</span>`,
    job.experience_level ? `<span class="tag">${escapeHtml(job.experience_level)}</span>` : "",
    job.duration ? `<span class="tag">${escapeHtml(job.duration)}</span>` : "",
    job.connects_required != null ? `<span class="tag">${SVG_ICONS.link} ${job.connects_required} Connects</span>` : "",
    `<span class="tag mono">~02${escapeHtml(job.job_id)}</span>`,
  ].filter(Boolean);
  document.getElementById("detail-meta-chips").innerHTML = chipHtml.join("");

  // Client Stats
  const pvHtml =
    job.client_payment_verified === true
      ? `<span class="verified-badge">${SVG_ICONS.badgeCheck} Verified</span>`
      : job.client_payment_verified === false
      ? `<span class="unverified-badge">${SVG_ICONS.circleAlert} Unverified</span>`
      : "Unknown";
  const hireRateStr =
    job.client_hire_rate != null
      ? `${job.client_hire_rate}%${job.client_total_hires != null && job.client_jobs_posted != null ? ` (${job.client_total_hires}/${job.client_jobs_posted})` : ""}`
      : "N/A";
  const ratingStr = job.client_rating ? `${Number(job.client_rating).toFixed(2)} / 5 (${job.client_review_count || 0})` : "No ratings";

  document.getElementById("detail-client-grid").innerHTML = [
    { label: "Client Name", html: escapeHtml(job.client_name || "Not listed") },
    { label: "Hire Rate", html: escapeHtml(hireRateStr) },
    { label: "Total Spent", html: escapeHtml(job.client_total_spent_text || "$0") },
    { label: "Rating", html: escapeHtml(ratingStr) },
    { label: "Open Jobs", html: escapeHtml(String(job.client_open_jobs ?? 0)) },
    { label: "Payment", html: pvHtml },
  ]
    .map(
      (s) => `
      <div class="client-stat-box">
        <div class="client-stat-label">${escapeHtml(s.label)}</div>
        <div class="client-stat-val">${s.html}</div>
      </div>`
    )
    .join("");

  // Warnings (strip raw warning emoji and prepend crisp alertTriangle SVG)
  const warnings = job.all_warnings || [];
  const warnBox = document.getElementById("detail-warnings-box");
  if (warnings.length > 0) {
    warnBox.classList.remove("hidden");
    document.getElementById("detail-warnings-list").innerHTML = warnings
      .map((w) => `<li><span class="svg-shrink">${SVG_ICONS.alertTriangle}</span><span>${escapeHtml(stripLeadingWarningEmoji(w))}</span></li>`)
      .join("");
  } else {
    warnBox.classList.add("hidden");
  }

  // Bangla Summary
  const bullets = job.bangla_summary_bullets || [];
  document.getElementById("detail-bangla-summary").innerHTML = bullets.length
    ? bullets.map((b) => `<li>${escapeHtml(b)}</li>`).join("")
    : `<li class="muted">No Bangla summary generated.</li>`;

  // Portfolio Note
  const noteBox = document.getElementById("detail-portfolio-note-box");
  if (job.portfolio_note) {
    noteBox.classList.remove("hidden");
    document.getElementById("detail-portfolio-note").textContent = job.portfolio_note;
  } else {
    noteBox.classList.add("hidden");
  }

  // Phase 2: Client Attachments
  const attachments = job.attachments || [];
  const attBox = document.getElementById("detail-attachments-box");
  if (attachments.length > 0) {
    attBox.classList.remove("hidden");
    document.getElementById("detail-attachments-count").textContent = String(attachments.length);
    document.getElementById("detail-attachments-list").innerHTML = attachments
      .map((att) => {
        const icon =
          att.file_type === "video"
            ? SVG_ICONS.video
            : att.file_type === "image"
            ? SVG_ICONS.image
            : att.file_type === "document"
            ? SVG_ICONS.fileText
            : SVG_ICONS.paperclip;
        const sizeLabel = formatBytes(att.size_bytes);
        const targetUrl = att.url || job.details_url || "";
        return `
          <div class="attachment-row">
            <div class="attachment-meta">
              <span class="svg-shrink">${icon}</span>
              <div style="min-width:0;">
                <div class="attachment-name" title="${escapeHtml(att.filename)}">${escapeHtml(att.filename)}</div>
                <div class="meta-text">${escapeHtml((att.file_type || "file").toUpperCase())}${sizeLabel ? ` · ${sizeLabel}` : ""}</div>
              </div>
            </div>
            ${
              targetUrl
                ? `<button class="btn btn-outline btn-xs" onclick="openExternalUrl('${escapeHtml(targetUrl)}')">Open / Download ${SVG_ICONS.externalLink}</button>`
                : `<span class="meta-text">On Upwork post</span>`
            }
          </div>`;
      })
      .join("");
  } else {
    attBox.classList.add("hidden");
  }

  // Cover Letter
  document.getElementById("detail-cover-letter").value = job.cover_letter || "";
  updateCoverLetterStats();
  updateChatBadge(job.chat_count || 0);
  updateChatContextHeader();

  // Screening Answers
  const screening = job.screening_answers || [];
  const screenBox = document.getElementById("detail-screening-box");
  if (screening.length > 0) {
    screenBox.classList.remove("hidden");
    document.getElementById("detail-screening-list").innerHTML = screening
      .map(
        (ans, idx) => `
        <div class="screening-item">
          <div class="screening-text">${escapeHtml(ans)}</div>
          <button class="btn btn-outline btn-xs" onclick="copyScreeningIdx(${idx})">${SVG_ICONS.copy} Copy</button>
        </div>`
      )
      .join("");
  } else {
    screenBox.classList.add("hidden");
  }

  const fullDesc = job.description || "No description provided.";
  document.getElementById("detail-description").textContent = fullDesc;
  const descTrim = fullDesc.trim().toLowerCase();
  const looksTruncated = descTrim.endsWith("...") || descTrim.endsWith("…") || descTrim.endsWith("[more]") || descTrim.endsWith("(more)");
  const refreshDescBtn = document.getElementById("btn-refresh-full-desc");
  if (refreshDescBtn) {
    refreshDescBtn.classList.toggle("hidden", !looksTruncated);
    refreshDescBtn.onclick = async () => {
      refreshDescBtn.disabled = true;
      refreshDescBtn.textContent = "Fetching...";
      try {
        const res = await apiFetch(`/api/jobs/${encodeURIComponent(job.job_id)}/refresh-description`, { method: "POST" });
        if (res.job) {
          const idx = state.jobs.findIndex((x) => x.job_id === res.job.job_id);
          if (idx !== -1) state.jobs[idx] = res.job;
          state.selectedJob = res.job;
          renderJobDetail(res.job);
        }
        showToast(res.updated ? `Updated full post (${res.new_len} chars)!` : "Upwork returned the same text.");
      } catch (e) {
        showToast(`Could not refresh post: ${e.message}`, 4500);
      } finally {
        refreshDescBtn.disabled = false;
        refreshDescBtn.innerHTML = `${SVG_ICONS.refresh} Fetch Full Post`;
      }
    };
  }
  document.getElementById("detail-cost-meta").textContent =
    `Model: ${job.gemini_model || "N/A"} | Prompt: ${job.prompt_tokens || 0} (Cached: ${job.cached_tokens || 0}) | ` +
    `Output: ${job.output_tokens || 0} | Est. Cost: $${Number(job.estimated_cost_usd || 0).toFixed(6)}`;

  document.getElementById("btn-mark-applied").innerHTML =
    job.status === "applied" ? `${SVG_ICONS.check} Applied` : "Mark Applied";
  document.getElementById("btn-mark-saved").innerHTML =
    job.status === "saved" ? `${SVG_ICONS.check} Saved` : "Save";
}

function updateCoverLetterStats() {
  const txt = document.getElementById("detail-cover-letter").value.trim();
  const words = txt ? txt.split(/\s+/).length : 0;
  const orig = (state.selectedJob?.original_cover_letter || state.selectedJob?.cover_letter || "").trim();
  const edited = orig && txt !== orig;
  const hasEmDash = txt.includes("—");
  document.getElementById("cover-letter-stats").textContent =
    `${words} words${edited ? " · Edited (click Save Edit & Train AI)" : ""}${hasEmDash ? " · Em dash will be stripped on save" : ""}`;
}

window.copyScreeningIdx = function (idx) {
  if (!state.selectedJob) return;
  const ans = (state.selectedJob.screening_answers || [])[idx];
  if (ans) copyToClipboard(ans, `Screening answer ${idx + 1} copied`);
};

// ---------------- Wrong Portfolio? Fix & Teach Modal ----------------

async function openFixPortfolioModal() {
  if (!state.selectedJob) return;
  const res = await apiFetch("/api/portfolio/items");
  state.portfolioItems = res.items || [];
  document.getElementById("fix-port-search").value = "";
  document.getElementById("fix-rule-niche").value = state.selectedJob.niche || "";
  document.getElementById("fix-rule-keywords").value = (state.selectedJob.skills || []).slice(0, 4).join(", ");
  document.getElementById("fix-new-title").value = "";
  document.getElementById("fix-new-niche").value = "";
  document.getElementById("fix-new-url").value = "";
  document.getElementById("fix-new-is-ai").checked = false;
  document.getElementById("fix-port-status").classList.add("hidden");

  renderFixPortfolioChecklist("");
  document.getElementById("fix-portfolio-modal").classList.remove("hidden");
}

function renderFixPortfolioChecklist(filterText) {
  const q = (filterText || "").toLowerCase();
  const list = state.portfolioItems.filter((it) => {
    if (!q) return true;
    return `${it.title} ${it.niche} ${it.keywords} ${it.url}`.toLowerCase().includes(q);
  });
  const box = document.getElementById("fix-port-checklist");
  if (!list.length) {
    box.innerHTML = `<div class="meta-text" style="padding:10px;">No matching portfolio items.</div>`;
    return;
  }
  box.innerHTML = list
    .map(
      (it) => `
      <label class="checklist-item">
        <input type="checkbox" class="fix-port-cb" value="${it.id}" />
        <div style="flex:1;min-width:0;">
          <strong>${escapeHtml(it.title)}</strong>
          <span class="tag" style="margin-left:5px;">${escapeHtml(it.niche)}</span>
          ${it.is_ai_video ? `<span class="tag tag-ai">AI ONLY</span>` : ""}
          <div class="meta-text" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(it.url)}</div>
        </div>
      </label>`
    )
    .join("");
}

async function submitFixPortfolio() {
  if (!state.selectedJob) return;
  const ids = Array.from(document.querySelectorAll(".fix-port-cb:checked")).map((cb) => parseInt(cb.value, 10));
  const newUrl = document.getElementById("fix-new-url").value.trim();
  const newTitle = document.getElementById("fix-new-title").value.trim();
  const newItem =
    newUrl && newTitle
      ? {
          title: newTitle,
          niche: document.getElementById("fix-new-niche").value.trim() || "General",
          url: newUrl,
          item_type: document.getElementById("fix-new-type").value,
          keywords: document.getElementById("fix-rule-keywords").value.trim(),
          is_ai_video: document.getElementById("fix-new-is-ai").checked,
          notes: "Added via Fix & Teach",
        }
      : null;

  if (!ids.length && !newItem) {
    setBanner("fix-port-status", "Please select at least one portfolio item (or add a new link).", "err");
    return;
  }

  const mode = document.querySelector('input[name="fix-action-mode"]:checked')?.value || "replace";
  const btn = document.getElementById("btn-submit-fix-portfolio");
  btn.disabled = true;
  btn.textContent = mode === "regenerate" ? "Regenerating & Saving Rule..." : "Fixing & Saving Rule...";

  try {
    const res = await apiFetch(`/api/jobs/${encodeURIComponent(state.selectedJob.job_id)}/fix-portfolio`, {
      method: "POST",
      body: JSON.stringify({
        portfolio_item_ids: ids,
        new_item: newItem,
        niche: document.getElementById("fix-rule-niche").value.trim(),
        keywords: document.getElementById("fix-rule-keywords").value.trim(),
        action_mode: mode,
      }),
    });
    state.selectedJob = res.job;
    if (res.usage) renderUsage(res.usage);
    renderJobDetail(res.job);
    closeModal("fix-portfolio-modal");
    showToast("Portfolio fixed and permanent routing rule learned.");
  } catch (e) {
    setBanner("fix-port-status", e.message, "err");
  } finally {
    btn.disabled = false;
    btn.textContent = "Save Rule & Fix Letter";
  }
}

// ---------------- Save Edit & Train AI ----------------

async function handleSaveAndTrain() {
  if (!state.selectedJob) return;
  const letter = document.getElementById("detail-cover-letter").value.trim();
  if (!letter) return;

  const btn = document.getElementById("btn-save-train");
  btn.disabled = true;
  btn.innerHTML = `${SVG_ICONS.sparkles} Training...`;
  try {
    const res = await apiFetch(`/api/jobs/${encodeURIComponent(state.selectedJob.job_id)}/save-and-train`, {
      method: "POST",
      body: JSON.stringify({ cover_letter: letter, summarize_with_ai: true }),
    });
    state.selectedJob = res.job;
    if (res.usage) renderUsage(res.usage);
    renderJobDetail(res.job);

    document.getElementById("train-change-summary").textContent =
      res.change_summary || "Saved edited cover letter to Training Center.";
    document.getElementById("train-rule-title").value = res.suggested_rule ? `Learned: ${state.selectedJob.niche || "Style"}` : "";
    document.getElementById("train-rule-text").value = res.suggested_rule || "";
    document.getElementById("train-result-modal").classList.remove("hidden");
    showToast("Saved edit and trained AI.");
  } catch (e) {
    showToast(`Save failed: ${e.message}`, 4500);
  } finally {
    btn.disabled = false;
    btn.innerHTML = `${SVG_ICONS.sparkles} Save Edit & Train AI`;
  }
}

// ---------------- Phase 2: Proposals & Status Tracker ----------------

function switchProposalSubView(view) {
  state.activeProposalSubView = view;
  document.querySelectorAll(".prop-view-btn").forEach((b) => b.classList.toggle("active", b.dataset.propview === view));
  document.getElementById("proposals-tracker-pane").classList.toggle("hidden", view !== "tracker");
  document.getElementById("proposals-saved-pane").classList.toggle("hidden", view !== "saved");
}

async function loadProposals() {
  const status = document.getElementById("proposals-status-filter")?.value || "all";
  const q = document.getElementById("proposals-search-input")?.value.trim() || "";
  const [propRes, savedRes] = await Promise.all([
    apiFetch(`/api/proposals?status=${encodeURIComponent(status)}&q=${encodeURIComponent(q)}`),
    apiFetch(`/api/jobs?tab=saved_applied&q=${encodeURIComponent(q)}`),
  ]);
  state.proposals = propRes.proposals || [];
  state.savedJobs = savedRes.jobs || [];
  if (propRes.sync_state) renderSyncState(propRes.sync_state);
  if (propRes.usage) renderUsage(propRes.usage);

  const note = propRes.sync_state?.proposals?.note || "";
  const banner = document.getElementById("proposals-note-banner");
  if (banner) {
    if (note) {
      banner.textContent = note;
      banner.classList.remove("hidden");
    } else {
      banner.classList.add("hidden");
    }
  }

  renderProposalsTable();
  renderSavedJobsQuickList();
}

function renderProposalsTable() {
  const tbody = document.getElementById("proposals-table-body");
  if (!tbody) return;
  if (!state.proposals.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="meta-text" style="text-align:center;padding:28px;">No tracked proposals yet. Mark a job as <strong>Applied</strong> or click <strong>Refresh Status</strong> after connecting Upwork MCP.</td></tr>`;
    return;
  }

  tbody.innerHTML = state.proposals
    .map((p) => {
      const viewedText =
        p.client_viewed === true
          ? "Client viewed"
          : p.client_viewed === false
          ? "Not viewed yet"
          : "View flag not exposed";
      const letterPreview = (p.cover_letter_sent || "").slice(0, 140);
      const links = (p.portfolio_used || "")
        .split(/[\n,]+/)
        .map((s) => s.trim())
        .filter((s) => s.startsWith("http"));

      return `
        <tr>
          <td>
            ${formatProposalBadge(p.status)}
            <div class="mt-8">
              <select class="input-field input-sm" style="width:150px;padding:3px 6px;font-size:12px;" onchange="updateProposalStatus('${escapeHtml(p.proposal_id)}', this.value)">
                <option value="sent" ${p.status === "sent" ? "selected" : ""}>Sent</option>
                <option value="viewed" ${p.status === "viewed" ? "selected" : ""}>Viewed by Client</option>
                <option value="message_received" ${p.status === "message_received" ? "selected" : ""}>Message Received</option>
                <option value="hired" ${p.status === "hired" ? "selected" : ""}>Hired</option>
                <option value="declined" ${p.status === "declined" ? "selected" : ""}>Declined / Archived</option>
              </select>
            </div>
          </td>
          <td>
            <strong>${escapeHtml(p.job_title)}</strong>
            <div class="meta-text">${escapeHtml([p.client_name, p.budget_or_rate].filter(Boolean).join(" · ") || "Upwork Proposal")}</div>
            ${p.job_id ? `<div class="mono meta-text">~02${escapeHtml(p.job_id)}</div>` : ""}
          </td>
          <td class="meta-text">
            <div>${escapeHtml(viewedText)}</div>
            ${p.last_message_at ? `<div>Last msg: ${escapeHtml(p.last_message_at.slice(0, 16))}</div>` : ""}
            <div>Updated: ${escapeHtml((p.updated_at || "").slice(0, 16).replace("T", " "))}</div>
          </td>
          <td>
            ${letterPreview ? `<div class="text-xs">${escapeHtml(letterPreview)}${(p.cover_letter_sent || "").length > 140 ? "..." : ""}</div>` : `<span class="meta-text">No letter stored</span>`}
            ${
              links.length
                ? `<div class="mt-8">${links
                    .slice(0, 2)
                    .map((u) => `<a href="#" class="green-text text-xs" style="display:block;" onclick="openExternalUrl('${escapeHtml(u)}');return false;">${escapeHtml(u.slice(0, 48))}</a>`)
                    .join("")}</div>`
                : ""
            }
          </td>
          <td>
            <div class="btn-group" style="flex-wrap:nowrap;">
              ${p.details_url ? `<button class="btn btn-outline btn-xs" onclick="openExternalUrl('${escapeHtml(p.details_url)}')">Details ${SVG_ICONS.externalLink}</button>` : ""}
              <button class="btn btn-danger-ghost btn-xs" onclick="deleteProposalItem('${escapeHtml(p.proposal_id)}')">Remove</button>
            </div>
          </td>
        </tr>`;
    })
    .join("");
}

function renderSavedJobsQuickList() {
  const box = document.getElementById("saved-jobs-quick-list");
  if (!box) return;
  if (!state.savedJobs.length) {
    box.innerHTML = `<div class="meta-text" style="padding:18px;text-align:center;">No saved or locally applied jobs yet.</div>`;
    return;
  }
  box.innerHTML = state.savedJobs
    .map(
      (j) => `
      <div class="attachment-row">
        <div style="min-width:0;flex:1;">
          <strong>${escapeHtml(j.title)}</strong>
          <span class="tag ${j.status === "applied" ? "tag-applied" : "tag-saved"}" style="margin-left:6px;">${escapeHtml(j.status)}</span>
          <div class="meta-text">${escapeHtml(j.country || "Unknown")} · ${escapeHtml(j.budget_text || "")} · ${escapeHtml(j.posted_time_bd || "")}</div>
        </div>
        <div class="btn-group">
          <button class="btn btn-primary btn-xs" onclick="openExternalUrl('${escapeHtml(j.apply_url)}')">Apply ${SVG_ICONS.externalLink}</button>
          <button class="btn btn-outline btn-xs" onclick="openExternalUrl('${escapeHtml(j.details_url)}')">Details ${SVG_ICONS.externalLink}</button>
        </div>
      </div>`
    )
    .join("");
}

window.updateProposalStatus = async function (proposalId, newStatus) {
  try {
    const res = await apiFetch(`/api/proposals/${encodeURIComponent(proposalId)}`, {
      method: "PATCH",
      body: JSON.stringify({ status: newStatus }),
    });
    if (res.usage) renderUsage(res.usage);
    await loadProposals();
    showToast(newStatus === "hired" ? "Marked Hired and captured into Training Center!" : "Proposal status updated.");
  } catch (e) {
    showToast(e.message, 4000);
  }
};

window.deleteProposalItem = async function (proposalId) {
  const res = await apiFetch(`/api/proposals/${encodeURIComponent(proposalId)}`, { method: "DELETE" });
  if (res.usage) renderUsage(res.usage);
  await loadProposals();
  showToast("Proposal removed from tracker.");
};

async function handleRefreshProposals() {
  const btn = document.getElementById("btn-refresh-proposals");
  if (btn) btn.disabled = true;
  try {
    const res = await apiFetch("/api/proposals/refresh", { method: "POST" });
    state.proposals = res.proposals || [];
    if (res.sync_state) renderSyncState(res.sync_state);
    if (res.usage) renderUsage(res.usage);
    renderProposalsTable();
    const s = res.summary || {};
    const banner = document.getElementById("proposals-note-banner");
    if (banner && s.note) {
      banner.textContent = s.note;
      banner.classList.remove("hidden");
    }
    showToast(`Proposals refreshed (${s.synced_count || 0} synced, ${(s.changes || []).length} status change(s)).`);
  } catch (e) {
    showToast(`Refresh failed: ${e.message}`, 4500);
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function triggerDailySync() {
  try {
    const res = await apiFetch("/api/sync/daily", { method: "POST" });
    if (res.sync_state) renderSyncState(res.sync_state);
    showToast("Started Upwork Account & Chat Sync ($0 local extraction)...");
  } catch (e) {
    showToast(`Sync failed: ${e.message}`, 4500);
  }
}

// ---------------- Portfolio Manager Tab ----------------

async function loadPortfolio() {
  const niche = document.getElementById("portfolio-niche-filter").value || "all";
  const q = document.getElementById("portfolio-search-input").value.trim();
  const res = await apiFetch(`/api/portfolio/items?niche=${encodeURIComponent(niche)}&q=${encodeURIComponent(q)}`);
  state.portfolioItems = res.items || [];
  state.portfolioNiches = res.niches || [];
  state.portfolioRules = res.rules || [];
  state.pastWorkLinks = res.past_work_links || [];

  const sel = document.getElementById("portfolio-niche-filter");
  const curVal = sel.value || "all";
  sel.innerHTML = `<option value="all">All Niches</option>` + state.portfolioNiches.map((n) => `<option value="${escapeHtml(n)}">${escapeHtml(n)}</option>`).join("");
  sel.value = curVal;

  document.getElementById("portfolio-items-count").textContent = String(state.portfolioItems.length);
  const plCount = document.getElementById("past-links-count");
  if (plCount) plCount.textContent = String(state.pastWorkLinks.length);
  renderPortfolioRules();
  renderPortfolioTable();
  renderPastWorkLinksTable();
}

function renderPastWorkLinksTable() {
  const tbody = document.getElementById("past-links-table-body");
  if (!tbody) return;
  if (!state.pastWorkLinks.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="meta-text" style="text-align:center;padding:22px;">No chat submission links collected yet. Click <strong>Sync Chats Now</strong> after connecting Upwork MCP to auto-extract Drive, YouTube, Frame.io, Vimeo, Dropbox, and Loom links ($0 API cost).</td></tr>`;
    return;
  }
  tbody.innerHTML = state.pastWorkLinks
    .map(
      (lk) => `
      <tr class="${lk.enabled ? "" : "disabled-item"}">
        <td>
          <strong>${escapeHtml(lk.title || lk.job_title || "Past Work Submission")}</strong>
          ${lk.is_ai_video ? `<span class="tag tag-ai" style="margin-left:5px;">AI ONLY</span>` : ""}
          <div class="meta-text" style="word-break:break-all;">${escapeHtml(lk.url)}</div>
          ${lk.context_snippet ? `<div class="meta-text" style="margin-top:3px;">"${escapeHtml(lk.context_snippet.slice(0, 140))}"</div>` : ""}
        </td>
        <td><span class="platform-pill">${escapeHtml(lk.platform || "link")}</span></td>
        <td>
          <span class="tag">${escapeHtml(lk.niche || "General")}</span>
          <div class="meta-text mt-8">${escapeHtml(lk.keywords || "")}</div>
        </td>
        <td class="meta-text">${escapeHtml(lk.client_name || "--")}</td>
        <td>
          <div class="btn-group" style="flex-wrap:nowrap;">
            <button class="btn btn-outline btn-xs" onclick="openExternalUrl('${escapeHtml(lk.url)}')">Open ${SVG_ICONS.externalLink}</button>
            <button class="btn btn-ghost btn-xs" onclick="openEditPastLinkModal(${lk.id})">Edit</button>
            <button class="btn btn-danger-ghost btn-xs" onclick="deletePastWorkLinkItem(${lk.id})">Delete</button>
          </div>
        </td>
      </tr>`
    )
    .join("");
}

window.openEditPastLinkModal = function (id) {
  const lk = state.pastWorkLinks.find((x) => x.id === id);
  if (!lk) return;
  document.getElementById("past-link-edit-id").value = String(lk.id);
  document.getElementById("past-link-title").value = lk.title || "";
  document.getElementById("past-link-niche").value = lk.niche || "";
  document.getElementById("past-link-client").value = lk.client_name || "";
  document.getElementById("past-link-keywords").value = lk.keywords || "";
  document.getElementById("past-link-is-ai").checked = !!lk.is_ai_video;
  document.getElementById("past-link-enabled").checked = !!lk.enabled;
  document.getElementById("past-link-modal").classList.remove("hidden");
};

window.deletePastWorkLinkItem = async function (id) {
  const res = await apiFetch(`/api/past-work-links/${id}`, { method: "DELETE" });
  if (res.usage) renderUsage(res.usage);
  await loadPortfolio();
  showToast("Past work link deleted.");
};

function renderPortfolioRules() {
  const box = document.getElementById("portfolio-rules-list");
  if (!state.portfolioRules.length) {
    box.innerHTML = `<div class="meta-text">No custom routing rules yet. Click <strong>Wrong Portfolio? Fix &amp; Teach</strong> on any job to create permanent routing rules.</div>`;
    return;
  }
  box.innerHTML = state.portfolioRules
    .map((r) => {
      const links = (r.portfolio_items || [])
        .map(
          (it) =>
            `<div class="icon-inline">${SVG_ICONS.arrowRight}<a href="#" onclick="openExternalUrl('${escapeHtml(it.url)}');return false;" class="green-text">${escapeHtml(it.title)}</a></div>`
        )
        .join("");
      return `
        <div class="rule-card ${r.enabled ? "" : "disabled-item"}">
          <div class="panel-header-row" style="margin-bottom:2px;">
            <strong>${escapeHtml(r.niche || "Custom Rule")}</strong>
            <div class="btn-group">
              <span class="tag">Hits: ${r.hit_count || 0}</span>
              <button class="btn btn-ghost btn-xs" onclick="togglePortfolioRule(${r.id}, ${!r.enabled})">${r.enabled ? "Disable" : "Enable"}</button>
              <button class="btn btn-danger-ghost btn-xs" onclick="deletePortfolioRule(${r.id})">Delete</button>
            </div>
          </div>
          <div class="meta-text">Keywords: <code>${escapeHtml(r.keywords || "--")}</code></div>
          <div class="text-xs">${links}</div>
        </div>`;
    })
    .join("");
}

function renderPortfolioTable() {
  const tbody = document.getElementById("portfolio-table-body");
  if (!state.portfolioItems.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="meta-text" style="text-align:center;padding:24px;">No portfolio items found.</td></tr>`;
    return;
  }
  tbody.innerHTML = state.portfolioItems
    .map(
      (it) => `
      <tr>
        <td>
          <strong>${escapeHtml(it.title)}</strong>
          ${it.is_ai_video ? `<span class="tag tag-ai" style="margin-left:5px;">AI ONLY</span>` : ""}
          <div class="meta-text">${escapeHtml(it.notes || "")}</div>
        </td>
        <td><span class="tag">${escapeHtml(it.niche)}</span></td>
        <td class="meta-text">${escapeHtml(it.item_type)}</td>
        <td class="meta-text">${escapeHtml(it.keywords)}</td>
        <td>
          <div class="btn-group" style="flex-wrap:nowrap;">
            <button class="btn btn-outline btn-xs" onclick="openExternalUrl('${escapeHtml(it.url)}')">Open ${SVG_ICONS.externalLink}</button>
            <button class="btn btn-ghost btn-xs" onclick="openEditPortfolioModal(${it.id})">Edit</button>
            <button class="btn btn-danger-ghost btn-xs" onclick="deletePortfolioItem(${it.id})">Delete</button>
          </div>
        </td>
      </tr>`
    )
    .join("");
}

window.togglePortfolioRule = async function (id, enabled) {
  await apiFetch(`/api/portfolio/rules/${id}`, { method: "PATCH", body: JSON.stringify({ enabled }) });
  await loadPortfolio();
};
window.deletePortfolioRule = async function (id) {
  const res = await apiFetch(`/api/portfolio/rules/${id}`, { method: "DELETE" });
  if (res.usage) renderUsage(res.usage);
  await loadPortfolio();
  showToast("Routing rule deleted.");
};
window.deletePortfolioItem = async function (id) {
  const res = await apiFetch(`/api/portfolio/items/${id}`, { method: "DELETE" });
  if (res.usage) renderUsage(res.usage);
  await loadPortfolio();
  showToast("Portfolio item deleted.");
};
window.openEditPortfolioModal = function (id) {
  const it = state.portfolioItems.find((x) => x.id === id);
  if (!it) return;
  document.getElementById("port-modal-title").textContent = "Edit Portfolio Item";
  document.getElementById("port-edit-id").value = String(it.id);
  document.getElementById("port-inp-title").value = it.title;
  document.getElementById("port-inp-niche").value = it.niche;
  document.getElementById("port-inp-type").value = it.item_type;
  document.getElementById("port-inp-url").value = it.url;
  document.getElementById("port-inp-keywords").value = it.keywords || "";
  document.getElementById("port-inp-notes").value = it.notes || "";
  document.getElementById("port-inp-is-ai").checked = !!it.is_ai_video;
  document.getElementById("port-modal-err").classList.add("hidden");
  document.getElementById("portfolio-item-modal").classList.remove("hidden");
};

// ---------------- Training Center Tab ----------------

function switchTrainingSubtab(sub) {
  state.activeTrainingSubtab = sub;
  document.querySelectorAll(".subtab-btn[data-subtab]").forEach((b) => b.classList.toggle("active", b.dataset.subtab === sub));
  document.getElementById("subtab-hired").classList.toggle("hidden", sub !== "hired");
  document.getElementById("subtab-style-rules").classList.toggle("hidden", sub !== "style-rules");
  document.getElementById("subtab-playbooks").classList.toggle("hidden", sub !== "playbooks");
  document.getElementById("subtab-examples").classList.toggle("hidden", sub !== "examples");
}

async function loadTrainingCenter() {
  const q =
    (state.activeTrainingSubtab === "hired"
      ? document.getElementById("hired-search-input")?.value.trim()
      : document.getElementById("examples-search-input")?.value.trim()) || "";
  const res = await apiFetch(`/api/training/overview?q=${encodeURIComponent(q)}`);
  state.styleRules = res.style_rules || [];
  state.chatLearnedRules = res.chat_learned_rules || [];
  state.playbooks = res.playbooks || [];
  state.trainingExamples = res.examples || [];
  state.hiredJobs = res.hired_jobs || [];
  state.voiceSnippets = res.voice_snippets || [];
  if (res.sync_state) renderSyncState(res.sync_state);
  if (res.usage) renderUsage(res.usage);

  renderHiredJobs();
  renderChatLearnedRules();
  renderStyleRules();
  renderPlaybooks();
  renderTrainingExamples();
  renderVoiceSnippets();
}

function renderHiredJobs() {
  const box = document.getElementById("hired-jobs-list");
  if (!box) return;
  if (!state.hiredJobs.length) {
    box.innerHTML = `<div class="meta-text" style="padding:20px;text-align:center;">No hired winning proposals captured yet. Click <strong>Sync Account &amp; Chats Now</strong> to pull hired contracts from Upwork MCP, mark a proposal as <strong>Hired</strong>, or add one manually above.</div>`;
    return;
  }
  box.innerHTML = state.hiredJobs
    .map((h) => {
      const links = (h.portfolio_links_used || "")
        .split(/[\n,]+/)
        .map((s) => s.trim())
        .filter((s) => s.startsWith("http"));
      return `
        <div class="panel-card hired-card">
          <div class="panel-header-row" style="margin-bottom:6px;">
            <div class="btn-group">
              <span class="prop-badge prop-status-hired">${SVG_ICONS.trophy} Hired Winner</span>
              <strong>${escapeHtml(h.job_title)}</strong>
              ${h.niche ? `<span class="tag">${escapeHtml(h.niche)}</span>` : ""}
              ${h.budget_or_rate ? `<span class="tag">${escapeHtml(h.budget_or_rate)}</span>` : ""}
            </div>
            <button class="btn btn-danger-ghost btn-xs" onclick="deleteHiredJobItem('${escapeHtml(h.contract_id)}')">Delete</button>
          </div>
          <div class="meta-text mb-8">
            Client: <strong>${escapeHtml(h.client_name || "Not listed")}</strong>${h.client_country ? ` (${escapeHtml(h.client_country)})` : ""} ·
            Hired: ${escapeHtml((h.hired_at || "").slice(0, 10) || "Recent")}
            ${h.keywords ? ` · Keywords: <code>${escapeHtml(h.keywords)}</code>` : ""}
          </div>
          ${
            links.length
              ? `<div class="mb-8">${links
                  .map((u) => `<a href="#" class="green-text text-xs" style="margin-right:10px;" onclick="openExternalUrl('${escapeHtml(u)}');return false;">${escapeHtml(u)}</a>`)
                  .join("")}</div>`
              : ""
          }
          ${
            h.cover_letter_sent
              ? `<div class="diff-box final-box">${escapeHtml(h.cover_letter_sent)}</div>`
              : `<div class="meta-text">No winning cover letter captured for this contract yet.</div>`
          }
        </div>`;
    })
    .join("");
}

function renderVoiceSnippets() {
  const box = document.getElementById("voice-snippets-list");
  const cnt = document.getElementById("voice-snippets-count");
  if (cnt) cnt.textContent = String(state.voiceSnippets.length);
  if (!box) return;
  if (!state.voiceSnippets.length) {
    box.innerHTML = `<div class="meta-text">No chat voice references captured yet. Run Daily Sync to extract anonymized snippets locally.</div>`;
    return;
  }
  box.innerHTML = state.voiceSnippets
    .map(
      (sn) => `
      <div class="voice-snippet-card">
        <div class="panel-header-row" style="margin-bottom:4px;">
          <span class="tag">${escapeHtml(sn.niche || "General")}</span>
          <button class="btn btn-ghost btn-xs" onclick="deleteVoiceSnippetItem(${sn.id})">Remove</button>
        </div>
        <div>"${escapeHtml(sn.text)}"</div>
      </div>`
    )
    .join("");
}

window.deleteHiredJobItem = async function (contractId) {
  const res = await apiFetch(`/api/hired-jobs/${encodeURIComponent(contractId)}`, { method: "DELETE" });
  if (res.usage) renderUsage(res.usage);
  await loadTrainingCenter();
  showToast("Hired job record deleted.");
};

window.deleteVoiceSnippetItem = async function (id) {
  await apiFetch(`/api/voice-snippets/${id}`, { method: "DELETE" });
  await loadTrainingCenter();
};

function renderChatLearnedRules() {
  const box = document.getElementById("chat-learned-rules-list");
  const cnt = document.getElementById("chat-rules-count");
  if (cnt) cnt.textContent = String(state.chatLearnedRules.length);
  if (!box) return;
  if (!state.chatLearnedRules.length) {
    box.innerHTML = `<div class="meta-text">No rules learned from AI Chat yet. Whenever you state a reusable preference in a job's AI Chat tab, it will appear here automatically.</div>`;
    return;
  }
  box.innerHTML = state.chatLearnedRules
    .map(
      (r) => `
      <div class="panel-card ${r.enabled ? "" : "disabled-item"}" style="background:var(--bg-surface);">
        <div class="panel-header-row" style="margin-bottom:4px;">
          <div class="btn-group">
            <label class="toggle-row">
              <input type="checkbox" ${r.enabled ? "checked" : ""} onchange="toggleChatLearnedRule(${r.id}, this.checked)" />
              <span class="tag">${escapeHtml(r.niche === "global" ? "Global" : r.niche)}</span>
            </label>
            <span class="meta-text">${escapeHtml((r.created_at || "").slice(0, 10))}</span>
          </div>
          <button class="btn btn-danger-ghost btn-xs" onclick="deleteChatLearnedRuleItem(${r.id})">Delete</button>
        </div>
        <div class="text-sm">${escapeHtml(r.rule_text)}</div>
        ${r.source_instruction ? `<div class="meta-text mt-8">From chat: "${escapeHtml(r.source_instruction)}"</div>` : ""}
      </div>`
    )
    .join("");
}

window.toggleChatLearnedRule = async function (id, enabled) {
  const res = await apiFetch(`/api/training/rules/${id}`, { method: "PATCH", body: JSON.stringify({ enabled }) });
  if (res.usage) renderUsage(res.usage);
  await loadTrainingCenter();
};

window.deleteChatLearnedRuleItem = async function (id) {
  const res = await apiFetch(`/api/training/rules/${id}`, { method: "DELETE" });
  if (res.usage) renderUsage(res.usage);
  await loadTrainingCenter();
  showToast("Learned chat rule deleted.");
};

function renderStyleRules() {
  const box = document.getElementById("style-rules-list");
  if (!state.styleRules.length) {
    box.innerHTML = `<div class="meta-text">No style rules configured yet.</div>`;
    return;
  }
  box.innerHTML = state.styleRules
    .map(
      (r) => `
      <div class="panel-card ${r.enabled ? "" : "disabled-item"}">
        <div class="panel-header-row" style="margin-bottom:4px;">
          <div class="btn-group">
            <label class="toggle-row">
              <input type="checkbox" ${r.enabled ? "checked" : ""} onchange="toggleStyleRule(${r.id}, this.checked)" />
              <strong>${escapeHtml(r.title)}</strong>
            </label>
            <span class="tag">${escapeHtml(r.category)}</span>
            <span class="tag">${escapeHtml(r.source)}</span>
          </div>
          <button class="btn btn-danger-ghost btn-xs" onclick="deleteStyleRule(${r.id})">Delete</button>
        </div>
        <div class="text-sm">${escapeHtml(r.rule_text)}</div>
      </div>`
    )
    .join("");
}

function renderPlaybooks() {
  const box = document.getElementById("playbooks-list");
  if (!state.playbooks.length) {
    box.innerHTML = `<div class="meta-text">No niche playbooks yet.</div>`;
    return;
  }
  box.innerHTML = state.playbooks
    .map(
      (pb) => `
      <div class="panel-card">
        <div class="panel-header-row" style="margin-bottom:4px;">
          <div class="btn-group">
            <strong>${escapeHtml(pb.title)}</strong>
            <span class="tag">${escapeHtml(pb.niche)}</span>
          </div>
          <div class="btn-group">
            <button class="btn btn-ghost btn-xs" onclick="editPlaybook(${pb.id})">Edit</button>
            <button class="btn btn-danger-ghost btn-xs" onclick="deletePlaybook(${pb.id})">Delete</button>
          </div>
        </div>
        <div class="meta-text mb-8">Keywords: <code>${escapeHtml(pb.keywords)}</code></div>
        <div class="text-sm">${escapeHtml(pb.instructions)}</div>
      </div>`
    )
    .join("");
}

function renderTrainingExamples() {
  const box = document.getElementById("training-examples-list");
  if (!state.trainingExamples.length) {
    box.innerHTML = `<div class="meta-text" style="padding:18px;text-align:center;">No edited cover letter examples yet. Edit any job's cover letter and click <strong>Save Edit &amp; Train AI</strong> to teach the app your voice.</div>`;
    return;
  }
  box.innerHTML = state.trainingExamples
    .map(
      (ex) => `
      <div class="panel-card" style="background:var(--bg-surface);">
        <div class="panel-header-row">
          <div>
            <strong>${escapeHtml(ex.job_title)}</strong>
            <span class="tag" style="margin-left:6px;">${escapeHtml(ex.niche || "General")}</span>
            <div class="meta-text mt-8">What changed: <strong>${escapeHtml(ex.change_summary || "Edited cover letter")}</strong></div>
          </div>
          <button class="btn btn-danger-ghost btn-xs" onclick="deleteTrainingExample(${ex.id})">Delete</button>
        </div>
        <div class="diff-grid">
          <div>
            <div class="field-label">Original AI Draft</div>
            <div class="diff-box">${escapeHtml(ex.original_ai_draft)}</div>
          </div>
          <div>
            <div class="field-label">Your Final Approved Letter (Used as Few-Shot Example)</div>
            <div class="diff-box final-box">${escapeHtml(ex.user_final_letter)}</div>
          </div>
        </div>
      </div>`
    )
    .join("");
}

window.toggleStyleRule = async function (id, enabled) {
  await apiFetch(`/api/training/style-rules/${id}`, { method: "PATCH", body: JSON.stringify({ enabled }) });
  await loadTrainingCenter();
};
window.deleteStyleRule = async function (id) {
  await apiFetch(`/api/training/style-rules/${id}`, { method: "DELETE" });
  await loadTrainingCenter();
  showToast("Style rule removed.");
};
window.editPlaybook = function (id) {
  const pb = state.playbooks.find((x) => x.id === id);
  if (!pb) return;
  document.getElementById("pb-edit-id").value = String(pb.id);
  document.getElementById("pb-niche").value = pb.niche;
  document.getElementById("pb-title").value = pb.title;
  document.getElementById("pb-keywords").value = pb.keywords || "";
  document.getElementById("pb-instructions").value = pb.instructions;
  document.getElementById("pb-instructions").focus();
};
window.deletePlaybook = async function (id) {
  await apiFetch(`/api/training/playbooks/${id}`, { method: "DELETE" });
  await loadTrainingCenter();
  showToast("Playbook deleted.");
};
window.deleteTrainingExample = async function (id) {
  await apiFetch(`/api/training/examples/${id}`, { method: "DELETE" });
  await loadTrainingCenter();
  showToast("Training example deleted.");
};

// ---------------- Rejected Log ----------------

async function loadRejected() {
  const stage = document.getElementById("rejected-stage-filter").value;
  const q = document.getElementById("rejected-search-input").value.trim();
  const res = await apiFetch(`/api/rejected?stage=${encodeURIComponent(stage)}&q=${encodeURIComponent(q)}`);
  state.rejected = res.rejected || [];

  const tbody = document.getElementById("rejected-table-body");
  if (!state.rejected.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="meta-text" style="text-align:center;padding:24px;">No rejected jobs logged yet.</td></tr>`;
    return;
  }

  tbody.innerHTML = state.rejected
    .map((r) => {
      const badge =
        r.stage === "local_stage1"
          ? `<span class="stage-badge stage-local">Local $0</span>`
          : `<span class="stage-badge stage-ai">Gemini AI</span>`;
      return `
        <tr>
          <td class="mono meta-text">${escapeHtml(r.posted_time_bd || "")}</td>
          <td>${badge}</td>
          <td><strong>${escapeHtml(r.title)}</strong><div class="mono meta-text">~02${escapeHtml(r.job_id)}</div></td>
          <td>${escapeHtml(r.country || "Unknown")}</td>
          <td>${escapeHtml(r.budget_text || "")}</td>
          <td>${escapeHtml(r.reject_reason)}</td>
          <td>
            <div class="btn-group" style="flex-wrap:nowrap;">
              <button class="btn btn-outline btn-xs" onclick="rescueRejectedJob('${escapeHtml(r.job_id)}', this)">${SVG_ICONS.sparkles} Rescue &amp; Analyze</button>
              <button class="btn btn-primary btn-xs" onclick="openExternalUrl('${escapeHtml(r.apply_url)}')">Apply ${SVG_ICONS.externalLink}</button>
              <button class="btn btn-ghost btn-xs" onclick="openExternalUrl('${escapeHtml(r.details_url)}')">Details ${SVG_ICONS.externalLink}</button>
            </div>
          </td>
        </tr>`;
    })
    .join("");
}

window.rescueRejectedJob = async function (jobId, btnEl) {
  if (!jobId) return;
  const origHtml = btnEl ? btnEl.innerHTML : "";
  if (btnEl) {
    btnEl.disabled = true;
    btnEl.innerHTML = `${SVG_ICONS.refresh} Analyzing...`;
  }
  try {
    const res = await apiFetch(`/api/rejected/${encodeURIComponent(jobId)}/rescue`, {
      method: "POST",
    });
    if (res.usage) renderUsage(res.usage);
    await loadRejected();
    showToast("Rescued job analyzed & moved to Job Feed!", 4500);
    if (res.job?.job_id) {
      state.selectedJobId = res.job.job_id;
      switchTab("feed");
    }
  } catch (e) {
    if (btnEl) {
      btnEl.disabled = false;
      btnEl.innerHTML = origHtml;
    }
    showToast(`Rescue failed: ${e.message}`, 5000);
  }
};

// ---------------- Settings ----------------

function populateModelDropdowns(activeModel) {
  const optionsHtml =
    state.availableModels.map((m) => `<option value="${escapeHtml(m.id)}">${escapeHtml(m.label)}</option>`).join("") +
    `<option value="__custom__">Custom Model ID...</option>`;

  const onboardSel = document.getElementById("onboard-model");
  const settingsSel = document.getElementById("settings-model-select");
  onboardSel.innerHTML = optionsHtml;
  settingsSel.innerHTML = optionsHtml;

  const isKnown = state.availableModels.some((m) => m.id === activeModel);
  if (isKnown) {
    onboardSel.value = activeModel;
    settingsSel.value = activeModel;
    document.getElementById("custom-model-wrap").classList.add("hidden");
  } else if (activeModel) {
    settingsSel.value = "__custom__";
    document.getElementById("custom-model-wrap").classList.remove("hidden");
    document.getElementById("settings-custom-model").value = activeModel;
  }
}

async function loadSettings() {
  const s = await apiFetch("/api/settings");
  populateModelDropdowns(s.gemini_model);
  document.getElementById("saved-key-badge").textContent = s.has_gemini_key ? `Saved (${s.gemini_api_key_masked})` : "Not set";
  document.getElementById("settings-api-key").value = "";
  document.getElementById("settings-mcp-json").value = JSON.stringify(s.mcp_config || {}, null, 2);
  if (s.mcp_status) renderMcpStatus(s.mcp_status);
  document.getElementById("pref-win-notify").checked = s.windows_notifications_enabled !== false;
  document.getElementById("pref-sound").checked = !!s.sound_enabled;
  document.getElementById("pref-ntfy-topic").value = s.ntfy_topic || "";
  document.getElementById("pref-tray").checked = !!s.minimize_to_tray;
  document.getElementById("pref-interval").value = s.scan_interval_minutes || 10;
  applyTheme(s.theme || "light");
  document.getElementById("pin-enabled").checked = !!s.remote_pin_enabled;
  document.getElementById("pin-lock-local").checked = !!s.lock_local_window;
  document.getElementById("pin-new-value").value = "";
  document.getElementById("settings-data-dir").textContent = s.data_dir || "";
  try {
    renderCloudSyncState(await apiFetch("/api/cloud/status"));
  } catch (_e) {}
  try {
    renderAntigravityMcpStatus(await apiFetch("/api/antigravity-mcp/status"));
  } catch (_e) {}
}

function renderAntigravityMcpStatus(st) {
  if (!st) return;
  const dot = document.getElementById("agy-mcp-dot");
  const stateEl = document.getElementById("agy-mcp-state");
  const pathEl = document.getElementById("agy-mcp-path");
  const connectBtn = document.getElementById("btn-agy-mcp-connect");
  const disconnectBtn = document.getElementById("btn-agy-mcp-disconnect");
  const snippetEl = document.getElementById("agy-mcp-snippet");
  const othersEl = document.getElementById("agy-other-agents");

  if (dot) {
    dot.className = `status-dot ${st.installed ? "dot-connected" : "dot-disconnected"}`;
  }
  if (stateEl) {
    if (st.installed && st.needs_resync) {
      stateEl.textContent = `Connected (Path Outdated — Click Update)`;
    } else if (st.installed) {
      stateEl.textContent = `Connected to Antigravity (${st.tool_count || 18} tools)`;
    } else {
      stateEl.textContent = "Not Connected";
    }
  }
  if (pathEl && st.config_path) {
    pathEl.textContent = st.config_path;
  }
  if (connectBtn) {
    connectBtn.textContent = st.installed ? (st.needs_resync ? "Update Path" : "Re-sync Config") : "Connect to Antigravity";
  }
  if (disconnectBtn) {
    disconnectBtn.classList.toggle("hidden", !st.installed);
  }
  if (snippetEl && st.config_snippet) {
    snippetEl.value = st.config_snippet;
  }

  if (othersEl && Array.isArray(st.agents)) {
    const others = st.agents.filter((a) => a.id !== "antigravity");
    othersEl.innerHTML = others
      .map((a) => {
        const badge = a.connected
          ? `<span class="tag tag-applied">Connected</span>`
          : a.detected
            ? `<span class="tag">Detected</span>`
            : `<span class="meta-text">Not detected</span>`;
        const btn = a.connected
          ? `<button type="button" class="btn btn-ghost btn-xs" onclick="toggleExternalMcpAgent('${escapeHtml(a.id)}', false)">Disconnect</button>`
          : `<button type="button" class="btn btn-outline btn-xs" onclick="toggleExternalMcpAgent('${escapeHtml(a.id)}', true)">Connect</button>`;
        return `
          <div class="agy-agent-row">
            <div style="min-width:0;flex:1;">
              <strong class="text-sm">${escapeHtml(a.name)}</strong>
              <span style="margin-left:6px;">${badge}</span>
            </div>
            ${btn}
          </div>`;
      })
      .join("");
  }
}

window.toggleExternalMcpAgent = async function (agentId, install) {
  try {
    const ep = install ? "/api/antigravity-mcp/install" : "/api/antigravity-mcp/uninstall";
    const res = await apiFetch(ep, { method: "POST", body: JSON.stringify({ agent_id: agentId }) });
    if (res.status) renderAntigravityMcpStatus(res.status);
    setBanner("agy-mcp-banner", res.message || (install ? "Connected." : "Disconnected."), "ok");
    showToast(res.message || "Updated MCP config.");
  } catch (e) {
    setBanner("agy-mcp-banner", e.message, "err");
  }
};

function getSelectedSettingsModel() {
  const sel = document.getElementById("settings-model-select").value;
  if (sel === "__custom__") return document.getElementById("settings-custom-model").value.trim() || "gemini-2.5-flash";
  return sel;
}

// ---------------- Event Bindings ----------------

function bindUIEvents() {
  document.querySelectorAll(".top-nav-btn").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.tab)));
  document.querySelectorAll(".subtab-btn[data-subtab]").forEach((b) => b.addEventListener("click", () => switchTrainingSubtab(b.dataset.subtab)));
  document.querySelectorAll(".prop-view-btn").forEach((b) => b.addEventListener("click", () => switchProposalSubView(b.dataset.propview)));

  document.querySelectorAll(".cat-filter-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      state.activeCategoryFilter = pill.dataset.category || "";
      document.querySelectorAll(".cat-filter-pill").forEach((x) => {
        x.classList.toggle("active", (x.dataset.category || "") === state.activeCategoryFilter);
      });
      loadJobs("feed");
    });
  });

  let gSearchTimer;
  document.getElementById("global-search-input").addEventListener("input", () => {
    clearTimeout(gSearchTimer);
    gSearchTimer = setTimeout(() => {
      if (state.activeTab === "feed") loadJobs("feed");
      else if (state.activeTab === "proposals") loadProposals();
    }, 220);
  });

  // Phase 2: Proposals Tracker, Daily Sync, Hired Jobs & Past Links bindings
  document.getElementById("btn-refresh-proposals").addEventListener("click", handleRefreshProposals);
  document.getElementById("proposals-status-filter").addEventListener("change", loadProposals);
  let propSearchTimer;
  document.getElementById("proposals-search-input").addEventListener("input", () => {
    clearTimeout(propSearchTimer);
    propSearchTimer = setTimeout(loadProposals, 220);
  });

  document.getElementById("btn-training-daily-sync").addEventListener("click", triggerDailySync);
  document.getElementById("btn-settings-daily-sync").addEventListener("click", triggerDailySync);
  document.getElementById("btn-portfolio-sync-chats").addEventListener("click", triggerDailySync);

  let hiredSearchTimer;
  document.getElementById("hired-search-input").addEventListener("input", () => {
    clearTimeout(hiredSearchTimer);
    hiredSearchTimer = setTimeout(loadTrainingCenter, 220);
  });

  document.getElementById("btn-add-hired-job").addEventListener("click", async () => {
    const title = document.getElementById("hired-inp-title").value.trim();
    if (!title) {
      showToast("Enter the hired job title.");
      return;
    }
    const res = await apiFetch("/api/hired-jobs", {
      method: "POST",
      body: JSON.stringify({
        job_title: title,
        niche: document.getElementById("hired-inp-niche").value.trim(),
        budget_or_rate: document.getElementById("hired-inp-budget").value.trim(),
        client_name: document.getElementById("hired-inp-client").value.trim(),
        portfolio_links_used: document.getElementById("hired-inp-links").value.trim(),
        cover_letter_sent: document.getElementById("hired-inp-letter").value.trim(),
      }),
    });
    if (res.usage) renderUsage(res.usage);
    ["hired-inp-title", "hired-inp-niche", "hired-inp-budget", "hired-inp-client", "hired-inp-links", "hired-inp-letter"].forEach(
      (id) => (document.getElementById(id).value = "")
    );
    await loadTrainingCenter();
    showToast("Winning proposal saved (highest retrieval weight).");
  });

  document.getElementById("btn-save-past-link").addEventListener("click", async () => {
    const id = document.getElementById("past-link-edit-id").value;
    if (!id) return;
    await apiFetch(`/api/past-work-links/${id}`, {
      method: "PATCH",
      body: JSON.stringify({
        title: document.getElementById("past-link-title").value.trim(),
        niche: document.getElementById("past-link-niche").value.trim() || "General",
        client_name: document.getElementById("past-link-client").value.trim(),
        keywords: document.getElementById("past-link-keywords").value.trim(),
        is_ai_video: document.getElementById("past-link-is-ai").checked,
        enabled: document.getElementById("past-link-enabled").checked,
      }),
    });
    closeModal("past-link-modal");
    await loadPortfolio();
    showToast("Past work link updated.");
  });

  document.getElementById("btn-mcp-connect").addEventListener("click", () => {
    const autoStart = state.mcp?.status !== "connected";
    openMcpWizard({ autoStart, repairMode: false });
  });
  document.getElementById("btn-settings-mcp-connect").addEventListener("click", () => {
    openMcpWizard({ autoStart: true, repairMode: false });
  });
  document.getElementById("btn-settings-mcp-repair").addEventListener("click", () => {
    openMcpWizard({ autoStart: true, repairMode: true });
  });
  document.getElementById("btn-wiz-start").addEventListener("click", () => startMcpWizard(false, false));
  document.getElementById("btn-wiz-repair").addEventListener("click", () => startMcpWizard(true, false));
  document.getElementById("btn-wiz-switch").addEventListener("click", () => startMcpWizard(true, true));
  document.getElementById("btn-wiz-cancel").addEventListener("click", async () => {
    const st = await apiFetch("/api/mcp/wizard/cancel", { method: "POST" });
    renderMcpWizardState(st);
  });
  document.getElementById("btn-settings-mcp-disconnect").addEventListener("click", async () => {
    renderMcpStatus(await apiFetch("/api/mcp/disconnect", { method: "POST" }));
    showToast("Upwork MCP disconnected.");
  });
  document.getElementById("btn-mcp-signout").addEventListener("click", async () => {
    renderMcpStatus(await apiFetch("/api/mcp/sign-out", { method: "POST" }));
    setBanner("mcp-detect-status", "Signed out and cleared ~/.mcp-auth cache. Click Sign In / Connect for any Upwork account.", "info");
    showToast("Signed out of Upwork.");
  });
  document.getElementById("settings-account-select").addEventListener("change", async (e) => {
    if (!e.target.value) return;
    const st = await apiFetch("/api/mcp/accounts/select", { method: "POST", body: JSON.stringify({ org_uid: e.target.value }) });
    renderMcpStatus(st);
    showToast(`Switched account to ${st.org_name || e.target.value}`);
  });
  document.getElementById("btn-refresh-accounts").addEventListener("click", async () => {
    try {
      const st = await apiFetch("/api/mcp/accounts/refresh", { method: "POST" });
      renderMcpStatus(st);
      setBanner("mcp-detect-status", `Loaded ${(st.accounts || []).length} account(s).`, "ok");
    } catch (e) {
      setBanner("mcp-detect-status", e.message, "err");
    }
  });

  document.getElementById("btn-scan-now").addEventListener("click", async () => {
    await apiFetch("/api/scan/now", { method: "POST" });
    showToast("Scan started...");
  });
  document.getElementById("btn-backfill").addEventListener("click", async () => {
    await apiFetch("/api/scan/backfill", { method: "POST" });
    showToast("5-Hour Backfill started...");
  });
  document.getElementById("btn-toggle-scheduler").addEventListener("click", async () => {
    const st = await apiFetch("/api/scheduler/toggle", { method: "POST" });
    renderSchedulerState(st);
    showToast(st.paused ? "Auto-scan paused." : "Auto-scan resumed.");
  });

  document.getElementById("btn-mobile-back").addEventListener("click", () => {
    document.getElementById("view-jobs").classList.remove("mobile-showing-detail");
  });
  document.getElementById("btn-open-apply").addEventListener("click", () => state.selectedJob && openExternalUrl(state.selectedJob.apply_url));
  document.getElementById("btn-open-details").addEventListener("click", () => state.selectedJob && openExternalUrl(state.selectedJob.details_url));
  document.getElementById("btn-mark-applied").addEventListener("click", () => updateSelectedStatus("applied"));
  document.getElementById("btn-mark-saved").addEventListener("click", () => updateSelectedStatus("saved"));
  document.getElementById("btn-dismiss").addEventListener("click", () => updateSelectedStatus("dismissed"));
  document.getElementById("detail-cover-letter").addEventListener("input", updateCoverLetterStats);

  document.getElementById("btn-save-train").addEventListener("click", handleSaveAndTrain);
  document.getElementById("btn-copy-letter").addEventListener("click", () => {
    copyToClipboard(document.getElementById("detail-cover-letter").value.trim(), "Cover letter copied.");
  });
  document.getElementById("btn-copy-all-screening").addEventListener("click", () => {
    if (state.selectedJob) copyToClipboard((state.selectedJob.screening_answers || []).join("\n\n"), "Screening answers copied.");
  });
  document.getElementById("btn-open-ai-chat").addEventListener("click", () => setDetailMode("chat", true));
  document.querySelectorAll(".detail-mode-tab").forEach((btn) => {
    btn.addEventListener("click", () => setDetailMode(btn.dataset.detailmode, true));
  });
  document.getElementById("btn-chat-send").addEventListener("click", () => sendJobChatMessage());
  document.getElementById("chat-input-box").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendJobChatMessage();
    }
  });
  document.querySelectorAll(".chat-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const prompt = chip.dataset.prompt || "";
      const autoSend = chip.dataset.send === "1";
      const inp = document.getElementById("chat-input-box");
      if (autoSend) {
        sendJobChatMessage(prompt);
      } else {
        inp.value = prompt;
        inp.focus();
      }
    });
  });

  document.getElementById("btn-fix-portfolio").addEventListener("click", openFixPortfolioModal);
  document.getElementById("fix-port-search").addEventListener("input", (e) => renderFixPortfolioChecklist(e.target.value));
  document.getElementById("btn-submit-fix-portfolio").addEventListener("click", submitFixPortfolio);

  document.getElementById("btn-save-suggested-rule").addEventListener("click", async () => {
    const title = document.getElementById("train-rule-title").value.trim() || "Learned Style Rule";
    const rule_text = document.getElementById("train-rule-text").value.trim();
    const category = document.getElementById("train-rule-cat").value;
    if (!rule_text) {
      showToast("Enter a style rule first.");
      return;
    }
    const res = await apiFetch("/api/training/style-rules", {
      method: "POST",
      body: JSON.stringify({ title, category, rule_text, source: "learned" }),
    });
    if (res.usage) renderUsage(res.usage);
    closeModal("train-result-modal");
    showToast("Style rule added to Training Center.");
  });

  document.getElementById("portfolio-niche-filter").addEventListener("change", loadPortfolio);
  let pSearchTimer;
  document.getElementById("portfolio-search-input").addEventListener("input", () => {
    clearTimeout(pSearchTimer);
    pSearchTimer = setTimeout(loadPortfolio, 220);
  });
  document.getElementById("btn-add-portfolio").addEventListener("click", () => {
    document.getElementById("port-modal-title").textContent = "Add Portfolio Item";
    document.getElementById("port-edit-id").value = "";
    document.getElementById("port-inp-title").value = "";
    document.getElementById("port-inp-niche").value = "";
    document.getElementById("port-inp-type").value = "folder";
    document.getElementById("port-inp-url").value = "";
    document.getElementById("port-inp-keywords").value = "";
    document.getElementById("port-inp-notes").value = "";
    document.getElementById("port-inp-is-ai").checked = false;
    document.getElementById("port-modal-err").classList.add("hidden");
    document.getElementById("portfolio-item-modal").classList.remove("hidden");
  });
  document.getElementById("btn-save-port-item").addEventListener("click", async () => {
    const editId = document.getElementById("port-edit-id").value;
    const payload = {
      title: document.getElementById("port-inp-title").value.trim(),
      niche: document.getElementById("port-inp-niche").value.trim() || "General",
      item_type: document.getElementById("port-inp-type").value,
      url: document.getElementById("port-inp-url").value.trim(),
      keywords: document.getElementById("port-inp-keywords").value.trim(),
      notes: document.getElementById("port-inp-notes").value.trim(),
      is_ai_video: document.getElementById("port-inp-is-ai").checked,
    };
    const errEl = document.getElementById("port-modal-err");
    errEl.classList.add("hidden");
    try {
      const res = editId
        ? await apiFetch(`/api/portfolio/items/${editId}`, { method: "PATCH", body: JSON.stringify(payload) })
        : await apiFetch("/api/portfolio/items", { method: "POST", body: JSON.stringify(payload) });
      if (res.usage) renderUsage(res.usage);
      closeModal("portfolio-item-modal");
      await loadPortfolio();
      showToast("Portfolio item saved.");
    } catch (e) {
      errEl.textContent = e.message;
      errEl.classList.remove("hidden");
    }
  });

  document.getElementById("btn-add-style-rule").addEventListener("click", async () => {
    const title = document.getElementById("new-rule-title").value.trim();
    const category = document.getElementById("new-rule-category").value;
    const rule_text = document.getElementById("new-rule-text").value.trim();
    if (!title || !rule_text) {
      showToast("Enter both rule title and rule instruction.");
      return;
    }
    await apiFetch("/api/training/style-rules", {
      method: "POST",
      body: JSON.stringify({ title, category, rule_text, source: "user" }),
    });
    document.getElementById("new-rule-title").value = "";
    document.getElementById("new-rule-text").value = "";
    await loadTrainingCenter();
    showToast("Style rule saved.");
  });

  document.getElementById("btn-save-playbook").addEventListener("click", async () => {
    const idVal = document.getElementById("pb-edit-id").value;
    const niche = document.getElementById("pb-niche").value.trim();
    const title = document.getElementById("pb-title").value.trim() || niche;
    const keywords = document.getElementById("pb-keywords").value.trim();
    const instructions = document.getElementById("pb-instructions").value.trim();
    if (!niche || !instructions) {
      showToast("Enter niche and instructions.");
      return;
    }
    await apiFetch("/api/training/playbooks", {
      method: "POST",
      body: JSON.stringify({ id: idVal ? parseInt(idVal, 10) : null, niche, title, keywords, instructions, enabled: true }),
    });
    ["pb-edit-id", "pb-niche", "pb-title", "pb-keywords", "pb-instructions"].forEach((id) => (document.getElementById(id).value = ""));
    await loadTrainingCenter();
    showToast("Niche playbook saved.");
  });
  document.getElementById("btn-clear-playbook").addEventListener("click", () => {
    ["pb-edit-id", "pb-niche", "pb-title", "pb-keywords", "pb-instructions"].forEach((id) => (document.getElementById(id).value = ""));
  });

  let exSearchTimer;
  document.getElementById("examples-search-input").addEventListener("input", () => {
    clearTimeout(exSearchTimer);
    exSearchTimer = setTimeout(loadTrainingCenter, 220);
  });

  let rejSearchTimer;
  document.getElementById("rejected-search-input").addEventListener("input", () => {
    clearTimeout(rejSearchTimer);
    rejSearchTimer = setTimeout(loadRejected, 220);
  });
  document.getElementById("rejected-stage-filter").addEventListener("change", loadRejected);

  document.getElementById("settings-model-select").addEventListener("change", (e) => {
    document.getElementById("custom-model-wrap").classList.toggle("hidden", e.target.value !== "__custom__");
  });
  document.getElementById("btn-save-gemini").addEventListener("click", async () => {
    const apiKey = document.getElementById("settings-api-key").value.trim();
    const model = getSelectedSettingsModel();
    const res = await apiFetch("/api/settings/gemini", { method: "POST", body: JSON.stringify({ api_key: apiKey || null, model }) });
    document.getElementById("stat-active-model").textContent = res.gemini_model;
    setBanner("gemini-test-status", `Saved. Active model: ${res.gemini_model}`, "ok");
    await loadSettings();
  });
  document.getElementById("btn-test-gemini").addEventListener("click", async () => {
    setBanner("gemini-test-status", "Testing Gemini API connection...", "info");
    try {
      const res = await apiFetch("/api/settings/gemini/test", {
        method: "POST",
        body: JSON.stringify({ api_key: document.getElementById("settings-api-key").value.trim() || null, model: getSelectedSettingsModel() }),
      });
      if (res.usage) renderUsage(res.usage);
      setBanner("gemini-test-status", `Connected to ${res.model} (Reply: "${res.reply}")`, "ok");
    } catch (e) {
      setBanner("gemini-test-status", e.message, "err");
    }
  });

  document.getElementById("btn-mcp-autodetect").addEventListener("click", async () => {
    const res = await apiFetch("/api/mcp/auto-detect", { method: "POST" });
    document.getElementById("settings-mcp-json").value = JSON.stringify(res.config, null, 2);
    setBanner("mcp-detect-status", res.message, res.found ? "ok" : "info");
  });
  document.getElementById("btn-mcp-use-official").addEventListener("click", async () => {
    const res = await apiFetch("/api/mcp/use-official", { method: "POST" });
    document.getElementById("settings-mcp-json").value = JSON.stringify(res.mcp_config, null, 2);
    setBanner("mcp-detect-status", "Reset to 1-Click Official Upwork Sign-In via mcp-remote.", "ok");
  });
  document.getElementById("btn-save-mcp-json").addEventListener("click", async () => {
    try {
      const res = await apiFetch("/api/mcp/save-json", { method: "POST", body: JSON.stringify({ raw_json: document.getElementById("settings-mcp-json").value }) });
      document.getElementById("settings-mcp-json").value = JSON.stringify(res.mcp_config, null, 2);
      setBanner("mcp-detect-status", "Custom MCP JSON saved.", "ok");
    } catch (e) {
      setBanner("mcp-detect-status", e.message, "err");
    }
  });

  // 1-Click Antigravity MCP Connector bindings
  document.getElementById("btn-agy-mcp-connect").addEventListener("click", async () => {
    const btn = document.getElementById("btn-agy-mcp-connect");
    btn.disabled = true;
    try {
      const res = await apiFetch("/api/antigravity-mcp/install", {
        method: "POST",
        body: JSON.stringify({ agent_id: "antigravity" }),
      });
      if (res.status) renderAntigravityMcpStatus(res.status);
      setBanner("agy-mcp-banner", res.message || "Connected to Antigravity MCP!", "ok");
      showToast("Connected Ash Upwork Job Hunter to Antigravity MCP!", 4500);
    } catch (e) {
      setBanner("agy-mcp-banner", e.message, "err");
    } finally {
      btn.disabled = false;
    }
  });
  document.getElementById("btn-agy-mcp-disconnect").addEventListener("click", async () => {
    try {
      const res = await apiFetch("/api/antigravity-mcp/uninstall", {
        method: "POST",
        body: JSON.stringify({ agent_id: "antigravity" }),
      });
      if (res.status) renderAntigravityMcpStatus(res.status);
      setBanner("agy-mcp-banner", res.message || "Disconnected from Antigravity MCP.", "info");
      showToast("Disconnected from Antigravity MCP.");
    } catch (e) {
      setBanner("agy-mcp-banner", e.message, "err");
    }
  });
  document.getElementById("btn-agy-mcp-test").addEventListener("click", async () => {
    const btn = document.getElementById("btn-agy-mcp-test");
    btn.disabled = true;
    setBanner("agy-mcp-banner", "Running stdio JSON-RPC initialize + tools/list handshake...", "info");
    try {
      const res = await apiFetch("/api/antigravity-mcp/test", { method: "POST" });
      if (res.ok) {
        setBanner("agy-mcp-banner", res.message, "ok");
        showToast(res.message, 4500);
      } else {
        const extra = res.stderr_tail ? ` | ${res.stderr_tail.slice(-160)}` : "";
        setBanner("agy-mcp-banner", `${res.message || "Handshake failed"}${extra}`, "err");
      }
    } catch (e) {
      setBanner("agy-mcp-banner", `Handshake test failed: ${e.message}`, "err");
    } finally {
      btn.disabled = false;
    }
  });
  document.getElementById("btn-agy-mcp-copy").addEventListener("click", () => {
    const txt = document.getElementById("agy-mcp-snippet").value || "";
    copyToClipboard(txt, "Antigravity MCP JSON snippet copied!");
  });

  document.querySelectorAll(".theme-seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => setAndSaveTheme(btn.dataset.themeValue));
  });

  document.getElementById("btn-copy-pairing-code").addEventListener("click", () => {
    const code = (state.cloudSync?.pairing_code || "").trim();
    if (!code) {
      showToast("Click Generate New Code first.");
      return;
    }
    copyToClipboard(code, `Pairing code ${code} copied!`);
  });
  document.getElementById("btn-regen-pairing-code").addEventListener("click", async () => {
    const btn = document.getElementById("btn-regen-pairing-code");
    btn.disabled = true;
    try {
      const st = await apiFetch("/api/cloud/regenerate-code", { method: "POST" });
      renderCloudSyncState(st);
      showToast(`New Pairing Code generated: ${st.pairing_code || ""}`);
    } catch (e) {
      showToast(`Could not generate code: ${e.message}`, 4500);
    } finally {
      btn.disabled = false;
    }
  });
  document.getElementById("btn-cloud-sync-now").addEventListener("click", async () => {
    const st = await apiFetch("/api/cloud/sync-now", { method: "POST" });
    renderCloudSyncState(st);
    showToast(st.last_error ? `Sync note: ${st.last_error}` : "Synced with Cloud Hub!");
  });
  document.getElementById("pref-cloud-sync-enabled").addEventListener("change", async (e) => {
    const st = await apiFetch("/api/cloud/toggle", {
      method: "POST",
      body: JSON.stringify({ enabled: e.target.checked }),
    });
    renderCloudSyncState(st);
    showToast(st.enabled ? "Cloud Sync enabled." : "Cloud Sync paused.");
  });

  document.getElementById("btn-test-sound").addEventListener("click", async () => {
    try {
      const res = await apiFetch("/api/notifications/play-sound", { method: "POST" });
      if (!res.played) playUpworkChime(true);
    } catch (_e) {
      playUpworkChime(true);
    }
  });
  document.getElementById("btn-test-win-notify").addEventListener("click", async () => {
    const btn = document.getElementById("btn-test-win-notify");
    if (btn) btn.disabled = true;
    try {
      const res = await apiFetch("/api/notifications/test", { method: "POST" });
      if (res.ok) {
        const backendLabel =
          res.backend === "winrt_powershell_toast" ? "Windows Toast" :
          res.backend === "system_tray_balloon" ? "System Tray Balloon" :
          res.backend === "in_app_sse" ? "In-App Banner" :
          (res.backend || "Notification");
        const soundNote = res.sound_played ? " + Upwork chime" : "";
        showToast(`Notification delivered via ${backendLabel}${soundNote}.`, 4500);
      } else {
        const detail = res.error || "All notification backends failed.";
        showToast(`Notification error (${res.backend || "none"}): ${detail}`, 7000);
      }
    } catch (e) {
      showToast(`Test notification failed: ${e.message}`, 6000);
    } finally {
      if (btn) btn.disabled = false;
    }
  });
  document.getElementById("btn-test-ntfy").addEventListener("click", async () => {
    const topic = document.getElementById("pref-ntfy-topic").value.trim();
    const res = await apiFetch("/api/notifications/test-ntfy", {
      method: "POST",
      body: JSON.stringify({ ntfy_topic: topic }),
    });
    showToast(res.message || (res.ok ? "Test mobile push sent." : "Enter an ntfy.sh topic first."), 4000);
  });
  document.getElementById("btn-save-prefs").addEventListener("click", async () => {
    const res = await apiFetch("/api/settings/preferences", {
      method: "POST",
      body: JSON.stringify({
        windows_notifications_enabled: document.getElementById("pref-win-notify").checked,
        sound_enabled: document.getElementById("pref-sound").checked,
        ntfy_topic: document.getElementById("pref-ntfy-topic").value.trim(),
        minimize_to_tray: document.getElementById("pref-tray").checked,
        scan_interval_minutes: parseInt(document.getElementById("pref-interval").value, 10) || 10,
        theme: state.preferences.theme || "light",
      }),
    });
    state.preferences = { ...state.preferences, ...res };
    document.getElementById("pref-ntfy-topic").value = res.ntfy_topic || "";
    applyTheme(res.theme || state.preferences.theme);
    showToast("Preferences saved.");
  });
  document.getElementById("btn-save-pin").addEventListener("click", async () => {
    try {
      const enabled = document.getElementById("pin-enabled").checked;
      await apiFetch("/api/settings/pin", {
        method: "POST",
        body: JSON.stringify({
          enabled,
          pin: document.getElementById("pin-new-value").value.trim() || null,
          lock_local_window: document.getElementById("pin-lock-local").checked,
        }),
      });
      document.getElementById("pin-new-value").value = "";
      showToast(enabled ? "Remote PIN lock enabled." : "Remote PIN lock disabled.");
    } catch (e) {
      showToast(e.message, 4000);
    }
  });

  document.getElementById("btn-install-nodejs").addEventListener("click", () => {
    openMcpWizard({ autoStart: true, repairMode: false });
  });
  document.getElementById("btn-recheck-nodejs").addEventListener("click", async () => {
    const res = await apiFetch("/api/system/environment");
    renderNodeEnvironment(res.environment);
    showToast(res.environment?.npx_available ? "Node.js detected." : "Node.js not detected yet.");
  });
  document.getElementById("stat-app-version").addEventListener("click", () => {
    switchTab("settings");
    handleCheckUpdates();
  });
  document.getElementById("btn-check-updates").addEventListener("click", handleCheckUpdates);
  document.getElementById("btn-launch-updater").addEventListener("click", async () => {
    const res = await apiFetch("/api/updates/launch-helper", { method: "POST" });
    showToast(res.message || "Launched AppUpdateHelper.");
  });

  document.getElementById("btn-run-demo").addEventListener("click", runDemoScan);
  document.getElementById("btn-empty-demo").addEventListener("click", runDemoScan);
  document.getElementById("btn-strip-demo").addEventListener("click", runDemoScan);

  document.getElementById("btn-onboard-skip").addEventListener("click", () => closeModal("onboarding-modal"));
  document.getElementById("btn-onboard-test").addEventListener("click", async () => {
    setBanner("onboard-status", "Testing key...", "info");
    try {
      const res = await apiFetch("/api/settings/gemini/test", {
        method: "POST",
        body: JSON.stringify({ api_key: document.getElementById("onboard-api-key").value.trim(), model: document.getElementById("onboard-model").value }),
      });
      setBanner("onboard-status", `Key verified on ${res.model}.`, "ok");
    } catch (e) {
      setBanner("onboard-status", e.message, "err");
    }
  });
  document.getElementById("btn-onboard-save").addEventListener("click", async () => {
    const key = document.getElementById("onboard-api-key").value.trim();
    const model = document.getElementById("onboard-model").value;
    if (!key) {
      setBanner("onboard-status", "Please enter your Gemini API key.", "err");
      return;
    }
    await apiFetch("/api/settings/gemini", { method: "POST", body: JSON.stringify({ api_key: key, model }) });
    document.getElementById("stat-active-model").textContent = model;
    closeModal("onboarding-modal");
    showToast("Gemini API key saved.");
  });

  document.getElementById("pin-unlock-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const pin = document.getElementById("pin-unlock-input").value.trim();
    const errEl = document.getElementById("pin-unlock-error");
    errEl.classList.add("hidden");
    try {
      const r = await fetch("/api/auth/unlock", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin }),
      });
      if (!r.ok) {
        const d = await r.json().catch(() => ({}));
        throw new Error(d.detail || "Incorrect PIN");
      }
      hidePinOverlay();
      document.getElementById("pin-unlock-input").value = "";
      await bootstrapData();
      connectSSE();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  });
}

async function openMcpWizard({ autoStart = false, repairMode = false } = {}) {
  document.getElementById("mcp-wizard-modal").classList.remove("hidden");
  document.getElementById("mcp-wiz-error").classList.add("hidden");
  document.getElementById("mcp-wiz-summary").textContent = "Inspecting Node.js, mcp-remote cache, and Upwork MCP endpoint...";

  try {
    const [diag, wizState] = await Promise.all([
      apiFetch("/api/mcp/wizard/diagnose"),
      apiFetch("/api/mcp/wizard/status"),
    ]);
    renderMcpWizardDiagnostics(diag);
    renderMcpWizardState(wizState);
    if (autoStart && !wizState.running) {
      const shouldRepair = repairMode || diag.recommended_action === "auto_repair";
      await startMcpWizard(shouldRepair, false);
    }
  } catch (e) {
    document.getElementById("mcp-wiz-summary").textContent = `Diagnostics failed: ${e.message}`;
  }
}

function renderMcpWizardDiagnostics(diag) {
  if (!diag) return;
  const pills = [
    diag.npx_available
      ? `<span class="wiz-pill wiz-pill-ok">${SVG_ICONS.check} Node.js ${escapeHtml(diag.node_version || "Ready")}</span>`
      : `<span class="wiz-pill wiz-pill-warn">${SVG_ICONS.alertTriangle} Node.js Missing (Auto-Install Ready)</span>`,
    diag.mcp_remote_cached
      ? `<span class="wiz-pill wiz-pill-ok">${SVG_ICONS.check} mcp-remote Cached</span>`
      : `<span class="wiz-pill">mcp-remote Not Cached Yet</span>`,
    diag.endpoint_reachable
      ? `<span class="wiz-pill wiz-pill-ok">${SVG_ICONS.check} Upwork MCP Online</span>`
      : `<span class="wiz-pill wiz-pill-err">${SVG_ICONS.alertTriangle} Upwork MCP Unreachable</span>`,
    diag.has_cached_auth
      ? `<span class="wiz-pill wiz-pill-ok">${SVG_ICONS.check} Session Cached</span>`
      : `<span class="wiz-pill">Browser OAuth Ready</span>`,
  ];
  document.getElementById("mcp-wiz-env-pills").innerHTML = pills.join("");
  document.getElementById("mcp-wiz-summary").textContent = diag.summary || "";
  if (diag.stderr_tail && diag.stderr_tail.length) {
    const logEl = document.getElementById("mcp-wiz-log");
    if (logEl && logEl.textContent === "Ready.") {
      logEl.textContent = "Recent mcp_stderr.log:\n" + diag.stderr_tail.join("\n");
    }
  }
}

function renderMcpWizardState(wiz) {
  if (!wiz) return;
  const stepsEl = document.getElementById("mcp-wiz-steps");
  const errEl = document.getElementById("mcp-wiz-error");
  const logEl = document.getElementById("mcp-wiz-log");
  const btnStart = document.getElementById("btn-wiz-start");
  const btnRepair = document.getElementById("btn-wiz-repair");
  const btnSwitch = document.getElementById("btn-wiz-switch");
  const btnCancel = document.getElementById("btn-wiz-cancel");

  const steps = wiz.steps || [];
  stepsEl.innerHTML = steps
    .map((s, idx) => {
      const iconHtml =
        s.status === "done"
          ? SVG_ICONS.check
          : s.status === "error"
          ? SVG_ICONS.x
          : s.status === "running"
          ? ""
          : String(idx + 1);
      return `
        <div class="wiz-step wiz-step-${escapeHtml(s.status || "pending")}">
          <div class="wiz-step-icon">${iconHtml}</div>
          <div class="wiz-step-body">
            <div class="wiz-step-title">${escapeHtml(s.title)}</div>
            <div class="wiz-step-detail">${escapeHtml(s.detail || "")}</div>
          </div>
        </div>`;
    })
    .join("");

  if (wiz.logs && wiz.logs.length && logEl) {
    logEl.textContent = wiz.logs.join("\n");
    logEl.scrollTop = logEl.scrollHeight;
  }

  if (wiz.error) {
    errEl.textContent = wiz.error;
    errEl.classList.remove("hidden");
  } else {
    errEl.classList.add("hidden");
  }

  const running = !!wiz.running;
  btnStart.disabled = running;
  btnRepair.disabled = running;
  btnSwitch.disabled = running;
  btnCancel.classList.toggle("hidden", !running);
  btnStart.textContent = running
    ? "Connecting..."
    : wiz.ok
    ? "Reconnect / Verify"
    : "Start 1-Click Connect";

  if (wiz.completed && wiz.ok && wiz.result?.org_name) {
    document.getElementById("mcp-wiz-summary").textContent =
      `Connected to Upwork as ${wiz.result.org_name} (${wiz.result.tools_count || 0} read-only tools ready). You can close this window and scan immediately.`;
    renderNodeEnvironment({ npx_available: true });
  }
}

async function startMcpWizard(repairMode = false, clearAuth = false) {
  document.getElementById("mcp-wiz-error").classList.add("hidden");
  try {
    const st = await apiFetch("/api/mcp/wizard/start", {
      method: "POST",
      body: JSON.stringify({ repair_mode: repairMode, clear_auth: clearAuth }),
    });
    renderMcpWizardState(st);
  } catch (e) {
    const errEl = document.getElementById("mcp-wiz-error");
    errEl.textContent = e.message;
    errEl.classList.remove("hidden");
  }
}

async function handleConnectMcp() {
  openMcpWizard({ autoStart: true, repairMode: false });
}

async function updateSelectedStatus(newStatus) {
  if (!state.selectedJob) return;
  await apiFetch(`/api/jobs/${encodeURIComponent(state.selectedJob.job_id)}`, {
    method: "PATCH",
    body: JSON.stringify({ status: newStatus }),
  });
  const labels = { applied: "Marked as Applied.", saved: "Saved.", dismissed: "Dismissed." };
  showToast(labels[newStatus] || "Updated.");
  await loadJobs(state.activeTab);
}

async function handleCheckUpdates() {
  setBanner("update-check-status", "Checking for updates...", "info");
  try {
    const res = await apiFetch("/api/updates/check");
    const el = document.getElementById("update-check-status");
    const updaterBtn = document.getElementById("btn-launch-updater");
    if (updaterBtn) updaterBtn.classList.toggle("hidden", !res.app_update_helper_installed);
    if (res.update_available) {
      el.className = "status-banner status-ok mt-10";
      el.innerHTML =
        `<strong>${escapeHtml(res.message)}</strong>` +
        (res.changelog ? `<div class="meta-text mt-8">${escapeHtml(res.changelog)}</div>` : "") +
        `<div class="btn-row mt-8"><button class="btn btn-primary btn-xs" onclick="openExternalUrl('${escapeHtml(res.download_url)}')">Download v${escapeHtml(res.latest_version)} ${SVG_ICONS.externalLink}</button></div>`;
      el.classList.remove("hidden");
    } else {
      setBanner("update-check-status", res.message || `You are up to date (v${res.current_version}).`, "ok");
    }
  } catch (e) {
    setBanner("update-check-status", `Update check failed: ${e.message}`, "err");
  }
}

async function runDemoScan() {
  setBanner("demo-status", "Running 5-job test batch through Stage 1, Stage 2 & Stage 3...", "info");
  showToast("Running sample test batch...");
  try {
    const res = await apiFetch("/api/scan/demo", { method: "POST" });
    const msg =
      `Done! Passing: ${res.passed_new} | Local Stage 1 Rejects ($0): ${res.rejected_stage1} | ` +
      `AI Stage 3 Rejects: ${res.rejected_stage3}` +
      (res.errors && res.errors.length ? ` | Note: ${res.errors[0]}` : "");
    setBanner("demo-status", msg, res.errors && res.errors.length ? "err" : "ok");
    showToast(msg, 5000);
    if (res.passed_new > 0) switchTab("feed");
    else await loadCurrentTab();
  } catch (e) {
    setBanner("demo-status", e.message, "err");
  }
}

document.addEventListener("DOMContentLoaded", initApp);
