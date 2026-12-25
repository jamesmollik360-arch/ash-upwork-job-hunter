"""
Stage 1 ($0 cost): Local Deterministic Hard-Reject Filter
Stage 2 ($0 cost): Local Deterministic Warning Flag Detector
Plus: Exact Upwork URL builders, Bangladesh Time (UTC+6, 12-hour AM/PM) formatter, and em-dash stripper.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from dateutil import parser as date_parser

BD_TZ = timezone(timedelta(hours=6))

BLOCKED_COUNTRIES = {
    "india",
    "pakistan",
    "bangladesh",
    "sri lanka",
    "srilanka",
    "in",
    "ind",
    "pk",
    "pak",
    "bd",
    "bgd",
    "lk",
    "lka",
}

ASIA_ALLOWED_TERMS = {
    "asia",
    "south asia",
    "southern asia",
    "southeast asia",
    "bangladesh",
    "worldwide",
    "any",
    "global",
    "international",
    "anywhere",
}

OUTSIDE_ASIA_LOCATION_PATTERNS = [
    re.compile(r"\bmust be (a )?(u\.?s\.?|united states) (citizen|resident)\b", re.I),
    re.compile(r"\bu\.?s\.?\s*[- ]?only\b", re.I),
    re.compile(r"\bunited states\s*[- ]?only\b", re.I),
    re.compile(r"\buk\s*[- ]?only\b", re.I),
    re.compile(r"\bunited kingdom\s*[- ]?only\b", re.I),
    re.compile(r"\beurope\s*[- ]?only\b", re.I),
    re.compile(r"\beu\s*[- ]?only\b", re.I),
    re.compile(r"\bcanada\s*[- ]?only\b", re.I),
    re.compile(r"\baustralia\s*[- ]?only\b", re.I),
    re.compile(r"\bmust be (located|based|living) in (the )?(us|usa|u\.s\.|united states|uk|united kingdom|canada|australia|europe)\b", re.I),
]


def exact_job_id(raw_id: Any, url: Any = None, ciphertext: Any = None) -> str:
    """
    Normalize an Upwork job ID/ciphertext to digits/ID WITHOUT any leading `~02`, `~01`, or `~`
    prefix, while NEVER altering a single digit of the real ID.
    """
    # Check explicit ciphertext or URL first if raw_id is empty
    candidates = [raw_id, ciphertext, url]
    for cand in candidates:
        if cand is None:
            continue
        s = str(cand).strip()
        if not s:
            continue
        # Extract from full Upwork URL if passed (e.g. .../jobs/~022135360285762239516?utm=...)
        url_m = re.search(r"~(?:02|01)?(\d{10,25})", s)
        if url_m:
            return url_m.group(1)
        # Repeatedly strip leading ~02 / ~01 / ~ without ever mutating ID digits
        cleaned = s
        while cleaned.startswith("~"):
            if cleaned.startswith("~02") or cleaned.startswith("~01"):
                cleaned = cleaned[3:]
            else:
                cleaned = cleaned[1:]
        cleaned = cleaned.strip().split("?")[0].split("/")[0]
        if cleaned:
            return cleaned
    return ""


def build_apply_url(job_id: str) -> str:
    clean_id = exact_job_id(job_id)
    return f"https://www.upwork.com/nx/proposals/job/~02{clean_id}/apply/"


def build_details_url(job_id: str) -> str:
    clean_id = exact_job_id(job_id)
    return f"https://www.upwork.com/nx/find-work/details/~02{clean_id}"


def strip_em_dashes(text: str) -> str:
    """Remove any accidental em dashes (—) while keeping clean readable spacing."""
    if not text:
        return ""
    cleaned = text.replace(" — ", ", ").replace("—", ", ")
    # Also clean spaced en-dash used as em-dash
    cleaned = cleaned.replace(" – ", ", ")
    # Collapse accidental double commas or comma-spaces
    cleaned = re.sub(r",\s*,+", ",", cleaned)
    cleaned = re.sub(r"  +", " ", cleaned)
    return cleaned.strip()


def format_bd_time(raw_dt: Any) -> tuple[str, str]:
    """
    Convert any ISO/RFC timestamp or relative string to:
      (iso_utc_string, "6:25 PM (BD)" 12-hour AM/PM Bangladesh Time UTC+6).
    """
    if not raw_dt:
        now_utc = datetime.now(timezone.utc)
        return now_utc.isoformat(), _fmt_12h_bd(now_utc)

    if isinstance(raw_dt, (int, float)):
        ts = float(raw_dt)
        if ts > 1e12:
            ts = ts / 1000.0
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        return dt.isoformat(), _fmt_12h_bd(dt)

    s = str(raw_dt).strip()
    if not s:
        now_utc = datetime.now(timezone.utc)
        return now_utc.isoformat(), _fmt_12h_bd(now_utc)

    # Handle relative strings like "12 minutes ago" or "2 hours ago"
    rel_m = re.match(r"^(\d+)\s*(min|minute|minutes|hr|hour|hours|sec|second|seconds)\s+ago$", s, re.I)
    if rel_m:
        qty = int(rel_m.group(1))
        unit = rel_m.group(2).lower()
        now_utc = datetime.now(timezone.utc)
        if unit.startswith("sec"):
            dt = now_utc - timedelta(seconds=qty)
        elif unit.startswith("min"):
            dt = now_utc - timedelta(minutes=qty)
        else:
            dt = now_utc - timedelta(hours=qty)
        return dt.isoformat(), _fmt_12h_bd(dt)

    try:
        dt = date_parser.parse(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_utc = dt.astimezone(timezone.utc)
        return dt_utc.isoformat(), _fmt_12h_bd(dt_utc)
    except Exception:
        now_utc = datetime.now(timezone.utc)
        return now_utc.isoformat(), s


def _fmt_12h_bd(dt_utc: datetime) -> str:
    bd = dt_utc.astimezone(BD_TZ)
    hour12 = bd.hour % 12 or 12
    ampm = "AM" if bd.hour < 12 else "PM"
    return f"{bd.strftime('%b')} {bd.day}, {hour12}:{bd.minute:02d} {ampm} (BD)"


def is_description_truncated(text: Any) -> bool:
    """Return True if an Upwork job description looks empty or truncated from a search preview."""
    s = str(text or "").strip()
    if not s:
        return True
    low = s.lower()
    if low.endswith(("...", "…", "...more", "…more", "[more]", "(more)", "... more", "… more")):
        return True
    return False


HIGHLIGHTED_CATEGORIES = ("Documentary", "SaaS Video")

_DOC_CATEGORY_RE = re.compile(
    r"\b("
    r"documentary|documentaries|documantary|documantery|documentry|mini[\s-]?doc|docu[\s-]?series|"
    r"docu[\s-]?style|investigative|geopolitics|geopolitical|true[\s-]?crime|video[\s-]?essay|"
    r"history\s+(?:video|channel|youtube|doc)|historical\s+(?:video|doc|story|channel)|"
    r"storytelling\s+doc|archival\s+(?:footage|video|edit)|vox[\s-]?style|magnates[\s-]?media|"
    r"fern[\s-]?style|lemmino|biography\s+(?:video|channel)|wildlife\s+doc|sports\s+doc|"
    r"football\s+doc|faceless\s+(?:history|geography|science|crime|war|business)\s+(?:youtube|video|channel|doc)"
    r")\b",
    re.I,
)

_SAAS_CATEGORY_RE = re.compile(
    r"\b("
    r"saas(?:\s+video|\s+promo|\s+explainer|\s+demo|\s+product|\s+launch|\s+ad|\s+commercial)?|"
    r"app\s+(?:promo|promotional|launch|demo|explainer|walkthrough|showcase|trailer|teaser)|"
    r"mobile\s+app\s+(?:video|promo|demo|explainer|launch|ad)|"
    r"web\s+app\s+(?:video|promo|demo|explainer|launch|ad)|"
    r"website\s+(?:promo|promotional|launch|demo|explainer|walkthrough|showcase|trailer|video)|"
    r"web\s+(?:promo|launch\s+video|product\s+demo)|"
    r"software\s+(?:promo|demo|explainer|walkthrough|launch|tutorial|showcase|video)|"
    r"product\s+(?:demo|walkthrough|launch\s+video|explainer)|"
    r"ui[\s/]?ux\s+(?:demo|promo|animation|video|motion)|"
    r"dashboard\s+(?:demo|video|walkthrough)|"
    r"b2b\s+(?:software|saas)|startup\s+(?:promo|launch|explainer)\s+video|"
    r"screen\s+recording\s+(?:promo|demo|explainer)"
    r")\b",
    re.I,
)

_DOC_SEARCH_ALIASES = {
    "documentary", "documentaries", "documantary", "documantery",
    "documentry", "documntary", "doc", "docs", "docu", "mini doc",
    "minidoc", "mini-doc", "docuseries", "video essay",
}

_SAAS_SEARCH_ALIASES = {
    "saas", "sass", "saas video", "saas promo", "saas explainer",
    "app promo", "website promo", "web promo", "software promo",
    "product demo", "software demo", "app launch", "app demo",
    "saas demo", "web app promo",
}


def normalize_category_label(raw: Any) -> str:
    """Normalize category strings strictly to 'Documentary', 'SaaS Video', or ''."""
    s = str(raw or "").strip().lower()
    if not s:
        return ""
    if s in ("documentary", "doc", "docu", "documantary", "documantery", "documentry") or "document" in s:
        return "Documentary"
    if s in ("saas video", "saas", "sass", "app promo", "website promo", "software promo", "product demo") or "saas" in s:
        return "SaaS Video"
    return ""


def classify_job_category(job: dict[str, Any]) -> str:
    """
    Deterministic keyword classifier for highlighted categories.
    Always checks job title FIRST (highest signal — never trusts stale/misaligned niche labels
    over an explicit title match), then skills + description.
    Returns 'Documentary', 'SaaS Video', or '' (never forces unrelated jobs).
    """
    title = str(job.get("title") or "")
    desc = str(job.get("description") or "")
    skills_raw = job.get("skills") or job.get("skills_json") or []
    if isinstance(skills_raw, str):
        skills_text = skills_raw
    else:
        skills_text = " ".join(str(x) for x in skills_raw)

    # 1. Explicit title match always wins
    title_doc = bool(_DOC_CATEGORY_RE.search(title))
    title_saas = bool(_SAAS_CATEGORY_RE.search(title))
    if title_saas and not title_doc:
        return "SaaS Video"
    if title_doc and not title_saas:
        return "Documentary"
    if title_saas and title_doc:
        return "SaaS Video" if title.lower().find("saas") != -1 or title.lower().find("promo") != -1 else "Documentary"

    # 2. Check description + skills (ignore old generic niche field which can be stale/mismatched)
    body = f"{desc} {skills_text}"
    doc_hits = len(_DOC_CATEGORY_RE.findall(body))
    saas_hits = len(_SAAS_CATEGORY_RE.findall(body))
    # Avoid mislabeling wedding films that merely mention "documentary-style wedding filmmaking"
    is_wedding_title = bool(re.search(r"\bwedding\b", title, re.I))
    if saas_hits > 0 and saas_hits > doc_hits:
        return "SaaS Video"
    if doc_hits > 0 and doc_hits > saas_hits and not is_wedding_title:
        return "Documentary"
    if saas_hits > 0:
        return "SaaS Video"
    return ""


def match_search_category_aliases(query: str) -> set[str]:
    """Return highlighted category labels matching a user's search query (with typo/alias tolerance)."""
    q = re.sub(r"\s+", " ", str(query or "").strip().lower())
    if not q:
        return set()
    matched: set[str] = set()
    if q in _DOC_SEARCH_ALIASES or re.search(r"\bdocum[ae]nt[ae]?ry\b|\bdocu\b", q):
        matched.add("Documentary")
    if q in _SAAS_SEARCH_ALIASES or re.search(r"\bsa+s\b|\bapp\s+promo\b|\bwebsite\s+promo\b|\bproduct\s+demo\b", q):
        matched.add("SaaS Video")
    return matched


