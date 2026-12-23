"""
Local Retrieval & Learning Engine ($0 Cost) for Ash Upwork Job Hunter.

Before calling Gemini Stage 3 for any passing job, this module runs fast local
keyword + TF-IDF similarity scoring across:
  1. Learned Portfolio Routing Rules (`portfolio_rules`) — highest priority
  2. Live Portfolio Library (`portfolio_items`) — enforcing hard AI-video guardrail
  3. Active Writing & Style Rules (`style_rules`)
  4. Matching Niche Playbooks (`niche_playbooks`)
  5. Top 2-3 most similar past User-Edited Cover Letters (`training_examples`)

Also provides:
  - `replace_links_in_cover_letter()` for instant link correction during "Fix & Teach"
  - `extract_urls_from_text()` to capture portfolio URLs used in a letter
  - `infer_job_keywords()` for clean auto-tagging
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from backend.database import (
    increment_portfolio_rule_hit,
    list_chat_learned_rules,
    list_hired_jobs,
    list_niche_playbooks,
    list_past_work_links,
    list_portfolio_items,
    list_portfolio_rules,
    list_style_rules,
    list_training_examples,
    list_voice_snippets,
)

_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "for", "with", "to", "of", "in", "on", "at",
    "is", "are", "was", "were", "be", "been", "this", "that", "it", "we", "you", "our",
    "your", "my", "i", "as", "by", "from", "will", "can", "need", "looking", "want",
    "editor", "video", "videos", "editing", "edit", "upwork", "job", "project", "work",
    "per", "month", "week", "long", "term", "experience", "please", "send", "make",
}

_AI_JOB_PATTERNS = [
    re.compile(r"\bai\s+(video|commercial|ad|ads|ugc|avatar|film|short|reel|generated|visuals|animation|ugc)\b", re.I),
    re.compile(r"\b(google\s+veo|veo\s*3|higgsfield|heygen|sora|generative\s+ai|ai[- ]powered\s+video)\b", re.I),
]

_NO_AI_PATTERNS = [
    re.compile(r"\bno\s+ai\b", re.I),
    re.compile(r"\bwithout\s+ai\b", re.I),
    re.compile(r"\bnon[- ]ai\b", re.I),
    re.compile(r"\b100%\s+manual\b", re.I),
]

_URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+")

_SUBMISSION_LINK_RE = re.compile(
    r"https?://(?:www\.|m\.)?"
    r"(?P<host>drive\.google\.com|youtube\.com|youtu\.be|frame\.io|app\.frame\.io|f\.io|vimeo\.com|dropbox\.com|www\.dropbox\.com|loom\.com|www\.loom\.com)"
    r"[^\s<>\"'\)\]]*",
    re.I,
)

_NICHE_HINTS: list[tuple[str, tuple[str, ...]]] = [
    ("Football", ("football", "soccer", "premier league", "champions league", "tap-in", "zekiel", "fifa", "messi", "ronaldo")),
    ("Documentary", ("documentary", "faceless", "history", "geopolitics", "true crime", "science", "military", "explainer", "storytelling")),
    ("Short-Form", ("reels", "shorts", "tiktok", "vertical", "short form", "short-form", "captions", "hormozi")),
    ("Talking Head", ("talking head", "vlog", "long form", "commentary", "educational", "course", "ali abdaal")),
    ("Podcast", ("podcast", "multicam", "interview", "episode", "podcast clips", "podcast trailer")),
    ("SaaS & Motion Graphics", ("saas", "app promo", "ui animation", "motion graphics", "software demo", "product launch")),
    ("Ads & Commercials", ("ugc", "commercial", "meta ads", "facebook ad", "product ad", "paid ads", "promo")),
    ("AI Video", ("ai video", "veo", "higgsfield", "heygen", "ai commercial", "ai ad", "generative ai")),
    ("Finance", ("finance", "investing", "crypto", "trading", "stocks", "business", "wealth", "tax")),
    ("Real Estate", ("real estate", "property", "realtor", "house tour", "architecture", "walkthrough")),
    ("Sports", ("sports", "nba", "nfl", "ufc", "boxing", "f1", "formula 1", "motorsport", "athlete", "hyrox")),
    ("Fitness & Health", ("fitness", "gym", "workout", "yoga", "health", "nutrition", "medical")),
    ("Travel", ("travel", "tourism", "hotel", "destination", "adventure")),
    ("Gaming", ("gaming", "esports", "minecraft", "roblox", "fortnite", "twitch", "gameplay")),
    ("Cooking", ("cooking", "recipe", "food", "chef", "restaurant", "culinary")),
    ("Beauty & Wellness", ("beauty", "skincare", "cosmetics", "wellness", "spa", "fashion")),
    ("Events", ("event", "hype reel", "conference", "sizzle reel", "wedding", "festival")),
]


def _platform_from_host(host: str) -> str:
    h = (host or "").lower()
    if "drive.google" in h:
        return "drive"
    if "youtu" in h:
        return "youtube"
    if "frame.io" in h or h == "f.io":
        return "frameio"
    if "vimeo" in h:
        return "vimeo"
    if "dropbox" in h:
        return "dropbox"
    if "loom" in h:
        return "loom"
    return "link"


def extract_submission_links_from_message(text: str) -> list[dict[str, str]]:
    """
    100% local regex extraction ($0 API cost) of shared past-work/submission links
    (Drive, YouTube, Frame.io, Vimeo, Dropbox, Loom) with surrounding context.
    """
    if not text:
        return []
    seen: set[str] = set()
    results: list[dict[str, str]] = []
    for m in _SUBMISSION_LINK_RE.finditer(text):
        url = m.group(0).rstrip(".,;:!?)")
        if url in seen:
            continue
        seen.add(url)
        start = max(0, m.start() - 100)
        end = min(len(text), m.end() + 100)
        ctx = re.sub(r"\s+", " ", text[start:end]).strip()
        results.append({
            "url": url,
            "platform": _platform_from_host(m.group("host")),
            "context_snippet": ctx[:220],
        })
    return results


def anonymize_voice_snippet(text: str) -> str:
    """
    Extract a clean, anonymized short writing-style snippet from the user's own
    chat replies ($0 local regex). Removes URLs, emails, phone numbers, and greetings.
    """
    if not text:
        return ""
    cleaned = _URL_RE.sub("", text)
    cleaned = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", "", cleaned)
    cleaned = re.sub(r"\b(?:\+?\d[\d\s\-()]{7,})\b", "", cleaned)
    cleaned = re.sub(r"^(?:hi|hey|hello|dear)\s+[A-Z][a-zA-Z]{1,20}[,!\s]+", "", cleaned.strip(), flags=re.I)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–—:;,")
    # Keep natural medium-length conversational replies (skip one-word acks like "Thanks!" or massive dumps)
    if len(cleaned) < 45 or len(cleaned) > 260:
        return ""
    if len(cleaned.split()) < 8:
        return ""
    return cleaned


def infer_niche_and_keywords(title: str, text: str = "", preferred_niche: str = "") -> tuple[str, str]:
    blob = f"{title or ''} {text or ''}".lower()
    niche = (preferred_niche or "").strip()
    if not niche or niche.lower() == "general":
        best_niche = "General"
        best_hits = 0
        for cand_niche, kws in _NICHE_HINTS:
            hits = sum(1 for kw in kws if kw in blob)
            if hits > best_hits:
                best_hits = hits
                best_niche = cand_niche
        niche = best_niche

    toks = tokenize(f"{title or ''} {text or ''}")
    top_kw = [w for w, _ in Counter(toks).most_common(8)]
    return niche, ", ".join(top_kw)


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]{2,}", (text or "").lower())
    return [w for w in words if w not in _STOPWORDS]


def extract_urls_from_text(text: str) -> list[str]:
    return [m.group(0).rstrip(".,;:") for m in _URL_RE.finditer(text or "")]


def is_ai_video_job(job: dict[str, Any]) -> bool:
    """Strictly determine whether a job explicitly asks for AI-generated video."""
    blob = f"{job.get('title', '')}\n{job.get('description', '')}"
    for no_pat in _NO_AI_PATTERNS:
        if no_pat.search(blob):
            return False
    return any(p.search(blob) for p in _AI_JOB_PATTERNS)


def infer_job_keywords(job: dict[str, Any], max_kw: int = 8) -> str:
    skills = [str(s).strip().lower() for s in (job.get("skills") or []) if str(s).strip()]
    title_toks = tokenize(job.get("title") or "")
    desc_counts = Counter(tokenize(job.get("description") or ""))
    top_desc = [w for w, _ in desc_counts.most_common(6)]
    ordered: list[str] = []
    for cand in [*skills[:4], *title_toks, *top_desc]:
        if cand not in ordered:
            ordered.append(cand)
        if len(ordered) >= max_kw:
            break
    return ", ".join(ordered)


def _keyword_phrase_hits(text_lower: str, csv_keywords: str) -> float:
    if not csv_keywords:
        return 0.0
    phrases = [p.strip().lower() for p in re.split(r"[,;\n]+", csv_keywords) if p.strip()]
    score = 0.0
    for ph in phrases:
        if not ph:
            continue
        if re.search(rf"\b{re.escape(ph)}\b", text_lower):
            # Multi-word exact phrase gets extra weight
            score += 2.5 if " " in ph else 1.2
    return score


def _tfidf_similarity(query_tokens: list[str], docs_tokens: list[list[str]]) -> list[float]:
    if not query_tokens or not docs_tokens:
        return [0.0] * len(docs_tokens)
    n_docs = len(docs_tokens) + 1
    df: Counter[str] = Counter()
    all_sets = [set(query_tokens), *[set(d) for d in docs_tokens]]
    for s in all_sets:
        for tok in s:
            df[tok] += 1

    def _vec(tokens: list[str]) -> dict[str, float]:
        tf = Counter(tokens)
        out: dict[str, float] = {}
        for tok, cnt in tf.items():
            idf = math.log((n_docs + 1) / (df[tok] + 1)) + 1.0
            out[tok] = (1.0 + math.log(cnt)) * idf
        return out

    q_vec = _vec(query_tokens)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scores: list[float] = []
    for d_toks in docs_tokens:
        if not d_toks:
            scores.append(0.0)
            continue
        d_vec = _vec(d_toks)
        d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0
        dot = sum(q_vec[t] * d_vec.get(t, 0.0) for t in q_vec)
        scores.append(dot / (q_norm * d_norm))
    return scores


def build_learned_context_for_job(job: dict[str, Any], increment_hits: bool = True) -> dict[str, Any]:
    """
    Run $0 local retrieval across portfolio rules, portfolio library, style rules,
    niche playbooks, and past user-edited cover letters.
    """
    job_text = " ".join(
        [
            str(job.get("title") or ""),
            str(job.get("niche") or ""),
            " ".join(str(s) for s in (job.get("skills") or [])),
            str(job.get("description") or ""),
        ]
    )
    job_text_lower = job_text.lower()
    job_tokens = tokenize(job_text)
    ai_allowed = is_ai_video_job(job)

    # 1. Portfolio Routing Rules (HIGHEST PRIORITY) — strictly enforce AI guardrail
    matched_rules: list[tuple[float, dict[str, Any]]] = []
    for rule in list_portfolio_rules(only_enabled=True):
        s = _keyword_phrase_hits(job_text_lower, rule.get("keywords", ""))
        if rule.get("niche") and rule["niche"].lower() in job_text_lower:
            s += 1.5
        if s > 0:
            valid_items = [
                it for it in (rule.get("portfolio_items") or [])
                if ai_allowed or not it.get("is_ai_video")
            ]
            if valid_items:
                rule_copy = dict(rule)
                rule_copy["portfolio_items"] = valid_items
                matched_rules.append((s, rule_copy))
    matched_rules.sort(key=lambda x: -x[0])
    top_rules = [r for _, r in matched_rules[:3]]
    if increment_hits:
        for r in top_rules:
            increment_portfolio_rule_hit(int(r["id"]))

    # 2. Candidate Portfolio Items from live DB (strictly excluding AI items for non-AI jobs)
    all_items = list_portfolio_items(include_ai=ai_allowed)
    scored_items: list[tuple[float, dict[str, Any]]] = []
    for it in all_items:
        s = _keyword_phrase_hits(job_text_lower, f"{it.get('keywords', '')}, {it.get('niche', '')}")
        if s > 0:
            scored_items.append((s, it))
    scored_items.sort(key=lambda x: -x[0])
    recommended_items = [it for _, it in scored_items[:6]]

    # 3. Active Writing & Style Rules
    active_style_rules = list_style_rules(only_enabled=True)

    # 3.5 Active Rules Learned from Cover Letter AI Chat (matching niche or global, deduplicated & capped)
    inferred_niche, _ = infer_niche_and_keywords(
        str(job.get("title") or ""),
        str(job.get("description") or ""),
        preferred_niche=str(job.get("niche") or ""),
    )
    inferred_niche_low = inferred_niche.lower()
    existing_rule_keys = {str(sr.get("rule_text") or "").strip().lower() for sr in active_style_rules}
    niche_chat_rules: list[dict[str, Any]] = []
    global_chat_rules: list[dict[str, Any]] = []
    for cr in list_chat_learned_rules(only_enabled=True):
        rtext = str(cr.get("rule_text") or "").strip()
        if not rtext or rtext.lower() in existing_rule_keys:
            continue
        cr_niche = str(cr.get("niche") or "global").strip().lower()
        if cr_niche == "global":
            existing_rule_keys.add(rtext.lower())
            global_chat_rules.append(cr)
        elif (
            cr_niche == inferred_niche_low
            or cr_niche in job_text_lower
            or (inferred_niche_low != "general" and inferred_niche_low in cr_niche)
        ):
            existing_rule_keys.add(rtext.lower())
            niche_chat_rules.append(cr)
    # Prioritize niche-specific chat rules first, then global rules; cap at 12 to keep prompt tokens lean
    matched_chat_rules = (niche_chat_rules + global_chat_rules)[:12]

    # 4. Matching Niche Playbooks
    matched_playbooks: list[tuple[float, dict[str, Any]]] = []
    for pb in list_niche_playbooks(only_enabled=True):
        s = _keyword_phrase_hits(job_text_lower, f"{pb.get('keywords', '')}, {pb.get('niche', '')}")
        if s > 0:
            matched_playbooks.append((s, pb))
    matched_playbooks.sort(key=lambda x: -x[0])
    top_playbooks = [p for _, p in matched_playbooks[:2]]

    # 4.5 PROVEN WINNING PROPOSALS (HIRED JOBS — HIGHEST RETRIEVAL WEIGHT, 2.2x BOOST)
    all_hired = list_hired_jobs(limit=200)
    top_hired: list[dict[str, Any]] = []
    if all_hired:
        hired_doc_tokens = [
            tokenize(
                f"{h.get('job_title', '')} {h.get('niche', '')} {h.get('keywords', '')} {h.get('cover_letter_sent', '')}"
            )
            for h in all_hired
        ]
        hired_sims = _tfidf_similarity(job_tokens, hired_doc_tokens)
        ranked_hired: list[tuple[float, dict[str, Any]]] = []
        for h, sim in zip(all_hired, hired_sims):
            kw_bonus = _keyword_phrase_hits(job_text_lower, f"{h.get('keywords', '')}, {h.get('niche', '')}") * 0.16
            weighted_score = (sim + kw_bonus) * 2.2
            if weighted_score >= 0.16:
                ranked_hired.append((weighted_score, h))
        ranked_hired.sort(key=lambda x: -x[0])
        top_hired = [h for _, h in ranked_hired[:2]]

    # 4.6 AUTO-COLLECTED PAST WORK SUBMISSION LINKS (Chat Submissions + Hired Job Links)
    all_past_links = list_past_work_links(only_enabled=True, include_ai=ai_allowed, limit=250)
    top_past_links: list[dict[str, Any]] = []
    if all_past_links:
        link_doc_tokens = [
            tokenize(
                f"{lk.get('title', '')} {lk.get('job_title', '')} {lk.get('niche', '')} {lk.get('keywords', '')} {lk.get('context_snippet', '')}"
            )
            for lk in all_past_links
        ]
        link_sims = _tfidf_similarity(job_tokens, link_doc_tokens)
        ranked_links: list[tuple[float, dict[str, Any]]] = []
        for lk, sim in zip(all_past_links, link_sims):
            kw_bonus = _keyword_phrase_hits(job_text_lower, f"{lk.get('keywords', '')}, {lk.get('niche', '')}") * 0.15
            total_s = sim + kw_bonus
            if total_s >= 0.14:
                ranked_links.append((total_s, lk))
        ranked_links.sort(key=lambda x: -x[0])
        top_past_links = [lk for _, lk in ranked_links[:3]]

    # 5. Top 2-3 Most Similar Past User-Edited Cover Letters (TF-IDF + keyword overlap)
    all_examples = list_training_examples(limit=200)
    top_examples: list[dict[str, Any]] = []
    if all_examples:
        doc_tokens_list = [
            tokenize(
                f"{ex.get('job_title', '')} {ex.get('niche', '')} {ex.get('job_keywords', '')} {ex.get('user_final_letter', '')}"
            )
            for ex in all_examples
        ]
        sims = _tfidf_similarity(job_tokens, doc_tokens_list)
        ranked_ex: list[tuple[float, dict[str, Any]]] = []
        for ex, sim in zip(all_examples, sims):
            kw_bonus = _keyword_phrase_hits(job_text_lower, f"{ex.get('job_keywords', '')}, {ex.get('niche', '')}") * 0.12
            total_score = sim + kw_bonus
            if total_score >= 0.08:
                ranked_ex.append((total_score, ex))
        ranked_ex.sort(key=lambda x: -x[0])
        top_examples = [ex for _, ex in ranked_ex[:3]]

    # 5.5 Anonymized Voice Snippets from User's Own Upwork Chat Replies
    all_snippets = list_voice_snippets(limit=60)
    top_snippets: list[dict[str, Any]] = []
    if all_snippets:
        snip_tokens = [tokenize(f"{sn.get('niche', '')} {sn.get('text', '')}") for sn in all_snippets]
        snip_sims = _tfidf_similarity(job_tokens, snip_tokens)
        ranked_snips = [(sim, sn) for sn, sim in zip(all_snippets, snip_sims) if sim >= 0.08]
        ranked_snips.sort(key=lambda x: -x[0])
        top_snippets = [sn for _, sn in ranked_snips[:2]]

    # Format prompt block for Gemini Stage 3
    sections: list[str] = []

    if not ai_allowed:
        sections.append(
            "HARD PORTFOLIO GUARDRAIL: This is NOT an AI video job. NEVER include any AI Video Production link."
        )

    if top_rules:
        lines = ["MANDATORY LEARNED PORTFOLIO ROUTING RULES (HIGHEST PRIORITY — MUST USE THESE EXACT LINKS):"]
        for r in top_rules:
            urls = ", ".join(f"{it['title']} ({it['url']})" for it in r["portfolio_items"])
            note_part = f" | Note: {r['note']}" if r.get("note") else ""
            lines.append(f"- Niche/Keywords [{r['niche'] or r['keywords']}] -> USE: {urls}{note_part}")
        sections.append("\n".join(lines))

    # Feature closely matching past hired work or auto-collected chat submission links in the opening hook
    opening_hook_links: list[str] = []
    for h in top_hired:
        for u in extract_urls_from_text(h.get("portfolio_links_used") or ""):
            if u not in opening_hook_links:
                opening_hook_links.append(f"- [HIRED WINNING WORK | {h.get('niche') or 'General'}] {h.get('job_title')}: {u}")
    for lk in top_past_links:
        ctx = f" (Context: {lk['context_snippet'][:100]})" if lk.get("context_snippet") else ""
        entry_line = f"- [PAST SUBMISSION ({lk.get('platform', 'link').upper()}) | {lk.get('niche') or 'General'}] {lk.get('title') or lk.get('job_title')}: {lk['url']}{ctx}"
        if lk["url"] not in "\n".join(opening_hook_links):
            opening_hook_links.append(entry_line)

    if opening_hook_links:
        sections.append(
            "PROVEN MATCHING PAST-WORK SUBMISSION LINKS (FEATURE IN OPENING HOOK SO CLIENT SEES IDENTICAL PAST WORK IMMEDIATELY):\n"
            + "\n".join(opening_hook_links[:4])
        )

    if recommended_items:
        lines = ["AVAILABLE MATCHING PORTFOLIO ITEMS FROM USER'S LIVE LIBRARY:"]
        for it in recommended_items:
            lines.append(f"- [{it['item_type'].upper()} | {it['niche']}] {it['title']}: {it['url']}")
        sections.append("\n".join(lines))

    if top_playbooks:
        lines = ["MATCHING NICHE PLAYBOOK INSTRUCTIONS:"]
        for pb in top_playbooks:
            lines.append(f"- {pb['title']} ({pb['niche']}): {pb['instructions']}")
        sections.append("\n".join(lines))

    if active_style_rules:
        lines = ["ACTIVE WRITING & STYLE RULES FROM TRAINING CENTER (OBEY STRICTLY):"]
        for sr in active_style_rules:
            lines.append(f"- [{sr['category'].upper()}] {sr['title']}: {sr['rule_text']}")
        sections.append("\n".join(lines))

    if matched_chat_rules:
        lines = ["LEARNED PREFERENCES FROM COVER LETTER AI CHAT (OBEY STRICTLY):"]
        for cr in matched_chat_rules:
            scope = "GLOBAL" if str(cr.get("niche") or "global").lower() == "global" else str(cr.get("niche"))
            lines.append(f"- [{scope}] {cr['rule_text']}")
        sections.append("\n".join(lines))

    if top_hired:
        lines = ["PROVEN WINNING PROPOSALS (HIRED JOBS — HIGHEST WEIGHT FEW-SHOT REFERENCE):"]
        for idx, h in enumerate(top_hired, start=1):
            if not (h.get("cover_letter_sent") or "").strip():
                continue
            rate_str = f" | Rate/Budget: {h['budget_or_rate']}" if h.get("budget_or_rate") else ""
            lines.append(
                f"Winning Proposal {idx} (Hired Job: {h['job_title']} | Niche: {h.get('niche') or 'General'}{rate_str}):\n"
                f"  WINNING COVER LETTER THAT GOT HIRED:\n  {h['cover_letter_sent']}"
            )
        if len(lines) > 1:
            sections.append("\n".join(lines))

    if top_examples:
        lines = ["PAST USER-EDITED COVER LETTER EXAMPLES FOR SIMILAR JOBS (MIRROR THIS VOICE & CORRECTIONS):"]
        for idx, ex in enumerate(top_examples, start=1):
            summary_part = f"\n  What user improved: {ex['change_summary']}" if ex.get("change_summary") else ""
            lines.append(
                f"Example {idx} (Job: {ex['job_title']} | Niche: {ex.get('niche') or 'General'}):{summary_part}\n"
                f"  USER'S FINAL APPROVED LETTER:\n  {ex['user_final_letter']}"
            )
        sections.append("\n".join(lines))

    if top_snippets:
        lines = ["USER'S NATURAL UPWORK CHAT VOICE REFERENCES (ANONYMIZED):"]
        for sn in top_snippets:
            lines.append(f"- \"{sn['text']}\"")
        sections.append("\n".join(lines))

    prompt_block = "\n\n".join(sections)
    detected_niche = (
        top_rules[0]["niche"]
        if top_rules and top_rules[0].get("niche")
        else (
            top_hired[0]["niche"]
            if top_hired and top_hired[0].get("niche")
            else (
                top_playbooks[0]["niche"]
                if top_playbooks
                else (recommended_items[0]["niche"] if recommended_items else "General")
            )
        )
    )

    return {
        "ai_allowed": ai_allowed,
        "detected_niche": detected_niche,
        "matched_rules": top_rules,
        "matched_chat_rules": matched_chat_rules,
        "matched_hired": top_hired,
        "matched_past_links": top_past_links,
        "recommended_items": recommended_items,
        "matched_playbooks": top_playbooks,
        "few_shot_examples": top_examples,
        "voice_snippets": top_snippets,
        "prompt_block": prompt_block,
    }


def refresh_training_index() -> dict[str, int]:
    """
    Validate & return current counts of the live $0 TF-IDF retrieval corpus.
    Because `build_learned_context_for_job` scores live SQLite rows on demand,
    newly applied chat edits and learned rules take effect immediately on the next call.
    """
    return {
        "training_examples": len(list_training_examples(limit=200)),
        "chat_learned_rules": len(list_chat_learned_rules(only_enabled=True)),
        "style_rules": len(list_style_rules(only_enabled=True)),
    }


def replace_links_in_cover_letter(cover_letter: str, new_urls: list[str]) -> str:
    """Replace existing portfolio URLs inside a cover letter with newly chosen URLs cleanly."""
    clean_new = [u.strip() for u in new_urls if u and u.strip()]
    if not clean_new:
        return cover_letter

    existing = extract_urls_from_text(cover_letter)
    if not existing:
        lines = cover_letter.splitlines()
        insert_block = "\n".join(clean_new)
        if len(lines) >= 2:
            return "\n".join(lines[:2]) + "\n" + insert_block + "\n" + "\n".join(lines[2:])
        return (cover_letter.strip() + "\n" + insert_block).strip()

    # Replace first URL with all new URLs (line-separated), and remove any remaining old portfolio URL lines
    updated = cover_letter.replace(existing[0], "\n".join(clean_new), 1)
    for extra_old in existing[1:]:
        if extra_old not in clean_new:
            updated = re.sub(rf"^\s*{re.escape(extra_old)}\s*$\n?", "", updated, flags=re.M)
            updated = updated.replace(extra_old, "")
    updated = re.sub(r"\n{3,}", "\n\n", updated)
    return updated.strip()


def local_diff_summary(original_draft: str, final_letter: str) -> str:
    """Fast $0 fallback summary of what changed between AI draft and user's final cover letter."""
    orig_words = len((original_draft or "").split())
    final_words = len((final_letter or "").split())
    notes: list[str] = []

    if final_words < orig_words - 10:
        notes.append(f"Shortened letter from {orig_words} to {final_words} words")
    elif final_words > orig_words + 10:
        notes.append(f"Expanded letter from {orig_words} to {final_words} words")

    orig_urls = set(extract_urls_from_text(original_draft))
    final_urls = set(extract_urls_from_text(final_letter))
    if orig_urls != final_urls and final_urls:
        notes.append("Updated portfolio links")

    orig_prices = re.findall(r"\$\d+", original_draft or "")
    final_prices = re.findall(r"\$\d+", final_letter or "")
    if orig_prices != final_prices and final_prices:
        notes.append(f"Adjusted quoted pricing to {', '.join(final_prices[:2])}")

    if not notes:
        notes.append("Refined wording and tone to match personal Upwork voice")
    return "; ".join(notes) + "."
