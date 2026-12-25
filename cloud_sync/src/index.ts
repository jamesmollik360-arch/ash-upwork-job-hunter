import { MOBILE_UI_HTML } from "./mobile_ui";

export interface Env {
  DB: D1Database;
}

interface UserRow {
  user_id: string;
  pc_secret_hash: string;
  mobile_token_hash: string;
  pairing_code: string | null;
  pairing_expires_at: string | null;
  display_name: string;
  last_pc_sync_at: string;
  created_at: string;
}

const MOBILE_COOKIE = "ash_mobile_token";
const PAIRING_TTL_HOURS = 24;
const ALLOWED_ACTIONS = new Set([
  "mark_applied",
  "save",
  "dismiss",
  "request_scan",
  "save_cover_letter",
  "rescue_job",
  "pause_scanner",
  "resume_scanner",
  "scan_now",
]);
const SCANNER_CONTROL_ACTIONS = new Set([
  "pause_scanner",
  "resume_scanner",
  "scan_now",
  "request_scan",
]);
const PC_ONLINE_WINDOW_MS = 7 * 60 * 1000; // 7 minutes (matches 5-min throttled heartbeat)

let cachedJobSchemaFlags: { hasV190: boolean; hasCategory: boolean } | null = null;

async function getJobSchemaFlags(env: Env): Promise<{ hasV190: boolean; hasCategory: boolean }> {
  if (cachedJobSchemaFlags && cachedJobSchemaFlags.hasV190 && cachedJobSchemaFlags.hasCategory) {
    return cachedJobSchemaFlags;
  }
  try {
    const info = await env.DB.prepare("PRAGMA table_info(jobs)").all<{ name: string }>();
    const names = new Set((info.results || []).map((r) => String(r.name || "").toLowerCase()));
    const flags = {
      hasV190: names.has("proposals_count") && names.has("description"),
      hasCategory: names.has("category"),
    };
    if (flags.hasV190 && flags.hasCategory) {
      cachedJobSchemaFlags = flags;
    }
    return flags;
  } catch {
    return { hasV190: false, hasCategory: false };
  }
}

function sumRowsWritten(results: D1Result[] | D1Result | null | undefined): number {
  if (!results) return 0;
  const arr = Array.isArray(results) ? results : [results];
  let total = 0;
  for (const r of arr) {
    const rw = Number((r as { meta?: { rows_written?: number } })?.meta?.rows_written || 0);
    if (Number.isFinite(rw) && rw > 0) total += rw;
  }
  return total;
}

async function fetchPendingRemoteActions(env: Env, userId: string): Promise<Record<string, unknown>[]> {
  const pendingRes = await env.DB.prepare(
    `SELECT id, action_type, job_id, payload_json, created_at
     FROM remote_actions
     WHERE user_id = ? AND processed = 0
     ORDER BY id ASC LIMIT 50`
  )
    .bind(userId)
    .all<Record<string, unknown>>();

  return (pendingRes.results || []).map((r) => ({
    id: Number(r.id),
    action_type: String(r.action_type),
    job_id: String(r.job_id || ""),
    payload: safeJsonParse(r.payload_json, {}),
    created_at: String(r.created_at || ""),
  }));
}

function jsonResponse(data: unknown, status = 200, extraHeaders: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Headers": "Content-Type, Authorization",
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      ...extraHeaders,
    },
  });
}