def parse_utc_datetime(raw_dt: Any) -> Optional[datetime]:
    if not raw_dt:
        return None
    if isinstance(raw_dt, (int, float)):
        ts = float(raw_dt)
        if ts > 1e12:
            ts /= 1000.0
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    try:
        dt = date_parser.parse(str(raw_dt))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _extract_budget_numbers(job: dict[str, Any]) -> tuple[str, Optional[float], Optional[float], Optional[float]]:
    """
    Returns (budget_type, fixed_amount, hourly_min, hourly_max).
    budget_type is 'fixed', 'hourly', or 'unknown'.
    """
    btype = str(job.get("budget_type") or "").lower().strip()
    fixed_amount = _to_float(job.get("fixed_amount"))
    hourly_min = _to_float(job.get("hourly_min"))
    hourly_max = _to_float(job.get("hourly_max"))
    text = str(job.get("budget_text") or "")

    if btype in ("fixed", "fixed_price", "fixed-price") or ("fixed" in text.lower() and "/hr" not in text.lower()):
        btype = "fixed"
    elif btype in ("hourly", "hourly_rate") or "/hr" in text.lower() or "hourly" in text.lower():
        btype = "hourly"

    # Parse from text if structured fields missing
    nums = [float(n.replace(",", "")) for n in re.findall(r"\$\s*([0-9][0-9,]*(?:\.[0-9]+)?)", text)]
    if not nums:
        nums = [float(n.replace(",", "")) for n in re.findall(r"\b([0-9]+(?:\.[0-9]+)?)\s*(?:usd|/hr|per hour)\b", text, re.I)]

    if btype == "fixed" and fixed_amount is None and nums:
        fixed_amount = max(nums)
    elif btype == "hourly":
        if hourly_min is None and hourly_max is None and nums:
            hourly_min = min(nums)
            hourly_max = max(nums)
        elif hourly_min is not None and hourly_max is None:
            hourly_max = hourly_min
        elif hourly_max is not None and hourly_min is None:
            hourly_min = hourly_max
    elif btype == "" and nums:
        # Infer from value range if clearly labeled
        if "/hr" in text.lower() or "hour" in text.lower():
            btype = "hourly"
            hourly_min = min(nums)
            hourly_max = max(nums)
        else:
            btype = "fixed"
            fixed_amount = max(nums)

    return btype or "unknown", fixed_amount, hourly_min, hourly_max


