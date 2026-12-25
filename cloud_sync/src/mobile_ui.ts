// Mobile-Optimized Upwork-Style Dark/Light Web UI served directly from Cloudflare Workers (GET /)
// Works 24/7 even when the user's Windows PC is asleep or powered off.
import { APP_ICON_DATA_URI } from "./app_icon";

export const MOBILE_UI_HTML = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>Ash Upwork Job Hunter — Mobile Cloud</title>
  <link rel="icon" type="image/png" href="${APP_ICON_DATA_URI}" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Bengali:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <script>
    (function(){
      try {
        var t = localStorage.getItem("ash_cloud_theme");
        if (t === "dark" || t === "light") document.documentElement.dataset.theme = t;
      } catch(e){}
    })();
  </script>
  <style>
    :root {
      color-scheme: light;
      --bg-page: #ffffff;
      --bg-surface: #f7f7f7;
      --bg-card: #ffffff;
      --bg-green-tint: #f2f7f2;
      --bg-green-soft: #ddf5d5;
      --text-primary: #181818;
      --text-secondary: #5e6d55;
      --border: #e4ebe4;
      --border-strong: #d0ddd0;
      --green: #14a800;
      --green-hover: #108a00;
      --green-text: #0f6f00;
      --warn-bg: #fff8e1;
      --warn-border: #f0cf65;
      --warn-text: #9a6700;
      --danger-bg: #fce8e6;
      --danger-border: #f5c2be;
      --danger-text: #c5221f;
      --blue-bg: #edf3fb;
      --blue-text: #274c77;
      --font: "Plus Jakarta Sans", "Noto Sans Bengali", system-ui, -apple-system, sans-serif;
    }
    html[data-theme="dark"] {
      color-scheme: dark;
      --bg-page: #0f1110;
      --bg-surface: #151816;
      --bg-card: #1b1f1c;
      --bg-green-tint: #162417;
      --bg-green-soft: #1b361a;
      --text-primary: #f2f5f2;
      --text-secondary: #a2b19e;
      --border: #2a312b;
      --border-strong: #39443b;
      --green: #14a800;
      --green-hover: #18bf00;
      --green-text: #7ee787;
      --warn-bg: #2b2310;
      --warn-border: #6b5316;
      --warn-text: #facc15;
      --danger-bg: #321618;
      --danger-border: #7a282d;
      --danger-text: #fca5a5;
      --blue-bg: #172538;
      --blue-text: #9ec5fe;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: var(--font);
      font-variant-numeric: tabular-nums;
      background: var(--bg-page);
      color: var(--text-primary);
      font-size: 14px;
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
      padding-bottom: 72px;
    }
    .hidden { display: none !important; }
    .topbar {
      position: sticky; top: 0; z-index: 40;
      background: var(--bg-card);
      border-bottom: 1px solid var(--border);
      padding: 10px 60px 10px 12px;
      display: flex; align-items: center; justify-content: space-between; gap: 6px;
    }
    .brand-wrap { display: flex; align-items: center; gap: 8px; min-width: 0; flex: 1; }
    .brand-logo { width: 28px; height: 28px; border-radius: 7px; flex-shrink: 0; display: block; }
    .brand { display: flex; flex-direction: column; line-height: 1.15; min-width: 0; }
    .brand-title { font-weight: 700; font-size: 14px; letter-spacing: -0.02em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .brand-sub { font-size: 9px; font-weight: 700; letter-spacing: 0.08em; color: var(--green); text-transform: uppercase; white-space: nowrap; }
    .top-actions { display: flex; align-items: center; gap: 5px; padding-right: 0; flex-shrink: 0; }
    .top-actions .btn-sm { padding: 5px 9px; font-size: 11.5px; }
    .btn {
      display: inline-flex; align-items: center; justify-content: center; gap: 5px;
      border-radius: 999px; border: 1.5px solid transparent;
      font-family: var(--font); font-size: 13px; font-weight: 600;
      padding: 6px 12px; cursor: pointer; white-space: nowrap;
    }
    .btn-primary { background: var(--green); color: #fff; }
    .btn-outline { background: transparent; border-color: var(--green); color: var(--green-text); }
    .btn-ghost { background: var(--bg-surface); border-color: var(--border-strong); color: var(--text-primary); }
    .btn-danger { background: transparent; border-color: var(--danger-border); color: var(--danger-text); }
    .btn-sm { padding: 5px 11px; font-size: 12px; }
    .btn-full { width: 100%; padding: 10px 14px; }
    .btn:disabled { opacity: 0.62; cursor: not-allowed; }
    .btn-queued { background: var(--bg-surface); border-color: var(--border-strong); color: var(--text-secondary); }
    .rescue-note { font-size: 11.5px; color: var(--warn-text); margin-top: 8px; padding: 6px 9px; background: var(--warn-bg); border: 1px solid var(--warn-border); border-radius: 8px; }
    .sync-strip {
      background: var(--bg-green-tint);
      border-bottom: 1px solid var(--border);
      padding: 7px 14px;
      display: flex; align-items: center; justify-content: space-between; gap: 8px;
      font-size: 12px; color: var(--text-secondary);
    }
    .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-right: 6px; flex-shrink: 0; }
    .dot-on { background: var(--green); }
    .dot-off { background: #df7a00; }
    .dot-pulse { background: var(--green); animation: ashPulse 1.3s ease-in-out infinite; }
    @keyframes ashPulse {
      0%, 100% { opacity: 1; transform: scale(1); }
      50% { opacity: 0.4; transform: scale(1.25); }
    }
    .scanner-bar {
      background: #141916;
      color: #f4f7f4;
      border-bottom: 1px solid #263129;
      padding: 9px 14px;
      display: flex; flex-direction: column; gap: 7px;
    }
    .scanner-bar-row {
      display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
    }
    .scanner-pills {
      display: flex; align-items: center; gap: 7px; flex-wrap: wrap;
    }
    .scanner-pill {
      display: inline-flex; align-items: center; gap: 5px;
      background: rgba(255,255,255,0.08);
      border: 1px solid rgba(255,255,255,0.14);
      border-radius: 999px;
      padding: 4px 10px;
      font-size: 12px; font-weight: 500; color: #e2eae2;
      white-space: nowrap;
    }
    .scanner-pill strong { color: #ffffff; font-weight: 700; }
    .scanner-pill-paused {
      background: rgba(250, 204, 21, 0.14);
      border-color: rgba(250, 204, 21, 0.42);
      color: #fde68a;
    }
    .scanner-pill-paused strong { color: #facc15; }
    .scanner-pill-offline {
      background: rgba(255,255,255,0.05);
      border-color: rgba(255,255,255,0.12);
      color: #a3b1a6;
    }
    .scanner-controls {
      display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
    }
    .btn-dark-ghost {
      background: rgba(255,255,255,0.09);
      border-color: rgba(255,255,255,0.2);
      color: #f4f7f4;
    }
    .scanner-offline-note {
      font-size: 11.5px;
      color: #fde68a;
      background: rgba(250, 204, 21, 0.1);
      border: 1px solid rgba(250, 204, 21, 0.28);
      border-radius: 8px;
      padding: 5px 9px;
    }
    .tabs {
      display: flex; gap: 6px; padding: 10px 14px;
      background: var(--bg-surface); border-bottom: 1px solid var(--border);
      overflow-x: auto;
    }
    .stage-filter-bar {
      display: flex; gap: 6px; padding: 8px 14px 2px;
      background: var(--bg-surface); overflow-x: auto;
    }
    .stage-chip {
      border: 1px solid var(--border-strong); background: var(--bg-card);
      color: var(--text-secondary); border-radius: 999px;
      padding: 4px 11px; font-family: var(--font); font-size: 12px; font-weight: 600;
      cursor: pointer; white-space: nowrap;
    }
    .stage-chip.active { background: var(--green); color: #fff; border-color: var(--green); }
    .tab-btn {
      border: 1px solid var(--border-strong); background: var(--bg-card);
      color: var(--text-secondary); border-radius: 999px;
      padding: 6px 13px; font-family: var(--font); font-size: 13px; font-weight: 600;
      cursor: pointer; white-space: nowrap;
    }
    .tab-btn.active { background: var(--green); color: #fff; border-color: var(--green); }
    .search-bar { padding: 10px 14px 4px; background: var(--bg-surface); }
    .input {
      width: 100%; background: var(--bg-card); color: var(--text-primary);
      border: 1.5px solid var(--border-strong); border-radius: 10px;
      padding: 9px 12px; font-family: var(--font); font-size: 14px;
    }
    .input:focus { outline: none; border-color: var(--green); }
    .list { padding: 10px 12px; display: flex; flex-direction: column; gap: 10px; background: var(--bg-surface); min-height: calc(100vh - 170px); }
    .card {
      background: var(--bg-card); border: 1px solid var(--border);
      border-radius: 14px; padding: 14px;
    }
    .card-title { font-size: 15.5px; font-weight: 600; letter-spacing: -0.02em; line-height: 1.35; margin: 6px 0 4px; font-variant-numeric: tabular-nums; }
    .meta { font-size: 12px; color: var(--text-secondary); font-variant-numeric: tabular-nums; }
    .chips { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; }
    .pill {
      display: inline-flex; align-items: center; gap: 4px;
      padding: 2px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 600;
      background: var(--bg-surface); border: 1px solid var(--border); color: var(--text-secondary);
      font-variant-numeric: tabular-nums;
    }
    .pill-blue { background: var(--blue-bg); color: var(--blue-text); border-color: transparent; }
    .pill-warn { background: var(--warn-bg); color: var(--warn-text); border-color: var(--warn-border); }
    .pill-green { background: var(--bg-green-soft); color: var(--green-text); border-color: transparent; }
    .pill-hired { background: var(--green); color: #fff; border-color: var(--green); }
    .pill-danger { background: var(--danger-bg); color: var(--danger-text); border-color: var(--danger-border); }
    .pill-cat-doc { background: #ede9fe; color: #5b21b6; border-color: #c4b5fd; font-weight: 700; }
    .pill-cat-saas { background: #e0f2fe; color: #0369a1; border-color: #7dd3fc; font-weight: 700; }
    html[data-theme="dark"] .pill-cat-doc { background: rgba(139, 92, 246, 0.24); color: #ddd6fe; border-color: rgba(167, 139, 250, 0.55); }
    html[data-theme="dark"] .pill-cat-saas { background: rgba(14, 165, 233, 0.22); color: #bae6fd; border-color: rgba(56, 189, 248, 0.55); }
    .stage-chip.cat-doc.active { background: #6d28d9; border-color: #6d28d9; color: #fff; }
    .stage-chip.cat-saas.active { background: #0284c7; border-color: #0284c7; color: #fff; }
    .card-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 10px; flex-wrap: wrap; }
    .drawer {
      position: fixed; inset: 0; z-index: 90;
      background: var(--bg-page); overflow-y: auto; padding-bottom: 32px;
    }
    .drawer-head {
      position: sticky; top: 0; z-index: 10; background: var(--bg-card);
      border-bottom: 1px solid var(--border);
      padding: 10px 62px 10px 12px;
      display: flex; align-items: center; justify-content: flex-start; gap: 8px;
      flex-wrap: nowrap; min-height: 58px;
    }
    .drawer-head .btn { padding: 7px 11px; font-size: 12.5px; flex-shrink: 0; }
    .drawer-body { padding: 14px; display: flex; flex-direction: column; gap: 12px; }
    .bangla-list { padding-left: 18px; font-size: 14.5px; line-height: 1.7; font-family: "Noto Sans Bengali", var(--font); font-variant-numeric: tabular-nums; }
    .bangla-list li { margin-bottom: 5px; }
    .note-box {
      background: var(--bg-green-tint); border-left: 3px solid var(--green);
      padding: 9px 11px; border-radius: 8px; font-size: 14px; line-height: 1.7; margin-top: 8px;
      font-family: "Noto Sans Bengali", var(--font); font-variant-numeric: tabular-nums;
    }
    .orig-desc {
      white-space: pre-wrap; word-break: break-word; overflow-wrap: anywhere;
      max-height: none; overflow: visible;
      font-size: 13.5px; line-height: 1.62;
      color: var(--text-primary); font-variant-numeric: tabular-nums;
    }
    .port-link-text { font-size: 12px; color: var(--text-secondary); word-break: break-all; margin-top: 4px; }
    .port-actions { display: flex; align-items: center; gap: 8px; margin-top: 10px; }
    .warn-box {
      background: var(--warn-bg); border: 1px solid var(--warn-border);
      border-radius: 12px; padding: 10px 12px; color: var(--warn-text); font-size: 13.5px; line-height: 1.6;
    }
    textarea.input { resize: vertical; line-height: 1.6; min-height: 160px; }
    .pair-screen {
      min-height: 100vh; background: #0f1110; color: #fff;
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      padding: 24px;
    }
    .pair-card {
      width: 100%; max-width: 390px; background: #181c19; border: 1px solid #2a312b;
      border-radius: 16px; padding: 22px; margin-top: 18px;
    }
    .pair-input {
      width: 100%; background: #0f1110; color: #fff; border: 1.5px solid #39443b;
      border-radius: 10px; padding: 12px; font-size: 18px; font-weight: 700;
      letter-spacing: 0.14em; text-align: center; text-transform: uppercase;
    }
    .pair-input:focus { outline: none; border-color: #14a800; }
    .toast {
      position: fixed; left: 16px; right: 16px; bottom: 18px; z-index: 200;
      background: #181818; color: #fff; border-left: 4px solid #14a800;
      padding: 11px 14px; border-radius: 10px; font-size: 13.5px; font-weight: 500;
      box-shadow: 0 10px 26px rgba(0,0,0,0.35);
    }
  </style>
</head>
<body>
  <!-- Web Fallback Pairing Screen (only shown if opened in a browser without mobile_token) -->
  <div id="pair-screen" class="pair-screen hidden">
    <img src="${APP_ICON_DATA_URI}" alt="Ash Upwork Job Hunter" style="width:64px;height:64px;border-radius:14px;margin-bottom:12px;" />
    <div style="font-size:22px;font-weight:700;">Ash Upwork Job Hunter</div>
    <div style="font-size:11px;font-weight:700;letter-spacing:0.12em;color:#14a800;margin-top:3px;">BY JAMIL MOLLICK · CLOUD SYNC</div>
    <div class="pair-card">
      <div style="font-weight:600;font-size:15px;margin-bottom:6px;">Enter Pairing Code from your PC</div>
      <div style="font-size:12.5px;color:#a2b19e;margin-bottom:14px;">Open Settings &rarr; Mobile Companion Pairing on your Windows PC and copy the code (e.g. ASH-4829-KX).</div>
      <input id="web-pair-input" class="pair-input" placeholder="ASH-XXXX-XX" maxlength="16" autocomplete="off" />
      <div id="web-pair-err" style="color:#fca5a5;font-size:12.5px;margin-top:8px;" class="hidden"></div>
      <button id="btn-web-pair" class="btn btn-primary btn-full" style="margin-top:14px;">Link to PC</button>
    </div>
  </div>

  <!-- Main Mobile Dashboard -->
  <div id="app-root" class="hidden">
    <header class="topbar">
      <div class="brand-wrap">
        <img class="brand-logo" src="${APP_ICON_DATA_URI}" alt="Logo" />
        <div class="brand">
          <span class="brand-title">Ash Upwork Job Hunter</span>
          <span class="brand-sub">BY JAMIL MOLLICK</span>
        </div>
      </div>
      <div class="top-actions">
        <button id="btn-theme" class="btn btn-ghost btn-sm" title="Toggle Dark/Light">Theme</button>
        <button id="btn-refresh" class="btn btn-ghost btn-sm" title="Refresh Dashboard">Refresh</button>
      </div>
    </header>

    <div class="scanner-bar" id="scanner-control-bar">
      <div class="scanner-bar-row">
        <div class="scanner-pills" id="scanner-status-pills">
          <span class="scanner-pill"><span class="dot dot-off"></span>Loading PC status...</span>
        </div>
        <div class="scanner-controls" id="scanner-action-btns"></div>
      </div>
      <div id="scanner-offline-note" class="scanner-offline-note hidden"></div>
    </div>

    <div class="tabs">
      <button class="tab-btn active" data-tab="feed">Job Feed (<span id="cnt-feed">0</span>)</button>
      <button class="tab-btn" data-tab="saved">Applied / Saved (<span id="cnt-saved">0</span>)</button>
      <button class="tab-btn" data-tab="proposals">Proposals (<span id="cnt-prop">0</span>)</button>
      <button class="tab-btn" data-tab="portfolio">Portfolio (<span id="cnt-port">0</span>)</button>
      <button class="tab-btn" data-tab="rejected">Rejected Log (<span id="cnt-rej">0</span>)</button>
    </div>

    <div class="search-bar">
      <input id="search-input" class="input" placeholder="Search jobs, Documentary, SaaS, country..." />
    </div>

    <div id="category-filter-bar" class="stage-filter-bar">
      <button class="stage-chip active" data-cat="">All (<span id="m-cat-all">0</span>)</button>
      <button class="stage-chip cat-doc" data-cat="Documentary">Documentary (<span id="m-cat-doc">0</span>)</button>
      <button class="stage-chip cat-saas" data-cat="SaaS Video">SaaS Video (<span id="m-cat-saas">0</span>)</button>
    </div>

    <div id="rejected-stage-bar" class="stage-filter-bar hidden">
      <button class="stage-chip active" data-stage="all">All Stages</button>
      <button class="stage-chip" data-stage="Stage 1">Stage 1 &middot; Local ($0)</button>
      <button class="stage-chip" data-stage="Stage 2">Stage 2</button>
      <button class="stage-chip" data-stage="Stage 3">Stage 3 &middot; Gemini AI</button>
    </div>

    <main id="content-list" class="list"></main>
  </div>

  <!-- Full-Screen Mobile Job Detail Drawer -->
  <div id="detail-drawer" class="drawer hidden">
    <div class="drawer-head">
      <button id="btn-close-drawer" class="btn btn-ghost btn-sm">&larr; Back</button>
      <button id="btn-d-apply" class="btn btn-primary btn-sm">Apply now</button>
      <button id="btn-d-details" class="btn btn-outline btn-sm">Details</button>
    </div>
    <div id="drawer-body" class="drawer-body"></div>
  </div>

  <div id="toast" class="toast hidden"></div>

  <script>
    const state = {
      token: "",
      tab: "feed",
      categoryFilter: "",
      rejectStageFilter: "all",
      pcOnline: false,
      pcStatus: { online: false, scanner_paused: false, scan_in_progress: false, next_scan_at: "", today_api_cost: 0, last_pc_sync_at: "" },
      pendingScannerAction: null,
      autoPollTimer: null,
      autoPollUntilMs: 0,
      countdownTimer: null,
      queuedRescueIds: new Set(),
      dashboard: { jobs: [], proposals: [], portfolio_items: [], rejected_jobs: [], queued_rescue_ids: [], user: {} },
      selectedJob: null,
    };

    const ICON_SPARKLES = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/><path d="M20 3v4"/><path d="M22 5h-4"/></svg>';
    const ICON_ROTATE = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>';
    const ICON_PLAY = '<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="6 3 20 12 6 21 6 3"/></svg>';
    const ICON_PAUSE = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="14" y="4" width="4" height="16" rx="1"/><rect x="6" y="4" width="4" height="16" rx="1"/></svg>';

    function getToken() {
      try {
        const params = new URLSearchParams(window.location.search);
        const qt = params.get("token");
        if (qt) {
          localStorage.setItem("ash_mobile_token", qt);
          history.replaceState({}, "", "/");
          return qt;
        }
        return localStorage.getItem("ash_mobile_token") || "";
      } catch (e) { return ""; }
    }

    function esc(s) {
      return String(s || "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
    }

    function stripWarn(s) {
      return String(s || "").replace(/^[\\u26A0\\uFE0F\\s]+/, "").trim();
    }

    function showToast(msg) {
      const el = document.getElementById("toast");
      el.textContent = msg;
      el.classList.remove("hidden");
      clearTimeout(window.__tt);
      window.__tt = setTimeout(() => el.classList.add("hidden"), 3200);
    }

    async function api(path, opts = {}) {
      const headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
      if (state.token) headers["Authorization"] = "Bearer " + state.token;
      const resp = await fetch(path, { credentials: "same-origin", ...opts, headers });
      const data = await resp.json().catch(() => ({}));
      if (resp.status === 401) {
        try { localStorage.removeItem("ash_mobile_token"); } catch(e){}
        state.token = "";
        showPairScreen();
        throw new Error("Session expired — please re-enter Pairing Code.");
      }
      if (!resp.ok) throw new Error(data.error || "Request failed");
      return data;
    }

    function showPairScreen() {
      document.getElementById("app-root").classList.add("hidden");
      document.getElementById("detail-drawer").classList.add("hidden");
      document.getElementById("pair-screen").classList.remove("hidden");
    }

    function showDashboardScreen() {
      document.getElementById("pair-screen").classList.add("hidden");
      document.getElementById("app-root").classList.remove("hidden");
    }

    function fmtPosted(iso) {
      if (!iso) return "Recent";
      const s = String(iso).trim();
      const ms = Date.parse(s);
      if (!Number.isFinite(ms) || s.indexOf("T") === -1) return s;
      const d = new Date(ms);
      let h = d.getHours();
      const m = String(d.getMinutes()).padStart(2, "0");
      const ampm = h >= 12 ? "PM" : "AM";
      h = h % 12 || 12;
      const months = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
      return months[d.getMonth()] + " " + d.getDate() + ", " + h + ":" + m + " " + ampm;
    }

    function matchCategoryAliases(query) {
      const q = String(query || "").trim().toLowerCase().replace(/\\s+/g, " ");
      const out = [];
      if (!q) return out;
      if (/^(doc|docs|docu|minidoc|mini[- ]?doc|docuseries|video essay)$/.test(q) || /docum[ae]nt[ae]?ry|docu/.test(q)) {
        out.push("Documentary");
      }
      if (/^(saas|sass|saas video|saas promo|app promo|website promo|web promo|software promo|product demo|software demo|app launch)$/.test(q) || /\\bsa+s\\b|app promo|website promo|product demo/.test(q)) {
        out.push("SaaS Video");
      }
      return out;
    }

    function parseJobEpoch(j) {
      if (!j) return 0;
      const p = j.posted_at ? Date.parse(String(j.posted_at)) : NaN;
      if (Number.isFinite(p) && String(j.posted_at).indexOf("T") !== -1) return p;
      const u = j.updated_at ? Date.parse(String(j.updated_at)) : NaN;
      return Number.isFinite(u) ? u : 0;
    }

    function switchTab(tabName) {
      state.tab = tabName || "feed";
      document.querySelectorAll(".tab-btn").forEach(x => x.classList.toggle("active", x.dataset.tab === state.tab));
      document.getElementById("category-filter-bar").classList.toggle("hidden", state.tab !== "feed" && state.tab !== "saved");
      document.getElementById("rejected-stage-bar").classList.toggle("hidden", state.tab !== "rejected");
      renderList();
      window.scrollTo({ top: 0, behavior: "auto" });
    }

    window.__ashHandleBack = function() {
      const drawer = document.getElementById("detail-drawer");
      if (drawer && !drawer.classList.contains("hidden")) {
        drawer.classList.add("hidden");
        return "handled";
      }
      if (state.tab !== "feed") {
        switchTab("feed");
        return "handled";
      }
      return "at_home";
    };

    function fmtLastSeen(iso) {
      if (!iso) return "never synced";
      const diffSec = Math.max(0, Math.floor((Date.now() - Date.parse(iso)) / 1000));
      if (diffSec < 60) return diffSec + "s ago";
      const mins = Math.floor(diffSec / 60);
      if (mins < 60) return mins + "m ago";
      const hrs = Math.floor(mins / 60);
      return hrs + "h ago";
    }

    function fmtCountdown(nextIso) {
      if (!nextIso) return "--:--";
      const ms = Date.parse(nextIso);
      if (!Number.isFinite(ms)) return "--:--";
      const sec = Math.max(0, Math.floor((ms - Date.now()) / 1000));
      const m = String(Math.floor(sec / 60)).padStart(2, "0");
      const s = String(sec % 60).padStart(2, "0");
      return m + ":" + s;
    }

    function stopAutoPoll() {
      if (state.autoPollTimer) {
        clearInterval(state.autoPollTimer);
        state.autoPollTimer = null;
      }
      state.autoPollUntilMs = 0;
    }

    function startAutoPoll(durationMs = 45000) {
      state.autoPollUntilMs = Math.max(state.autoPollUntilMs, Date.now() + durationMs);
      if (state.autoPollTimer) return;
      state.autoPollTimer = setInterval(async () => {
        if (Date.now() > state.autoPollUntilMs) {
          stopAutoPoll();
          return;
        }
        await loadDashboard(true);
      }, 5000);
    }

    function renderScannerBar() {
      const pillsEl = document.getElementById("scanner-status-pills");
      const btnsEl = document.getElementById("scanner-action-btns");
      const noteEl = document.getElementById("scanner-offline-note");
      if (!pillsEl || !btnsEl || !noteEl) return;

      const st = state.pcStatus || {};
      const online = !!st.online;
      const paused = !!st.scanner_paused;
      const scanning = !!st.scan_in_progress;
      const pending = state.pendingScannerAction;
      const costText = "$" + Number(st.today_api_cost || 0).toFixed(4);

      let mainPill = "";
      if (!online) {
        mainPill = '<span class="scanner-pill scanner-pill-offline"><span class="dot dot-off"></span>PC Offline &middot; <strong>' + esc(fmtLastSeen(st.last_pc_sync_at)) + '</strong></span>';
      } else if (scanning) {
        mainPill = '<span class="scanner-pill"><span class="dot dot-pulse"></span><strong>Scanning...</strong></span>';
      } else if (paused) {
        mainPill = '<span class="scanner-pill scanner-pill-paused"><span class="dot dot-off"></span>Next Scan <strong>PAUSED</strong></span>';
      } else {
        mainPill = '<span class="scanner-pill"><span class="dot dot-on"></span>Next Scan <strong id="m-next-scan-cd">' + esc(fmtCountdown(st.next_scan_at)) + '</strong></span>';
      }
      const costPill = '<span class="scanner-pill">Today API <strong>' + esc(costText) + '</strong></span>';
      pillsEl.innerHTML = mainPill + costPill;

      if (pending) {
        const pendingLabel =
          pending === "resume_scanner" ? "Starting PC..." :
          pending === "pause_scanner" ? "Pausing PC..." :
          "Scanning PC...";
        btnsEl.innerHTML = '<button class="btn btn-dark-ghost btn-sm" disabled>' + ICON_ROTATE + '<span>' + esc(pendingLabel) + '</span></button>';
      } else if (paused) {
        btnsEl.innerHTML = '<button class="btn btn-primary btn-sm" onclick="sendScannerCommand(\\'resume_scanner\\', { run_immediately: true })">' + ICON_PLAY + '<span>Start</span></button>';
      } else {
        btnsEl.innerHTML =
          '<button class="btn btn-dark-ghost btn-sm" onclick="sendScannerCommand(\\'pause_scanner\\', {})">' + ICON_PAUSE + '<span>Pause</span></button>' +
          '<button class="btn btn-primary btn-sm" ' + (scanning ? 'disabled' : '') + ' onclick="sendScannerCommand(\\'scan_now\\', {})">' + ICON_ROTATE + '<span>' + (scanning ? 'Scanning...' : 'Scan Now') + '</span></button>';
      }

      if (!online && pending) {
        noteEl.textContent = "PC is currently offline — command queued and will run automatically as soon as your PC comes back online.";
        noteEl.classList.remove("hidden");
      } else if (!online) {
        noteEl.textContent = "PC Offline (24/7 Cloud Active) — you can still queue Start, Pause, or Scan Now for when your PC reconnects.";
        noteEl.classList.remove("hidden");
      } else {
        noteEl.classList.add("hidden");
      }
    }

    window.sendScannerCommand = async function(actionType, payload) {
      if (state.pendingScannerAction) return;
      state.pendingScannerAction = actionType;
      renderScannerBar();
      try {
        await api("/api/mobile/action", {
          method: "POST",
          body: JSON.stringify({ action_type: actionType, job_id: "", payload: payload || {} }),
        });
        const label =
          actionType === "resume_scanner" ? "Start & Scan queued for your PC." :
          actionType === "pause_scanner" ? "Pause command queued for your PC." :
          "Scan Now queued for your PC.";
        showToast(state.pcOnline ? label : label + " Will run when PC is back online.");
        startAutoPoll(45000);
      } catch (e) {
        state.pendingScannerAction = null;
        renderScannerBar();
        showToast(e.message);
      }
    };

    async function loadDashboard(silent = false) {
      try {
        const data = await api("/api/mobile/dashboard");
        state.dashboard = data;
        showDashboardScreen();

        state.pcStatus = data.pc_status || {
          online: false,
          scanner_paused: false,
          scan_in_progress: false,
          next_scan_at: "",
          today_api_cost: 0,
          last_pc_sync_at: data.user?.last_pc_sync_at || "",
        };
        state.pcOnline = !!state.pcStatus.online;
        state.pendingScannerAction = data.pending_scanner_action || null;
        state.queuedRescueIds = new Set(Array.isArray(data.queued_rescue_ids) ? data.queued_rescue_ids : []);
        renderScannerBar();

        if (state.pendingScannerAction || state.pcStatus.scan_in_progress) {
          startAutoPoll(45000);
        } else if (silent && state.autoPollTimer) {
          stopAutoPoll();
        }

        const jobs = data.jobs || [];
        document.getElementById("cnt-feed").textContent = jobs.filter(j => j.status === "new").length;
        document.getElementById("cnt-saved").textContent = jobs.filter(j => j.status === "applied" || j.status === "saved").length;
        document.getElementById("cnt-prop").textContent = (data.proposals || []).length;
        document.getElementById("cnt-port").textContent = (data.portfolio_items || []).length;
        document.getElementById("cnt-rej").textContent = (data.rejected_jobs || []).length;

        // Notify native Android bridge of strictly APPROVED jobs only (never rejected_jobs)
        try {
          if (window.AndroidBridge && typeof window.AndroidBridge.onApprovedJobsLoaded === "function") {
            const approvedOnly = jobs
              .filter(j => j.status === "new")
              .map(j => ({
                job_id: j.job_id,
                title: j.title || "Upwork Job",
                budget: j.budget || "",
                niche: j.niche || "",
              }));
            window.AndroidBridge.onApprovedJobsLoaded(JSON.stringify(approvedOnly));
          }
        } catch (_e) {}

        renderList();
      } catch (e) {
        if (!state.token) showPairScreen();
        else if (!silent) showToast(e.message);
      }
    }

    function renderList() {
      const box = document.getElementById("content-list");
      const q = (document.getElementById("search-input").value || "").trim().toLowerCase();

      if (state.tab === "feed" || state.tab === "saved") {
        const baseItems = (state.dashboard.jobs || []).filter(j =>
          state.tab === "feed" ? j.status === "new" : (j.status === "applied" || j.status === "saved")
        );
        const catAll = baseItems.length;
        const catDoc = baseItems.filter(j => j.category === "Documentary").length;
        const catSaas = baseItems.filter(j => j.category === "SaaS Video").length;
        const elAll = document.getElementById("m-cat-all");
        const elDoc = document.getElementById("m-cat-doc");
        const elSaas = document.getElementById("m-cat-saas");
        if (elAll) elAll.textContent = catAll;
        if (elDoc) elDoc.textContent = catDoc;
        if (elSaas) elSaas.textContent = catSaas;

        let items = baseItems;
        if (state.categoryFilter) {
          items = items.filter(j => j.category === state.categoryFilter);
        }
        if (q) {
          const aliasCats = matchCategoryAliases(q);
          items = items.filter(j => {
            const hay = (j.title + " " + j.country + " " + j.niche + " " + j.budget + " " + (j.category || "") + " " + (j.description || "")).toLowerCase();
            return hay.includes(q) || (j.category && aliasCats.includes(j.category));
          });
        }
        items.sort((a, b) => parseJobEpoch(b) - parseJobEpoch(a));
        if (!items.length) {
          box.innerHTML = '<div class="card meta" style="text-align:center;padding:28px;">No jobs match this filter. Try <strong>All</strong> or pull to refresh.</div>';
          return;
        }
        box.innerHTML = items.map(j => {
          const warns = Array.isArray(j.warnings) ? j.warnings.length : 0;
          const atts = Array.isArray(j.attachments) ? j.attachments.length : 0;
          const propText = j.proposals_count ? ' \\u00b7 Proposals: ' + j.proposals_count : '';
          const catPill =
            j.category === "Documentary" ? '<span class="pill pill-cat-doc">Documentary</span>' :
            j.category === "SaaS Video" ? '<span class="pill pill-cat-saas">SaaS Video</span>' : '';
          return '<article class="card" onclick="openJob(\\'' + esc(j.job_id) + '\\')">' +
            '<div style="display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap;">' +
              '<span class="pill pill-blue">' + esc('Posted ' + fmtPosted(j.posted_at) + propText) + '</span>' +
              '<div style="display:flex;gap:5px;flex-wrap:wrap;">' +
                catPill +
                (atts ? '<span class="pill">' + atts + ' file' + (atts > 1 ? 's' : '') + '</span>' : '') +
                (warns ? '<span class="pill pill-warn">' + warns + ' warning' + (warns > 1 ? 's' : '') + '</span>' : '') +
                (j.status === "applied" ? '<span class="pill pill-green">Applied</span>' : '') +
              '</div>' +
            '</div>' +
            '<div class="card-title">' + esc(j.title) + '</div>' +
            '<div class="meta">' + esc(j.budget || "Budget N/A") + ' &middot; ' + esc(j.country || "Unknown") + (j.connects != null ? ' &middot; ' + j.connects + ' Connects' : '') + '</div>' +
            '<div class="card-foot" onclick="event.stopPropagation()">' +
              '<span class="pill">' + esc(j.niche || "General") + '</span>' +
              '<div style="display:flex;gap:6px;">' +
                '<a class="btn btn-primary btn-sm" style="text-decoration:none;" href="' + esc(j.apply_url) + '" target="_blank" rel="noopener">Apply now</a>' +
                '<button class="btn btn-ghost btn-sm" onclick="openJob(\\'' + esc(j.job_id) + '\\')">Inspect</button>' +
              '</div>' +
            '</div>' +
          '</article>';
        }).join("");
        return;
      }

      if (state.tab === "proposals") {
        let props = state.dashboard.proposals || [];
        if (q) props = props.filter(p => (p.job_title + " " + p.status).toLowerCase().includes(q));
        if (!props.length) {
          box.innerHTML = '<div class="card meta" style="text-align:center;padding:28px;">No tracked proposals synced yet.</div>';
          return;
        }
        const badgeCls = { sent: "pill", viewed: "pill pill-blue", message_received: "pill pill-green", hired: "pill pill-hired", declined: "pill pill-danger" };
        const badgeLbl = { sent: "Sent", viewed: "Viewed by Client", message_received: "Message Received", hired: "Hired", declined: "Declined / Archived" };
        box.innerHTML = props.map(p =>
          '<article class="card">' +
            '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">' +
              '<span class="' + (badgeCls[p.status] || "pill") + '">' + esc(badgeLbl[p.status] || p.status) + '</span>' +
              '<span class="meta">' + esc((p.updated_at || "").slice(0, 16).replace("T", " ")) + '</span>' +
            '</div>' +
            '<div class="card-title">' + esc(p.job_title) + '</div>' +
            (p.cover_letter_sent ? '<div class="meta" style="margin-top:6px;">' + esc(p.cover_letter_sent.slice(0, 160)) + '</div>' : '') +
          '</article>'
        ).join("");
        return;
      }

      if (state.tab === "portfolio") {
        let items = state.dashboard.portfolio_items || [];
        if (q) items = items.filter(it => (it.title + " " + it.niche + " " + it.keywords).toLowerCase().includes(q));
        if (!items.length) {
          box.innerHTML = '<div class="card meta" style="text-align:center;padding:28px;">No portfolio items synced yet.</div>';
          return;
        }
        box.innerHTML = items.map(it =>
          '<article class="card">' +
            '<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">' +
              '<span class="pill">' + esc(it.niche || "General") + '</span>' +
              (it.is_ai_video ? '<span class="pill pill-danger">AI ONLY</span>' : '<span class="meta">' + esc(it.item_type) + '</span>') +
            '</div>' +
            '<div class="card-title">' + esc(it.title) + '</div>' +
            '<div class="port-link-text">' + esc(it.url) + '</div>' +
            '<div class="port-actions">' +
              '<a class="btn btn-outline btn-sm" style="text-decoration:none;" href="' + esc(it.url) + '" target="_blank" rel="noopener">Open</a>' +
              '<button class="btn btn-primary btn-sm" data-copy-url="' + esc(it.url) + '" onclick="copyPortfolioLink(this)">Copy</button>' +
            '</div>' +
          '</article>'
        ).join("");
        return;
      }

      if (state.tab === "rejected") {
        let items = state.dashboard.rejected_jobs || [];
        if (state.rejectStageFilter !== "all") {
          items = items.filter(r => (r.reject_stage || "").toLowerCase().includes(state.rejectStageFilter.toLowerCase()));
        }
        if (q) {
          items = items.filter(r =>
            (r.title + " " + r.country + " " + r.budget + " " + r.reject_stage + " " + r.reject_reason).toLowerCase().includes(q)
          );
        }
        if (!items.length) {
          box.innerHTML = '<div class="card meta" style="text-align:center;padding:28px;">No rejected jobs match this filter. Pull to refresh after your PC runs a scan.</div>';
          return;
        }
        box.innerHTML = items.map(r => {
          const isAi = (r.reject_stage || "").toLowerCase().includes("3") || (r.reject_stage || "").toLowerCase().includes("ai");
          const pillCls = isAi ? "pill pill-danger" : "pill pill-warn";
          const rejTime = fmtPosted(r.rejected_at);
          const metaParts = [
            r.budget || "Budget N/A",
            r.country || "Unknown",
            r.connects != null ? r.connects + " Connects" : "",
            rejTime ? "Rejected " + rejTime : "",
          ].filter(Boolean);
          const openUrl = r.details_url || (r.job_id ? "https://www.upwork.com/nx/find-work/details/~02" + r.job_id : "");
          const isQueued = state.queuedRescueIds.has(r.job_id);
          const rescueBtn = isQueued
            ? '<button class="btn btn-queued btn-sm" disabled>' + ICON_ROTATE + '<span>Queued for PC...</span></button>'
            : '<button class="btn btn-outline btn-sm" onclick="rescueJob(\\'' + esc(r.job_id) + '\\')">' + ICON_SPARKLES + '<span>Rescue &amp; Analyze</span></button>';
          const offlineNote = (isQueued && !state.pcOnline)
            ? '<div class="rescue-note">PC has not synced recently — it will analyze this job automatically once back online.</div>'
            : '';
          return '<article class="card">' +
            '<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px;flex-wrap:wrap;">' +
              '<span class="' + pillCls + '" style="white-space:normal;line-height:1.35;">' + esc((r.reject_stage || "Stage 1") + " \\u00b7 " + (r.reject_reason || "Rejected")) + '</span>' +
            '</div>' +
            '<div class="card-title">' + esc(r.title) + '</div>' +
            '<div class="meta">' + esc(metaParts.join(" \\u00b7 ")) + '</div>' +
            '<div class="card-foot">' +
              '<span class="meta">~02' + esc(r.job_id) + '</span>' +
              '<div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end;">' +
                rescueBtn +
                (openUrl ? '<a class="btn btn-ghost btn-sm" style="text-decoration:none;" href="' + esc(openUrl) + '" target="_blank" rel="noopener">Open on Upwork</a>' : '') +
              '</div>' +
            '</div>' +
            offlineNote +
          '</article>';
        }).join("");
      }
    }

    window.openJob = function(jobId) {
      const job = (state.dashboard.jobs || []).find(j => j.job_id === jobId);
      if (!job) return;
      state.selectedJob = job;

      document.getElementById("btn-d-apply").onclick = () => { window.open(job.apply_url, "_blank"); };
      document.getElementById("btn-d-details").onclick = () => { window.open(job.details_url, "_blank"); };

      const warns = Array.isArray(job.warnings) ? job.warnings : [];
      const bullets = Array.isArray(job.bangla_summary) ? job.bangla_summary : [];
      const atts = Array.isArray(job.attachments) ? job.attachments : [];
      const screens = Array.isArray(job.screening_answers) ? job.screening_answers : [];

      const catChip =
        job.category === "Documentary" ? '<span class="pill pill-cat-doc">Documentary</span>' :
        job.category === "SaaS Video" ? '<span class="pill pill-cat-saas">SaaS Video</span>' : '';
      let html = '<div class="card">' +
        '<div class="card-title" style="font-size:17px;">' + esc(job.title) + '</div>' +
        '<div class="chips">' +
          catChip +
          '<span class="pill pill-blue">' + esc('Posted ' + fmtPosted(job.posted_at)) + '</span>' +
          '<span class="pill pill-blue">' + esc('Proposals: ' + (job.proposals_count || "N/A")) + '</span>' +
          '<span class="pill">' + esc(job.budget || "Budget N/A") + '</span>' +
          '<span class="pill">' + esc(job.country || "Unknown") + '</span>' +
          (job.connects != null ? '<span class="pill">' + job.connects + ' Connects</span>' : '') +
        '</div>' +
        '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:12px;">' +
          '<button class="btn btn-primary btn-sm" onclick="sendJobAction(\\'mark_applied\\')">Mark Applied</button>' +
          '<button class="btn btn-ghost btn-sm" onclick="sendJobAction(\\'save\\')">Save</button>' +
          '<button class="btn btn-danger btn-sm" onclick="sendJobAction(\\'dismiss\\')">Dismiss</button>' +
        '</div>' +
      '</div>';

      if (warns.length) {
        html += '<div class="warn-box"><strong>Warnings</strong><ul style="padding-left:18px;margin-top:4px;">' +
          warns.map(w => '<li>' + esc(stripWarn(w)) + '</li>').join("") + '</ul></div>';
      }

      html += '<div class="card"><div style="font-weight:700;margin-bottom:6px;">\\u0995\\u09be\\u099c: (Bangla Summary)</div>' +
        '<ul class="bangla-list">' + (bullets.length ? bullets.map(b => '<li>' + esc(b) + '</li>').join("") : '<li class="meta">No summary.</li>') + '</ul>' +
        (job.portfolio_note ? '<div class="note-box">' + esc(job.portfolio_note) + '</div>' : '') +
      '</div>';

      if (atts.length) {
        html += '<div class="card"><div style="font-weight:700;margin-bottom:8px;">Client Attachments (' + atts.length + ')</div>' +
          atts.map(a => '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 0;border-bottom:1px solid var(--border);">' +
            '<span style="font-size:13px;word-break:break-word;">' + esc(a.filename || "Attachment") + '</span>' +
            (a.url ? '<a class="btn btn-outline btn-sm" style="text-decoration:none;" href="' + esc(a.url) + '" target="_blank" rel="noopener">Open</a>' : '') +
          '</div>').join("") + '</div>';
      }

      html += '<div class="card">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">' +
          '<strong>Cover Letter</strong>' +
          '<div style="display:flex;gap:6px;">' +
            '<button class="btn btn-outline btn-sm" onclick="saveMobileLetter()">Save to PC</button>' +
            '<button class="btn btn-primary btn-sm" onclick="copyText(document.getElementById(\\'m-cover-letter\\').value, \\'Cover letter copied!\\')">Copy</button>' +
          '</div>' +
        '</div>' +
        '<textarea id="m-cover-letter" class="input">' + esc(job.cover_letter || "") + '</textarea>' +
      '</div>';

      html += '<div class="card">' +
        '<div style="font-weight:700;margin-bottom:8px;">Original Job Post</div>' +
        '<div class="orig-desc">' + esc(job.description || "Original job description not synced yet. Run Sync on your PC to populate.") + '</div>' +
      '</div>';

      if (screens.length) {
        html += '<div class="card"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;"><strong>Screening Answers</strong>' +
          '<button class="btn btn-outline btn-sm" onclick="copyText(state.selectedJob.screening_answers.join(\\'\\\\n\\\\n\\'), \\'Answers copied!\\')">Copy All</button></div>' +
          screens.map(s => '<div style="padding:8px;background:var(--bg-surface);border-radius:8px;margin-bottom:6px;white-space:pre-wrap;font-size:13px;">' + esc(s) + '</div>').join("") +
        '</div>';
      }

      document.getElementById("drawer-body").innerHTML = html;
      document.getElementById("detail-drawer").classList.remove("hidden");
    };

    window.copyText = async function(text, msg) {
      const val = String(text || "");
      let ok = false;
      try {
        if (window.AndroidBridge && typeof window.AndroidBridge.copyToClipboard === "function") {
          window.AndroidBridge.copyToClipboard(val);
          ok = true;
        }
      } catch (_e) {}
      if (!ok) {
        try {
          if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
            await navigator.clipboard.writeText(val);
            ok = true;
          }
        } catch (_e) {}
      }
      if (!ok) {
        try {
          const ta = document.createElement("textarea");
          ta.value = val;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.focus();
          ta.select();
          ok = document.execCommand("copy");
          ta.remove();
        } catch (_e) {}
      }
      showToast(ok ? (msg || "Copied!") : "Could not copy text.");
      return ok;
    };

    window.copyPortfolioLink = async function(btn, directUrl) {
      const url = directUrl || (btn && btn.getAttribute("data-copy-url")) || "";
      if (!url) return;
      const ok = await window.copyText(url, "Link copied!");
      if (btn && ok) {
        const orig = "Copy";
        btn.textContent = "Copied";
        btn.disabled = true;
        setTimeout(() => {
          btn.textContent = orig;
          btn.disabled = false;
        }, 1500);
      }
    };

    window.sendJobAction = async function(actionType) {
      if (!state.selectedJob) return;
      try {
        await api("/api/mobile/action", {
          method: "POST",
          body: JSON.stringify({ action_type: actionType, job_id: state.selectedJob.job_id, payload: {} }),
        });
        showToast("Synced action (" + actionType.replace("_", " ") + ") to cloud & PC queue.");
        document.getElementById("detail-drawer").classList.add("hidden");
        await loadDashboard();
      } catch (e) { showToast(e.message); }
    };

    window.rescueJob = async function(jobId) {
      if (!jobId || state.queuedRescueIds.has(jobId)) return;
      state.queuedRescueIds.add(jobId);
      renderList();
      try {
        await api("/api/mobile/action", {
          method: "POST",
          body: JSON.stringify({ action_type: "rescue_job", job_id: jobId, payload: {} }),
        });
        showToast(
          state.pcOnline
            ? "Queued for PC — Gemini Stage 3 will analyze this job shortly."
            : "Queued — your PC will analyze this job as soon as it syncs."
        );
      } catch (e) {
        state.queuedRescueIds.delete(jobId);
        renderList();
        showToast(e.message);
      }
    };

    window.saveMobileLetter = async function() {
      if (!state.selectedJob) return;
      const cl = document.getElementById("m-cover-letter").value.trim();
      try {
        await api("/api/mobile/action", {
          method: "POST",
          body: JSON.stringify({ action_type: "save_cover_letter", job_id: state.selectedJob.job_id, payload: { cover_letter: cl } }),
        });
        state.selectedJob.cover_letter = cl;
        showToast("Cover letter saved to cloud & queued for PC.");
      } catch (e) { showToast(e.message); }
    };

    document.getElementById("btn-close-drawer").addEventListener("click", () => {
      document.getElementById("detail-drawer").classList.add("hidden");
    });
    document.getElementById("btn-theme").addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = next;
      try { localStorage.setItem("ash_cloud_theme", next); } catch(e){}
    });
    document.getElementById("btn-refresh").addEventListener("click", () => loadDashboard());
    setInterval(() => {
      const cd = document.getElementById("m-next-scan-cd");
      if (cd && state.pcStatus && state.pcStatus.online && !state.pcStatus.scanner_paused && !state.pcStatus.scan_in_progress) {
        cd.textContent = fmtCountdown(state.pcStatus.next_scan_at);
      }
    }, 1000);
    document.querySelectorAll(".tab-btn").forEach(b => b.addEventListener("click", () => {
      switchTab(b.dataset.tab);
    }));
    document.querySelectorAll("#category-filter-bar .stage-chip").forEach(c => c.addEventListener("click", () => {
      state.categoryFilter = c.dataset.cat || "";
      document.querySelectorAll("#category-filter-bar .stage-chip").forEach(x => x.classList.toggle("active", (x.dataset.cat || "") === state.categoryFilter));
      renderList();
    }));
    document.querySelectorAll("#rejected-stage-bar .stage-chip").forEach(c => c.addEventListener("click", () => {
      state.rejectStageFilter = c.dataset.stage || "all";
      document.querySelectorAll("#rejected-stage-bar .stage-chip").forEach(x => x.classList.toggle("active", x.dataset.stage === state.rejectStageFilter));
      renderList();
    }));
    document.getElementById("search-input").addEventListener("input", renderList);

    document.getElementById("btn-web-pair").addEventListener("click", async () => {
      const code = (document.getElementById("web-pair-input").value || "").trim().toUpperCase();
      const err = document.getElementById("web-pair-err");
      err.classList.add("hidden");
      if (!code) { err.textContent = "Enter your Pairing Code."; err.classList.remove("hidden"); return; }
      try {
        const resp = await fetch("/api/pair/claim", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ pairing_code: code }),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "Invalid Pairing Code");
        state.token = data.mobile_token;
        try { localStorage.setItem("ash_mobile_token", data.mobile_token); } catch(e){}
        await loadDashboard();
        showToast("Linked to your PC!");
      } catch (e) {
        err.textContent = e.message;
        err.classList.remove("hidden");
      }
    });

    (async function boot() {
      state.token = getToken();
      if (!state.token) {
        // Also try HttpOnly cookie auth before falling back to pairing screen
        try {
          await loadDashboard();
          return;
        } catch (e) {
          showPairScreen();
          return;
        }
      }
      await loadDashboard();
    })();
  </script>
</body>
</html>`;