async function sha256Hex(input: string): Promise<string> {
  const buf = new TextEncoder().encode(input);
  const hash = await crypto.subtle.digest("SHA-256", buf);
  return Array.from(new Uint8Array(hash))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function randomHex(bytes = 32): string {
  const arr = new Uint8Array(bytes);
  crypto.getRandomValues(arr);
  return Array.from(arr)
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function generatePairingCode(): string {
  const digits = "0123456789";
  const letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"; // omit confusing I/O
  const rand = new Uint8Array(6);
  crypto.getRandomValues(rand);
  const d4 = [0, 1, 2, 3].map((i) => digits[rand[i] % digits.length]).join("");
  const l2 = [4, 5].map((i) => letters[rand[i] % letters.length]).join("");
  return `ASH-${d4}-${l2}`;
}

function pairingExpiryIso(): string {
  return new Date(Date.now() + PAIRING_TTL_HOURS * 3600 * 1000).toISOString();
}

function extractBearerOrCookie(request: Request, cookieName?: string): string {
  const auth = request.headers.get("Authorization") || "";
  if (auth.toLowerCase().startsWith("bearer ")) {
    return auth.slice(7).trim();
  }
  if (cookieName) {
    const rawCookie = request.headers.get("Cookie") || "";
    for (const part of rawCookie.split(";")) {
      const [k, ...rest] = part.trim().split("=");
      if (k === cookieName) {
        return decodeURIComponent(rest.join("=").trim());
      }
    }
  }
  return "";
}

async function authenticatePc(request: Request, env: Env): Promise<UserRow | null> {
  const token = extractBearerOrCookie(request);
  if (!token) return null;
  const hash = await sha256Hex(token);
  const row = await env.DB.prepare("SELECT * FROM users WHERE pc_secret_hash = ? LIMIT 1")
    .bind(hash)
    .first<UserRow>();
  return row || null;
}

async function authenticateMobile(request: Request, env: Env): Promise<UserRow | null> {
  const token = extractBearerOrCookie(request, MOBILE_COOKIE);
  if (!token) return null;
  const hash = await sha256Hex(token);
  const row = await env.DB.prepare("SELECT * FROM users WHERE mobile_token_hash = ? LIMIT 1")
    .bind(hash)
    .first<UserRow>();
  return row || null;
}

async function allocateUniquePairingCode(env: Env): Promise<string> {
  for (let i = 0; i < 10; i++) {
    const code = generatePairingCode();
    const exists = await env.DB.prepare("SELECT 1 FROM users WHERE pairing_code = ? LIMIT 1")
      .bind(code)
      .first();
    if (!exists) return code;
  }
  return generatePairingCode();
}

function safeJsonParse(raw: unknown, fallback: unknown): unknown {
  if (typeof raw !== "string" || !raw) return fallback;
  try {
    return JSON.parse(raw);
  } catch {
    return fallback;
  }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    if (request.method === "OPTIONS") {
      return jsonResponse({ ok: true });
    }

    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";

    try {
      // 0. Health check
      if (path === "/api/health" && request.method === "GET") {
        return jsonResponse({
          ok: true,
          service: "Ash Upwork Job Hunter Cloud Sync",
          version: "1.10.0",
          time_utc: new Date().toISOString(),
        });
      }

      // 1. Mobile-optimized Upwork-style Web UI (24/7 even when PC is offline)
      if (path === "/" && request.method === "GET") {
        return new Response(MOBILE_UI_HTML, {
          status: 200,
          headers: {
            "Content-Type": "text/html; charset=utf-8",
            "Cache-Control": "no-store",
          },
        });
      }

      // 2. POST /api/pair/register — PC first-run registration
      if (path === "/api/pair/register" && request.method === "POST") {
        const body = (await request.json().catch(() => ({}))) as Record<string, unknown>;
        const displayName = String(body.display_name || "Windows PC").slice(0, 80);
        const userId = crypto.randomUUID();
        const pcToken = `pc_${randomHex(32)}`;
        const pcHash = await sha256Hex(pcToken);
        const pairingCode = await allocateUniquePairingCode(env);
        const expiresAt = pairingExpiryIso();
        const nowIso = new Date().toISOString();

        await env.DB.prepare(
          `INSERT INTO users (user_id, pc_secret_hash, mobile_token_hash, pairing_code, pairing_expires_at, display_name, last_pc_sync_at, created_at)
           VALUES (?, ?, '', ?, ?, ?, '', ?)`
        )
          .bind(userId, pcHash, pairingCode, expiresAt, displayName, nowIso)
          .run();

        return jsonResponse({
          user_id: userId,
          pc_token: pcToken,
          pairing_code: pairingCode,
          pairing_expires_at: expiresAt,
        });
      }

      // 3. POST /api/pair/regenerate — PC generates a fresh pairing code
      if (path === "/api/pair/regenerate" && request.method === "POST") {
        const user = await authenticatePc(request, env);
        if (!user) return jsonResponse({ error: "Unauthorized PC token" }, 401);

        const pairingCode = await allocateUniquePairingCode(env);
        const expiresAt = pairingExpiryIso();
        await env.DB.prepare(
          `UPDATE users SET pairing_code = ?, pairing_expires_at = ? WHERE user_id = ?`
        )
          .bind(pairingCode, expiresAt, user.user_id)
          .run();

        return jsonResponse({
          user_id: user.user_id,
          pairing_code: pairingCode,
          pairing_expires_at: expiresAt,
        });
      }

      // 4. POST /api/pair/claim — Android claims Pairing Code -> permanent mobile_token
      if (path === "/api/pair/claim" && request.method === "POST") {
        const body = (await request.json().catch(() => ({}))) as Record<string, unknown>;
        const rawCode = String(body.pairing_code || "").trim().toUpperCase();
        if (!rawCode) {
          return jsonResponse({ error: "Pairing code is required." }, 400);
        }

        const user = await env.DB.prepare("SELECT * FROM users WHERE pairing_code = ? LIMIT 1")
          .bind(rawCode)
          .first<UserRow>();
        if (!user) {
          return jsonResponse({ error: "Invalid or already-used Pairing Code." }, 404);
        }
        if (user.pairing_expires_at && Date.parse(user.pairing_expires_at) < Date.now()) {
          return jsonResponse({ error: "Pairing Code expired. Generate a new code on your PC." }, 410);
        }

        const mobileToken = `mob_${randomHex(32)}`;
        const mobileHash = await sha256Hex(mobileToken);
        // Immediately consume/expire the pairing code so it can never be reused
        await env.DB.prepare(
          `UPDATE users SET mobile_token_hash = ?, pairing_code = NULL, pairing_expires_at = '' WHERE user_id = ?`
        )
          .bind(mobileHash, user.user_id)
          .run();

        const cookieVal = `${MOBILE_COOKIE}=${encodeURIComponent(mobileToken)}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=31536000`;
        return jsonResponse(
          {
            linked: true,
            user_id: user.user_id,
            display_name: user.display_name || "Windows PC",
            mobile_token: mobileToken,
          },
          200,
          { "Set-Cookie": cookieVal }
        );
      }

      // 5. POST /api/sync/push — Delta-only PC push with no-op upsert guards & zero full-table rewrites
      if (path === "/api/sync/push" && request.method === "POST") {
        const user = await authenticatePc(request, env);
        if (!user) return jsonResponse({ error: "Unauthorized PC token" }, 401);

        const body = (await request.json().catch(() => ({}))) as Record<string, unknown>;
        const nowIso = new Date().toISOString();
        const displayName =
          typeof body.display_name === "string" && body.display_name.trim()
            ? body.display_name.trim().slice(0, 80)
            : user.display_name;

        const statements: D1PreparedStatement[] = [];
        const rejectedStatements: D1PreparedStatement[] = [];

        // Only update users.display_name when it genuinely changed (never rewrite last_pc_sync_at on users)
        if (displayName && displayName !== (user.display_name || "")) {
          statements.push(
            env.DB.prepare(
              "UPDATE users SET display_name = ? WHERE user_id = ? AND COALESCE(display_name, '') != ?"
            ).bind(displayName, user.user_id, displayName)
          );
        }

        // Single-row pc_status upsert only when explicitly provided in push payload
        const pcStatusBody =
          body.pc_status && typeof body.pc_status === "object"
            ? (body.pc_status as Record<string, unknown>)
            : null;
        if (pcStatusBody) {
          const pausedInt = pcStatusBody.scanner_paused ? 1 : 0;
          const scanningInt = pcStatusBody.scan_in_progress ? 1 : 0;
          const nextScanAt = String(pcStatusBody.next_scan_at || "").trim();
          const apiCost = Number(pcStatusBody.today_api_cost || 0) || 0;
          statements.push(
            env.DB.prepare(
              `INSERT INTO pc_status (
                user_id, scanner_paused, scan_in_progress, next_scan_at, today_api_cost, updated_at
              ) VALUES (?, ?, ?, ?, ?, ?)
              ON CONFLICT(user_id) DO UPDATE SET
                scanner_paused=excluded.scanner_paused,
                scan_in_progress=excluded.scan_in_progress,
                next_scan_at=excluded.next_scan_at,
                today_api_cost=excluded.today_api_cost,
                updated_at=excluded.updated_at`
            ).bind(user.user_id, pausedInt, scanningInt, nextScanAt, apiCost, nowIso)
          );
        }

        // Explicit job deletions
        const deletedJobIds = Array.isArray(body.deleted_job_ids)
          ? (body.deleted_job_ids as unknown[]).map((x) => String(x || "").trim()).filter(Boolean)
          : [];
        for (const delId of deletedJobIds.slice(0, 100)) {
          statements.push(
            env.DB.prepare("DELETE FROM jobs WHERE user_id = ? AND job_id = ?").bind(user.user_id, delId)
          );
        }

        // Delta jobs with no-op WHERE guard (identical content never triggers a D1 write)
        const jobs = Array.isArray(body.jobs) ? (body.jobs as Record<string, unknown>[]) : [];
        const schemaFlags = jobs.length > 0 ? await getJobSchemaFlags(env) : { hasV190: false, hasCategory: false };
        const rescuedIdsToClean = new Set<string>();
        for (const j of jobs.slice(0, 200)) {
          const jobId = String(j.job_id || "").trim();
          if (!jobId) continue;
          const title = String(j.title || "Upwork Job");
          const budget = String(j.budget || "");
          const niche = String(j.niche || "");
          const country = String(j.country || "Unknown");
          const connects = j.connects != null ? Number(j.connects) : null;
          const warningsJson = JSON.stringify(j.warnings ?? []);
          const banglaSummary = JSON.stringify(j.bangla_summary ?? []);
          const portfolioNote = String(j.portfolio_note || "");
          const coverLetter = String(j.cover_letter || "");
          const screeningJson = JSON.stringify(j.screening_answers ?? []);
          const attachmentsJson = JSON.stringify(j.attachments ?? []);
          const applyUrl = String(j.apply_url || "");
          const detailsUrl = String(j.details_url || "");
          const status = String(j.status || "new");
          const postedAt = String(j.posted_at || "");
          const proposalsCount = String(j.proposals_count || "");
          const description = String(j.description || "");
          const category = String(j.category || "");
          const updatedAt = String(j.updated_at || nowIso);

          if (schemaFlags.hasV190 && schemaFlags.hasCategory) {
            statements.push(
              env.DB.prepare(
                `INSERT INTO jobs (
                  user_id, job_id, title, budget, niche, country, connects,
                  warnings_json, bangla_summary, portfolio_note, cover_letter,
                  screening_answers_json, attachments_json, apply_url, details_url,
                  status, posted_at, proposals_count, description, category, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, job_id) DO UPDATE SET
                  title=excluded.title,
                  budget=excluded.budget,
                  niche=excluded.niche,
                  country=excluded.country,
                  connects=excluded.connects,
                  warnings_json=excluded.warnings_json,
                  bangla_summary=excluded.bangla_summary,
                  portfolio_note=excluded.portfolio_note,
                  cover_letter=excluded.cover_letter,
                  screening_answers_json=excluded.screening_answers_json,
                  attachments_json=excluded.attachments_json,
                  apply_url=excluded.apply_url,
                  details_url=excluded.details_url,
                  status=excluded.status,
                  posted_at=excluded.posted_at,
                  proposals_count=excluded.proposals_count,
                  description=excluded.description,
                  category=excluded.category,
                  updated_at=excluded.updated_at
                WHERE
                  jobs.title != excluded.title OR
                  jobs.budget != excluded.budget OR
                  jobs.niche != excluded.niche OR
                  jobs.country != excluded.country OR
                  COALESCE(jobs.connects, -1) != COALESCE(excluded.connects, -1) OR
                  jobs.warnings_json != excluded.warnings_json OR
                  jobs.bangla_summary != excluded.bangla_summary OR
                  jobs.portfolio_note != excluded.portfolio_note OR
                  jobs.cover_letter != excluded.cover_letter OR
                  jobs.screening_answers_json != excluded.screening_answers_json OR
                  jobs.attachments_json != excluded.attachments_json OR
                  jobs.apply_url != excluded.apply_url OR
                  jobs.details_url != excluded.details_url OR
                  jobs.status != excluded.status OR
                  jobs.posted_at != excluded.posted_at OR
                  COALESCE(jobs.proposals_count, '') != excluded.proposals_count OR
                  COALESCE(jobs.description, '') != excluded.description OR
                  COALESCE(jobs.category, '') != excluded.category`
              ).bind(
                user.user_id,
                jobId,
                title,
                budget,
                niche,
                country,
                connects,
                warningsJson,
                banglaSummary,
                portfolioNote,
                coverLetter,
                screeningJson,
                attachmentsJson,
                applyUrl,
                detailsUrl,
                status,
                postedAt,
                proposalsCount,
                description,
                category,
                updatedAt
              )
            );
          } else if (schemaFlags.hasV190) {
            statements.push(
              env.DB.prepare(
                `INSERT INTO jobs (
                  user_id, job_id, title, budget, niche, country, connects,
                  warnings_json, bangla_summary, portfolio_note, cover_letter,
                  screening_answers_json, attachments_json, apply_url, details_url,
                  status, posted_at, proposals_count, description, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, job_id) DO UPDATE SET
                  title=excluded.title,
                  budget=excluded.budget,
                  niche=excluded.niche,
                  country=excluded.country,
                  connects=excluded.connects,
                  warnings_json=excluded.warnings_json,
                  bangla_summary=excluded.bangla_summary,
                  portfolio_note=excluded.portfolio_note,
                  cover_letter=excluded.cover_letter,
                  screening_answers_json=excluded.screening_answers_json,
                  attachments_json=excluded.attachments_json,
                  apply_url=excluded.apply_url,
                  details_url=excluded.details_url,
                  status=excluded.status,
                  posted_at=excluded.posted_at,
                  proposals_count=excluded.proposals_count,
                  description=excluded.description,
                  updated_at=excluded.updated_at
                WHERE
                  jobs.title != excluded.title OR
                  jobs.budget != excluded.budget OR
                  jobs.niche != excluded.niche OR
                  jobs.country != excluded.country OR
                  COALESCE(jobs.connects, -1) != COALESCE(excluded.connects, -1) OR
                  jobs.warnings_json != excluded.warnings_json OR
                  jobs.bangla_summary != excluded.bangla_summary OR
                  jobs.portfolio_note != excluded.portfolio_note OR
                  jobs.cover_letter != excluded.cover_letter OR
                  jobs.screening_answers_json != excluded.screening_answers_json OR
                  jobs.attachments_json != excluded.attachments_json OR
                  jobs.apply_url != excluded.apply_url OR
                  jobs.details_url != excluded.details_url OR
                  jobs.status != excluded.status OR
                  jobs.posted_at != excluded.posted_at OR
                  COALESCE(jobs.proposals_count, '') != excluded.proposals_count OR
                  COALESCE(jobs.description, '') != excluded.description`
              ).bind(
                user.user_id,
                jobId,
                title,
                budget,
                niche,
                country,
                connects,
                warningsJson,
                banglaSummary,
                portfolioNote,
                coverLetter,
                screeningJson,
                attachmentsJson,
                applyUrl,
                detailsUrl,
                status,
                postedAt,
                proposalsCount,
                description,
                updatedAt
              )
            );
          } else {
            statements.push(
              env.DB.prepare(
                `INSERT INTO jobs (
                  user_id, job_id, title, budget, niche, country, connects,
                  warnings_json, bangla_summary, portfolio_note, cover_letter,
                  screening_answers_json, attachments_json, apply_url, details_url,
                  status, posted_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, job_id) DO UPDATE SET
                  title=excluded.title,
                  budget=excluded.budget,
                  niche=excluded.niche,
                  country=excluded.country,
                  connects=excluded.connects,
                  warnings_json=excluded.warnings_json,
                  bangla_summary=excluded.bangla_summary,
                  portfolio_note=excluded.portfolio_note,
                  cover_letter=excluded.cover_letter,
                  screening_answers_json=excluded.screening_answers_json,
                  attachments_json=excluded.attachments_json,
                  apply_url=excluded.apply_url,
                  details_url=excluded.details_url,
                  status=excluded.status,
                  posted_at=excluded.posted_at,
                  updated_at=excluded.updated_at
                WHERE
                  jobs.title != excluded.title OR
                  jobs.budget != excluded.budget OR
                  jobs.niche != excluded.niche OR
                  jobs.country != excluded.country OR
                  COALESCE(jobs.connects, -1) != COALESCE(excluded.connects, -1) OR
                  jobs.warnings_json != excluded.warnings_json OR
                  jobs.bangla_summary != excluded.bangla_summary OR
                  jobs.portfolio_note != excluded.portfolio_note OR
                  jobs.cover_letter != excluded.cover_letter OR
                  jobs.screening_answers_json != excluded.screening_answers_json OR
                  jobs.attachments_json != excluded.attachments_json OR
                  jobs.apply_url != excluded.apply_url OR
                  jobs.details_url != excluded.details_url OR
                  jobs.status != excluded.status OR
                  jobs.posted_at != excluded.posted_at`
              ).bind(
                user.user_id,
                jobId,
                title,
                budget,
                niche,
                country,
                connects,
                warningsJson,
                banglaSummary,
                portfolioNote,
                coverLetter,
                screeningJson,
                attachmentsJson,
                applyUrl,
                detailsUrl,
                status,
                postedAt,
                updatedAt
              )
            );
          }
          if (j.rescued === true) {
            rescuedIdsToClean.add(jobId);
          }
        }

        // Explicit proposal deletions + delta proposals with no-op WHERE guard
        const deletedProposalIds = Array.isArray(body.deleted_proposal_ids)
          ? (body.deleted_proposal_ids as unknown[]).map((x) => String(x || "").trim()).filter(Boolean)
          : [];
        for (const delPropId of deletedProposalIds.slice(0, 100)) {
          statements.push(
            env.DB.prepare("DELETE FROM proposals WHERE user_id = ? AND proposal_id = ?").bind(
              user.user_id,
              delPropId
            )
          );
        }

        const proposals = Array.isArray(body.proposals) ? (body.proposals as Record<string, unknown>[]) : [];
        for (const p of proposals.slice(0, 150)) {
          const propId = String(p.proposal_id || "").trim();
          if (!propId) continue;
          const jobId = String(p.job_id || "");
          const jobTitle = String(p.job_title || "Proposal");
          const status = String(p.status || "sent");
          const clientViewed = p.client_viewed === true ? 1 : p.client_viewed === false ? 0 : null;
          const lastMsgAt = String(p.last_message_at || "");
          const coverSent = String(p.cover_letter_sent || "");
          const updatedAt = String(p.updated_at || nowIso);

          statements.push(
            env.DB.prepare(
              `INSERT INTO proposals (
                user_id, proposal_id, job_id, job_title, status,
                client_viewed, last_message_at, cover_letter_sent, updated_at
              ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
              ON CONFLICT(user_id, proposal_id) DO UPDATE SET
                job_id=excluded.job_id,
                job_title=excluded.job_title,
                status=excluded.status,
                client_viewed=excluded.client_viewed,
                last_message_at=excluded.last_message_at,
                cover_letter_sent=excluded.cover_letter_sent,
                updated_at=excluded.updated_at
              WHERE
                proposals.job_id != excluded.job_id OR
                proposals.job_title != excluded.job_title OR
                proposals.status != excluded.status OR
                COALESCE(proposals.client_viewed, -1) != COALESCE(excluded.client_viewed, -1) OR
                proposals.last_message_at != excluded.last_message_at OR
                proposals.cover_letter_sent != excluded.cover_letter_sent`
            ).bind(
              user.user_id,
              propId,
              jobId,
              jobTitle,
              status,
              clientViewed,
              lastMsgAt,
              coverSent,
              updatedAt
            )
          );
        }

        // Explicit portfolio deletions + delta portfolio_items with no-op WHERE guard (NO full-table wipe)
        const deletedPortfolioIds = Array.isArray(body.deleted_portfolio_ids)
          ? (body.deleted_portfolio_ids as unknown[]).map((x) => Number(x)).filter((n) => Number.isFinite(n))
          : [];
        for (const delPid of deletedPortfolioIds.slice(0, 100)) {
          statements.push(
            env.DB.prepare("DELETE FROM portfolio_items WHERE user_id = ? AND id = ?").bind(user.user_id, delPid)
          );
        }

        const portfolio = Array.isArray(body.portfolio_items)
          ? (body.portfolio_items as Record<string, unknown>[])
          : [];
        for (const it of portfolio.slice(0, 200)) {
          const itemId = Number(it.id);
          if (!Number.isFinite(itemId)) continue;
          const title = String(it.title || "");
          const niche = String(it.niche || "General");
          const itemUrl = String(it.url || "");
          const itemType = String(it.item_type || "folder");
          const keywords = String(it.keywords || "");
          const isAiVideo = it.is_ai_video ? 1 : 0;

          statements.push(
            env.DB.prepare(
              `INSERT INTO portfolio_items (
                user_id, id, title, niche, url, item_type, keywords, is_ai_video
              ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
              ON CONFLICT(user_id, id) DO UPDATE SET
                title=excluded.title,
                niche=excluded.niche,
                url=excluded.url,
                item_type=excluded.item_type,
                keywords=excluded.keywords,
                is_ai_video=excluded.is_ai_video
              WHERE
                portfolio_items.title != excluded.title OR
                portfolio_items.niche != excluded.niche OR
                portfolio_items.url != excluded.url OR
                portfolio_items.item_type != excluded.item_type OR
                portfolio_items.keywords != excluded.keywords OR
                portfolio_items.is_ai_video != excluded.is_ai_video`
            ).bind(user.user_id, itemId, title, niche, itemUrl, itemType, keywords, isAiVideo)
          );
        }

        // Explicit rejected_jobs deletions only (removed full-table replace_rejected wipe)
        const explicitDeletedRej = new Set<string>(rescuedIdsToClean);
        for (const listKey of ["deleted_rejected_ids", "removed_rejected_ids"] as const) {
          const arr = body[listKey];
          if (Array.isArray(arr)) {
            for (const x of arr) {
              const s = String(x || "").trim();
              if (s) explicitDeletedRej.add(s);
            }
          }
        }
        for (const remId of Array.from(explicitDeletedRej).slice(0, 100)) {
          statements.push(
            env.DB.prepare("DELETE FROM rejected_jobs WHERE user_id = ? AND job_id = ?").bind(
              user.user_id,
              remId
            )
          );
        }

        // Delta rejected_jobs with no-op WHERE guard
        const rejectedJobs = Array.isArray(body.rejected_jobs)
          ? (body.rejected_jobs as Record<string, unknown>[])
          : [];
        for (const r of rejectedJobs.slice(0, 200)) {
          const rejJobId = String(r.job_id || "").trim();
          if (!rejJobId) continue;
          const title = String(r.title || "Untitled Job");
          const budget = String(r.budget || "");
          const country = String(r.country || "Unknown");
          const connects = r.connects != null ? Number(r.connects) : null;
          const rejectStage = String(r.reject_stage || "Stage 1");
          const rejectReason = String(r.reject_reason || "Rejected");
          const detailsUrl = String(r.details_url || "");
          const rejectedAt = String(r.rejected_at || nowIso);

          rejectedStatements.push(
            env.DB.prepare(
              `INSERT INTO rejected_jobs (
                user_id, job_id, title, budget, country, connects,
                reject_stage, reject_reason, details_url, rejected_at
              ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
              ON CONFLICT(user_id, job_id) DO UPDATE SET
                title=excluded.title,
                budget=excluded.budget,
                country=excluded.country,
                connects=excluded.connects,
                reject_stage=excluded.reject_stage,
                reject_reason=excluded.reject_reason,
                details_url=excluded.details_url,
                rejected_at=excluded.rejected_at
              WHERE
                rejected_jobs.title != excluded.title OR
                rejected_jobs.budget != excluded.budget OR
                rejected_jobs.country != excluded.country OR
                COALESCE(rejected_jobs.connects, -1) != COALESCE(excluded.connects, -1) OR
                rejected_jobs.reject_stage != excluded.reject_stage OR
                rejected_jobs.reject_reason != excluded.reject_reason OR
                rejected_jobs.details_url != excluded.details_url`
            ).bind(
              user.user_id,
              rejJobId,
              title,
              budget,
              country,
              connects,
              rejectStage,
              rejectReason,
              detailsUrl,
              rejectedAt
            )
          );
        }

        let totalRowsWritten = 0;
        // Execute main delta batches (0 writes if statements is empty)
        for (let i = 0; i < statements.length; i += 50) {
          const batchRes = await env.DB.batch(statements.slice(i, i + 50));
          totalRowsWritten += sumRowsWritten(batchRes);
        }

        // Execute rejected_jobs delta batches and prune ONLY if new rejected rows were actually written AND count > 200
        let rejectedRowsWritten = 0;
        for (let i = 0; i < rejectedStatements.length; i += 50) {
          const batchRes = await env.DB.batch(rejectedStatements.slice(i, i + 50));
          const rw = sumRowsWritten(batchRes);
          rejectedRowsWritten += rw;
          totalRowsWritten += rw;
        }
        if (rejectedRowsWritten > 0) {
          const countRow = await env.DB.prepare(
            "SELECT COUNT(*) AS cnt FROM rejected_jobs WHERE user_id = ?"
          )
            .bind(user.user_id)
            .first<{ cnt: number }>();
          if (Number(countRow?.cnt || 0) > 200) {
            const pruneRes = await env.DB.prepare(
              `DELETE FROM rejected_jobs
               WHERE user_id = ?
                 AND job_id NOT IN (
                   SELECT job_id FROM rejected_jobs
                   WHERE user_id = ?
                   ORDER BY rejected_at DESC
                   LIMIT 200
                 )`
            )
              .bind(user.user_id, user.user_id)
              .run();
            totalRowsWritten += sumRowsWritten(pruneRes);
          }
        }

        const remoteActions = await fetchPendingRemoteActions(env, user.user_id);

        return jsonResponse({
          ok: true,
          synced_at: nowIso,
          jobs_upserted: jobs.length,
          proposals_upserted: proposals.length,
          portfolio_upserted: portfolio.length,
          rejected_upserted: rejectedJobs.length,
          rows_written: totalRowsWritten,
          remote_actions: remoteActions,
        });
      }

      // 5a. GET /api/sync/poll — Zero-write 30s action poll (strictly 0 rows_written)
      if (path === "/api/sync/poll" && request.method === "GET") {
        const user = await authenticatePc(request, env);
        if (!user) return jsonResponse({ error: "Unauthorized PC token" }, 401);

        const remoteActions = await fetchPendingRemoteActions(env, user.user_id);
        return jsonResponse({
          ok: true,
          rows_written: 0,
          remote_actions: remoteActions,
        });
      }

      // 5b. POST /api/sync/heartbeat — Consolidated single-row pc_status write (NEVER writes to users)
      if (path === "/api/sync/heartbeat" && request.method === "POST") {
        const user = await authenticatePc(request, env);
        if (!user) return jsonResponse({ error: "Unauthorized PC token" }, 401);

        const body = (await request.json().catch(() => ({}))) as Record<string, unknown>;
        const nowIso = new Date().toISOString();
        const displayName =
          typeof body.display_name === "string" && body.display_name.trim()
            ? body.display_name.trim().slice(0, 80)
            : user.display_name;
        const pausedInt = body.scanner_paused ? 1 : 0;
        const scanningInt = body.scan_in_progress ? 1 : 0;
        const nextScanAt = String(body.next_scan_at || "").trim();
        const apiCost = Number(body.today_api_cost || 0) || 0;

        const hbStmts: D1PreparedStatement[] = [
          env.DB.prepare(
            `INSERT INTO pc_status (
              user_id, scanner_paused, scan_in_progress, next_scan_at, today_api_cost, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
              scanner_paused=excluded.scanner_paused,
              scan_in_progress=excluded.scan_in_progress,
              next_scan_at=excluded.next_scan_at,
              today_api_cost=excluded.today_api_cost,
              updated_at=excluded.updated_at`
          ).bind(user.user_id, pausedInt, scanningInt, nextScanAt, apiCost, nowIso),
        ];

        // Only touch users if display_name actually changed (0 writes on normal heartbeats)
        if (displayName && displayName !== (user.display_name || "")) {
          hbStmts.push(
            env.DB.prepare(
              "UPDATE users SET display_name = ? WHERE user_id = ? AND COALESCE(display_name, '') != ?"
            ).bind(displayName, user.user_id, displayName)
          );
        }

        const hbRes = await env.DB.batch(hbStmts);
        const rowsWritten = sumRowsWritten(hbRes);
        const remoteActions = await fetchPendingRemoteActions(env, user.user_id);

        return jsonResponse({
          ok: true,
          synced_at: nowIso,
          rows_written: rowsWritten,
          remote_actions: remoteActions,
        });
      }

      // 6. POST /api/sync/ack — PC marks processed remote_actions as processed=1
      if (path === "/api/sync/ack" && request.method === "POST") {
        const user = await authenticatePc(request, env);
        if (!user) return jsonResponse({ error: "Unauthorized PC token" }, 401);

        const body = (await request.json().catch(() => ({}))) as Record<string, unknown>;
        const ids = Array.isArray(body.action_ids)
          ? (body.action_ids as unknown[]).map((x) => Number(x)).filter((n) => Number.isFinite(n))
          : [];

        if (ids.length > 0) {
          const stmts = ids.map((id) =>
            env.DB.prepare("UPDATE remote_actions SET processed = 1 WHERE id = ? AND user_id = ?").bind(
              id,
              user.user_id
            )
          );
          await env.DB.batch(stmts);
        }
        return jsonResponse({ ok: true, acked: ids.length });
      }

      // 7. GET /api/mobile/dashboard — Strict per-user mobile dashboard read
      if (path === "/api/mobile/dashboard" && request.method === "GET") {
        const user = await authenticateMobile(request, env);
        if (!user) return jsonResponse({ error: "Unauthorized mobile token" }, 401);

        const [jobsRes, propsRes, portRes, rejRes, rescueQueueRes, pcStatusRow, pendingScannerRow] = await Promise.all([
          env.DB.prepare(
            `SELECT * FROM jobs WHERE user_id = ? AND status != 'dismissed'
             ORDER BY CASE WHEN posted_at LIKE '____-__-__T%' THEN posted_at ELSE updated_at END DESC,
                      updated_at DESC
             LIMIT 200`
          )
            .bind(user.user_id)
            .all<Record<string, unknown>>(),
          env.DB.prepare(
            `SELECT * FROM proposals WHERE user_id = ? ORDER BY updated_at DESC LIMIT 150`
          )
            .bind(user.user_id)
            .all<Record<string, unknown>>(),
          env.DB.prepare(
            `SELECT * FROM portfolio_items WHERE user_id = ? ORDER BY niche ASC, title ASC LIMIT 200`
          )
            .bind(user.user_id)
            .all<Record<string, unknown>>(),
          env.DB.prepare(
            `SELECT * FROM rejected_jobs WHERE user_id = ? ORDER BY rejected_at DESC LIMIT 200`
          )
            .bind(user.user_id)
            .all<Record<string, unknown>>(),
          env.DB.prepare(
            `SELECT DISTINCT job_id FROM remote_actions
             WHERE user_id = ? AND action_type = 'rescue_job' AND processed = 0`
          )
            .bind(user.user_id)
            .all<Record<string, unknown>>(),
          env.DB.prepare(
            `SELECT scanner_paused, scan_in_progress, next_scan_at, today_api_cost, updated_at
             FROM pc_status WHERE user_id = ? LIMIT 1`
          )
            .bind(user.user_id)
            .first<Record<string, unknown>>(),
          env.DB.prepare(
            `SELECT action_type FROM remote_actions
             WHERE user_id = ? AND processed = 0
               AND action_type IN ('pause_scanner', 'resume_scanner', 'scan_now', 'request_scan')
             ORDER BY id DESC LIMIT 1`
          )
            .bind(user.user_id)
            .first<{ action_type: string }>(),
        ]);

        const jobs = (jobsRes.results || []).map((r) => ({
          job_id: String(r.job_id),
          title: String(r.title),
          budget: String(r.budget || ""),
          niche: String(r.niche || ""),
          country: String(r.country || "Unknown"),
          connects: r.connects != null ? Number(r.connects) : null,
          warnings: safeJsonParse(r.warnings_json, []),
          bangla_summary: safeJsonParse(r.bangla_summary, []),
          portfolio_note: String(r.portfolio_note || ""),
          cover_letter: String(r.cover_letter || ""),
          screening_answers: safeJsonParse(r.screening_answers_json, []),
          attachments: safeJsonParse(r.attachments_json, []),
          apply_url: String(r.apply_url || ""),
          details_url: String(r.details_url || ""),
          status: String(r.status || "new"),
          posted_at: String(r.posted_at || ""),
          proposals_count: String(r.proposals_count || ""),
          description: String(r.description || ""),
          category: String(r.category || ""),
          updated_at: String(r.updated_at || ""),
        }));

        const proposals = (propsRes.results || []).map((r) => ({
          proposal_id: String(r.proposal_id),
          job_id: String(r.job_id || ""),
          job_title: String(r.job_title),
          status: String(r.status || "sent"),
          client_viewed: r.client_viewed === 1 ? true : r.client_viewed === 0 ? false : null,
          last_message_at: String(r.last_message_at || ""),
          cover_letter_sent: String(r.cover_letter_sent || ""),
          updated_at: String(r.updated_at || ""),
        }));

        const portfolio_items = (portRes.results || []).map((r) => ({
          id: Number(r.id),
          title: String(r.title),
          niche: String(r.niche || "General"),
          url: String(r.url),
          item_type: String(r.item_type || "folder"),
          keywords: String(r.keywords || ""),
          is_ai_video: Boolean(r.is_ai_video),
        }));

        const rejected_jobs = (rejRes.results || []).map((r) => ({
          job_id: String(r.job_id),
          title: String(r.title),
          budget: String(r.budget || ""),
          country: String(r.country || "Unknown"),
          connects: r.connects != null ? Number(r.connects) : null,
          reject_stage: String(r.reject_stage || "Stage 1"),
          reject_reason: String(r.reject_reason || ""),
          details_url: String(r.details_url || ""),
          rejected_at: String(r.rejected_at || ""),
        }));

        const queued_rescue_ids = (rescueQueueRes.results || [])
          .map((r) => String(r.job_id || "").trim())
          .filter(Boolean);

        const lastSyncIso = String((pcStatusRow && pcStatusRow.updated_at) || user.last_pc_sync_at || "");
        const lastSyncMs = lastSyncIso ? Date.parse(lastSyncIso) : NaN;
        const pcOnline = Number.isFinite(lastSyncMs) && Date.now() - lastSyncMs <= PC_ONLINE_WINDOW_MS;

        const pc_status = {
          online: pcOnline,
          scanner_paused: pcStatusRow ? Boolean(Number(pcStatusRow.scanner_paused || 0)) : false,
          scan_in_progress: pcStatusRow ? Boolean(Number(pcStatusRow.scan_in_progress || 0)) : false,
          next_scan_at: pcStatusRow ? String(pcStatusRow.next_scan_at || "") : "",
          today_api_cost: pcStatusRow ? Number(pcStatusRow.today_api_cost || 0) : 0,
          last_pc_sync_at: lastSyncIso,
        };
        const pending_scanner_action = pendingScannerRow ? String(pendingScannerRow.action_type) : null;

        return jsonResponse({
          user: {
            user_id: user.user_id,
            display_name: user.display_name || "Windows PC",
            last_pc_sync_at: lastSyncIso,
          },
          pc_status,
          pending_scanner_action,
          jobs,
          proposals,
          portfolio_items,
          rejected_jobs,
          queued_rescue_ids,
        });
      }

      // 8. POST /api/mobile/action — Update D1 immediately & queue remote_action for Windows PC
      if (path === "/api/mobile/action" && request.method === "POST") {
        const user = await authenticateMobile(request, env);
        if (!user) return jsonResponse({ error: "Unauthorized mobile token" }, 401);

        const body = (await request.json().catch(() => ({}))) as Record<string, unknown>;
        const actionType = String(body.action_type || "").trim();
        const jobId = String(body.job_id || "").trim();
        const payload = (body.payload && typeof body.payload === "object" ? body.payload : {}) as Record<string, unknown>;
        if (!ALLOWED_ACTIONS.has(actionType)) {
          return jsonResponse({ error: `Unsupported action_type: ${actionType}` }, 400);
        }

        const nowIso = new Date().toISOString();

        // Deduplicate unprocessed scanner control commands per user_id
        if (SCANNER_CONTROL_ACTIONS.has(actionType)) {
          const normalizedType = actionType === "request_scan" ? "scan_now" : actionType;
          const existing = await env.DB.prepare(
            `SELECT id FROM remote_actions
             WHERE user_id = ? AND action_type = ? AND processed = 0
             LIMIT 1`
          )
            .bind(user.user_id, normalizedType)
            .first<{ id: number }>();

          if (existing) {
            return jsonResponse({
              ok: true,
              status: "queued",
              already_queued: true,
              queued: normalizedType,
            });
          }

          const ctrlStmts: D1PreparedStatement[] = [];
          // Cancel opposite queued pause/resume toggle so rapid flips stay deterministic
          if (normalizedType === "pause_scanner") {
            ctrlStmts.push(
              env.DB.prepare(
                "UPDATE remote_actions SET processed = 1 WHERE user_id = ? AND action_type = 'resume_scanner' AND processed = 0"
              ).bind(user.user_id)
            );
          } else if (normalizedType === "resume_scanner") {
            ctrlStmts.push(
              env.DB.prepare(
                "UPDATE remote_actions SET processed = 1 WHERE user_id = ? AND action_type = 'pause_scanner' AND processed = 0"
              ).bind(user.user_id)
            );
          }
          ctrlStmts.push(
            env.DB.prepare(
              `INSERT INTO remote_actions (user_id, action_type, job_id, payload_json, processed, created_at)
               VALUES (?, ?, '', ?, 0, ?)`
            ).bind(user.user_id, normalizedType, JSON.stringify(payload), nowIso)
          );
          await env.DB.batch(ctrlStmts);
          return jsonResponse({
            ok: true,
            status: "queued",
            queued: normalizedType,
          });
        }

        // Deduplicate unprocessed rescue_job requests per (user_id, job_id)
        if (actionType === "rescue_job") {
          if (!jobId) {
            return jsonResponse({ error: "job_id is required for rescue_job" }, 400);
          }
          const existing = await env.DB.prepare(
            `SELECT id FROM remote_actions
             WHERE user_id = ? AND action_type = 'rescue_job' AND job_id = ? AND processed = 0
             LIMIT 1`
          )
            .bind(user.user_id, jobId)
            .first<{ id: number }>();

          if (existing) {
            return jsonResponse({
              ok: true,
              status: "queued",
              already_queued: true,
              queued: "rescue_job",
              job_id: jobId,
            });
          }

          await env.DB.prepare(
            `INSERT INTO remote_actions (user_id, action_type, job_id, payload_json, processed, created_at)
             VALUES (?, 'rescue_job', ?, ?, 0, ?)`
          )
            .bind(user.user_id, jobId, JSON.stringify(payload), nowIso)
            .run();

          return jsonResponse({
            ok: true,
            status: "queued",
            queued: "rescue_job",
            job_id: jobId,
          });
        }

        const stmts: D1PreparedStatement[] = [];

        if (jobId) {
          if (actionType === "mark_applied") {
            stmts.push(
              env.DB.prepare("UPDATE jobs SET status = 'applied', updated_at = ? WHERE user_id = ? AND job_id = ?").bind(
                nowIso,
                user.user_id,
                jobId
              )
            );
          } else if (actionType === "save") {
            stmts.push(
              env.DB.prepare("UPDATE jobs SET status = 'saved', updated_at = ? WHERE user_id = ? AND job_id = ?").bind(
                nowIso,
                user.user_id,
                jobId
              )
            );
          } else if (actionType === "dismiss") {
            stmts.push(
              env.DB.prepare("UPDATE jobs SET status = 'dismissed', updated_at = ? WHERE user_id = ? AND job_id = ?").bind(
                nowIso,
                user.user_id,
                jobId
              )
            );
          } else if (actionType === "save_cover_letter" && typeof payload.cover_letter === "string") {
            stmts.push(
              env.DB.prepare(
                "UPDATE jobs SET cover_letter = ?, updated_at = ? WHERE user_id = ? AND job_id = ?"
              ).bind(payload.cover_letter, nowIso, user.user_id, jobId)
            );
          }
        }

        stmts.push(
          env.DB.prepare(
            `INSERT INTO remote_actions (user_id, action_type, job_id, payload_json, processed, created_at)
             VALUES (?, ?, ?, ?, 0, ?)`
          ).bind(user.user_id, actionType, jobId, JSON.stringify(payload), nowIso)
        );

        await env.DB.batch(stmts);
        return jsonResponse({ ok: true, queued: actionType, job_id: jobId });
      }

      return jsonResponse({ error: "Not found" }, 404);
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      return jsonResponse({ error: `Internal error: ${msg}` }, 500);
    }
  },
};