def _to_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        return float(str(val).replace("$", "").replace(",", "").strip())
    except Exception:
        return None


def _location_allows_asia(locations: list[str]) -> bool:
    if not locations:
        return True
    for loc in locations:
        low = str(loc).strip().lower()
        if not low:
            continue
        for ok in ASIA_ALLOWED_TERMS:
            if ok in low:
                return True
    return False


def stage1_hard_reject(job: dict[str, Any]) -> tuple[bool, str]:
    """
    Stage 1 — Local Deterministic Hard-Reject Filter ($0 Cost).
    Returns (is_rejected, exact_reason).
    """
    # 1. Blocked Countries: India, Pakistan, Bangladesh, Sri Lanka
    country = str(job.get("country") or "").strip()
    country_low = country.lower()
    if country_low in BLOCKED_COUNTRIES or any(
        blocked in country_low for blocked in ("india", "pakistan", "bangladesh", "sri lanka")
    ):
        return True, f"Blocked country: {country}"

    # 2. Very Low Budget:
    #    - Fixed $5–$30 (<= $30)
    #    - Hourly $3–$6/hr (including $3–$10/hr, $4–$10/hr)
    btype, fixed_amt, hr_min, hr_max = _extract_budget_numbers(job)
    if btype == "fixed" and fixed_amt is not None and 0 < fixed_amt <= 30.0:
        return True, f"Very low fixed budget: ${fixed_amt:g} (<= $30)"

    if btype == "hourly":
        if hr_max is not None and 0 < hr_max <= 6.0:
            return True, f"Very low hourly budget: ${hr_min or hr_max:g}-${hr_max:g}/hr"
        if hr_min is not None and hr_max is not None and hr_min <= 4.0 and hr_max <= 10.0:
            return True, f"Very low hourly range: ${hr_min:g}-${hr_max:g}/hr"
        if hr_min is not None and hr_max is None and 0 < hr_min <= 6.0:
            return True, f"Very low hourly budget: ${hr_min:g}/hr"

    # 3. Location Lock Outside Asia
    location_required = bool(job.get("location_required"))
    pref_locs = job.get("preferred_locations") or []
    if isinstance(pref_locs, str):
        pref_locs = [x.strip() for x in pref_locs.split(",") if x.strip()]

    if location_required and pref_locs and not _location_allows_asia(pref_locs):
        return True, f"Location lock outside Asia (required): {', '.join(pref_locs)}"

    # Also check explicit location-lock wording in description/title when location_required isn't set in API
    full_text = f"{job.get('title', '')}\n{job.get('description', '')}"
    for pat in OUTSIDE_ASIA_LOCATION_PATTERNS:
        m = pat.search(full_text)
        if m:
            return True, f"Location lock outside Asia in post: '{m.group(0)}'"

    # 4. English Proficiency Lock: Fluent or Native
    eng_level = str(job.get("english_level") or "").strip()
    eng_low = eng_level.lower()
    if eng_low in ("fluent", "native", "native_or_bilingual", "native or bilingual", "3", "4") or (
        "fluent" in eng_low or "native" in eng_low
    ):
        return True, f"English proficiency lock: {eng_level}"

    return False, ""


def stage2_detect_warnings(job: dict[str, Any]) -> list[str]:
    """
    Stage 2 — Local Deterministic Warning Flag Detector ($0 Cost).
    Returns list of Bangla `⚠️` warning strings.
    """
    warnings: list[str] = []

    # 1. Client Hire Rate < 70%
    hire_rate = job.get("client_hire_rate")
    jobs_posted = job.get("client_jobs_posted")
    if hire_rate is not None:
        try:
            hr_val = int(round(float(hire_rate)))
            if hr_val < 70 and (jobs_posted is None or int(jobs_posted) > 0):
                warnings.append(f"⚠️ Hire Rate {hr_val}% (৭০% এর নিচে)")
        except Exception:
            pass

    # 2. New Client (0 hires, $0 spent, or Payment Unverified)
    total_hires = job.get("client_total_hires")
    total_spent = job.get("client_total_spent")
    payment_verified = job.get("client_payment_verified")
    new_client_reasons = []
    if total_hires is not None and int(total_hires) == 0:
        new_client_reasons.append("০ হায়ার")
    if total_spent is not None and float(total_spent) == 0.0:
        new_client_reasons.append("$0 spent")
    if payment_verified is False:
        new_client_reasons.append("Payment Unverified")
    if new_client_reasons:
        warnings.append(f"⚠️ নতুন/ঝুঁকিপূর্ণ ক্লায়েন্ট ({', '.join(new_client_reasons)})")

    # 3. High open_jobs count or repeated identical open jobs without hiring
    open_jobs = int(job.get("client_open_jobs") or 0)
    open_job_titles = job.get("client_open_job_titles") or []
    repeated_detected = False
    if isinstance(open_job_titles, list) and len(open_job_titles) >= 2:
        normalized_titles = [
            re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", str(t).lower())).strip()
            for t in open_job_titles
            if str(t).strip()
        ]
        counts = Counter(normalized_titles)
        if any(c >= 2 for c in counts.values()):
            repeated_detected = True

    if open_jobs >= 5 and repeated_detected:
        warnings.append(f"⚠️ {open_jobs}টি ওপেন জব, একই জব বারবার পোস্ট করেও কাউকে হায়ার করেনি")
    elif repeated_detected:
        warnings.append("⚠️ একই জব বারবার পোস্ট করেছে কিন্তু হায়ার করেনি")
    elif open_jobs >= 5:
        warnings.append(f"⚠️ হাই ওপেন জব ({open_jobs}টি ওপেন জব, হায়ার না করে ফেলে রাখা)")

    # 4. Nigeria Client (always add ⚠️ Nigeria ক্লায়েন্ট)
    country_low = str(job.get("country") or "").strip().lower()
    if country_low in ("nigeria", "ng", "nga") or "nigeria" in country_low:
        warnings.append("⚠️ Nigeria ক্লায়েন্ট")

    # 5. Rating < 4.5★
    rating = job.get("client_rating")
    if rating is not None:
        try:
            r_val = float(rating)
            if 0 < r_val < 4.5:
                warnings.append(f"⚠️ কম রেটিং ({r_val:.2f}★)")
        except Exception:
            pass

    # 6. Preferred (non-required) location outside Asia
    location_required = bool(job.get("location_required"))
    pref_locs = job.get("preferred_locations") or []
    if isinstance(pref_locs, str):
        pref_locs = [x.strip() for x in pref_locs.split(",") if x.strip()]
    if not location_required and pref_locs and not _location_allows_asia(pref_locs):
        warnings.append(f"⚠️ পছন্দের লোকেশন: {', '.join(pref_locs)} (Required নয়)")

    # 7. High Connects cost (>= 18 Connects)
    connects = job.get("connects_required")
    if connects is not None:
        try:
            c_val = int(connects)
            if c_val >= 18:
                warnings.append(f"⚠️ হাই কানেক্টস ({c_val} Connects)")
        except Exception:
            pass

    return warnings
