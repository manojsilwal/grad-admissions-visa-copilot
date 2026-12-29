"""Live date-aware seasonal calendar + U.S. university & professor/lab scanner."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import Any

import httpx

USER_AGENT = "grad-visa-mcp/0.7.0"
HTTP_TIMEOUT_SECONDS = 8.0

OPENALEX_INSTITUTIONS_URL = "https://api.openalex.org/institutions"
OPENALEX_WORKS_URL = "https://api.openalex.org/works"
OPENALEX_AUTHORS_URL = "https://api.openalex.org/authors"
HIPOLABS_SEARCH_URL = "http://universities.hipolabs.com/search"

EMAIL_VERIFICATION_NOTE = (
    "Verify official .edu faculty email on the university department directory before sending."
)

VALID_SEASONS = ("fall", "spring", "summer", "winter")

US_STATE_ABBR: dict[str, str] = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "DC": "District of Columbia",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}
_STATE_NAME_TO_ABBR: dict[str, str] = {name.lower(): abbr for abbr, name in US_STATE_ABBR.items()}

_CURATED_US_UNIVERSITIES: list[dict[str, str]] = [
    {"name": "Purdue University", "state": "Indiana", "homepage_url": "https://www.purdue.edu/"},
    {"name": "Arizona State University", "state": "Arizona", "homepage_url": "https://www.asu.edu/"},
    {"name": "Georgia Institute of Technology", "state": "Georgia", "homepage_url": "https://www.gatech.edu/"},
    {"name": "University of Illinois Urbana-Champaign", "state": "Illinois", "homepage_url": "https://illinois.edu/"},
    {"name": "University of Michigan", "state": "Michigan", "homepage_url": "https://umich.edu/"},
    {"name": "The University of Texas at Austin", "state": "Texas", "homepage_url": "https://www.utexas.edu/"},
    {"name": "University of Washington", "state": "Washington", "homepage_url": "https://www.washington.edu/"},
    {"name": "University of California, Berkeley", "state": "California", "homepage_url": "https://www.berkeley.edu/"},
    {"name": "Stanford University", "state": "California", "homepage_url": "https://www.stanford.edu/"},
    {"name": "Massachusetts Institute of Technology", "state": "Massachusetts", "homepage_url": "https://www.mit.edu/"},
    {"name": "Carnegie Mellon University", "state": "Pennsylvania", "homepage_url": "https://www.cmu.edu/"},
    {"name": "Cornell University", "state": "New York", "homepage_url": "https://www.cornell.edu/"},
    {"name": "The Ohio State University", "state": "Ohio", "homepage_url": "https://www.osu.edu/"},
    {"name": "North Carolina State University", "state": "North Carolina", "homepage_url": "https://www.ncsu.edu/"},
    {"name": "University of Maryland, College Park", "state": "Maryland", "homepage_url": "https://umd.edu/"},
    {"name": "University of Florida", "state": "Florida", "homepage_url": "https://www.ufl.edu/"},
    {"name": "Virginia Tech", "state": "Virginia", "homepage_url": "https://www.vt.edu/"},
    {"name": "University of Minnesota Twin Cities", "state": "Minnesota", "homepage_url": "https://twin-cities.umn.edu/"},
]

_DEGREE_MARKER_RE = re.compile(
    r"(?:^(?:b\.?\s*s\.?|b\.?\s*a\.?|b\.?\s*eng\.?|bachelor(?:'s)?|m\.?\s*s\.?|m\.?\s*a\.?|"
    r"m\.?\s*eng\.?|mba|mpa|mph|msw|ph\.?\s*d\.?|master(?:'s)?|j\.?\s*d\.?|ll\.?\s*m\.?)\b|"
    r"\b(?:ph\.?\s*d\.?|mba|m\.?\s*eng\.?|b\.?\s*eng\.?|bachelor(?:'s)?|master(?:'s)?)$)",
    re.IGNORECASE,
)

_PROFESSIONAL_MAJOR_KEYWORDS = (
    "mba",
    "meng",
    "m.eng",
    "professional",
    "accounting",
    "finance",
    "analytics",
    "management",
    "marketing",
    "supply chain",
    "public administration",
    "mpa",
    "mph",
    "msw",
    "llm",
    "clinical",
)

_RESEARCH_MAJOR_KEYWORDS = (
    "phd",
    "ph.d",
    "thesis",
    "research",
    "neuroscience",
    "physics",
    "chemistry",
    "biology",
    "bioinformatics",
    "robotics",
    "machine learning",
    "artificial intelligence",
)


def _normalize_level(application_level: str | None) -> str:
    raw = (application_level or "graduate").strip().lower()
    if raw in {"undergrad", "undergraduate", "bachelor", "bachelors"}:
        return "undergraduate"
    return "graduate"


def _season_deadlines(season: str, intake_year: int, level: str) -> tuple[date, date, str]:
    """Return (priority_deadline, regular_deadline, base_note) for a U.S. intake."""
    if season == "fall":
        if level == "undergraduate":
            return (
                date(intake_year - 1, 11, 1),
                date(intake_year, 1, 15),
                "Primary U.S. undergraduate intake. EA/ED/priority scholarships typically close Nov 1; regular decision Jan 15.",
            )
        return (
            date(intake_year - 1, 12, 1),
            date(intake_year, 1, 15),
            "Primary U.S. graduate intake with the widest funding (RA/TA/GA and fellowship) availability. Verify exact department deadlines.",
        )
    if season == "spring":
        return (
            date(intake_year - 1, 9, 1),
            date(intake_year - 1, 10, 15),
            "Secondary intake starting in January. Fewer funded spots and PhD cohorts than Fall; verify program availability.",
        )
    if season == "summer":
        return (
            date(intake_year, 2, 1),
            date(intake_year, 3, 15),
            "Smaller intake starting May/June; commonly available for select coursework, online-hybrid, or transfer programs.",
        )
    # winter
    return (
        date(intake_year - 1, 7, 1),
        date(intake_year - 1, 8, 15),
        "Limited intake mostly offered by rolling-admission, transfer, community college, quarter-system, or select programs.",
    )


def _classify_season_status(days_until_priority: int, days_until_regular: int) -> str:
    if days_until_regular < 0:
        return "closed"
    if days_until_regular <= 30 or 0 <= days_until_priority <= 14:
        return "closing_soon"
    if days_until_regular <= 150:
        return "open_now"
    return "upcoming"


def compute_upcoming_seasons(
    application_level: str = "graduate",
    today: date | None = None,
) -> dict[str, Any]:
    """Compute chronological upcoming U.S. admissions seasons relative to today."""
    level = _normalize_level(application_level)
    ref_date = today if today is not None else datetime.now(timezone.utc).date()

    candidates: list[dict[str, Any]] = []
    for year in range(ref_date.year - 1, ref_date.year + 3):
        for season in VALID_SEASONS:
            priority_dt, regular_dt, base_note = _season_deadlines(season, year, level)
            days_until_priority = (priority_dt - ref_date).days
            days_until_regular = (regular_dt - ref_date).days
            if days_until_regular < -90 or days_until_regular > 485:
                continue
            status = _classify_season_status(days_until_priority, days_until_regular)
            if status == "closed":
                note = f"Regular deadline passed ({regular_dt.isoformat()}). Consider the next open intake. {base_note}"
            elif days_until_priority < 0:
                note = f"Priority deadline passed ({priority_dt.isoformat()}), regular window remains open until {regular_dt.isoformat()}. {base_note}"
            else:
                note = base_note

            candidates.append(
                {
                    "season": season,
                    "year": year,
                    "term": f"{season.capitalize()} {year}",
                    "status": status,
                    "priority_deadline": priority_dt.isoformat(),
                    "regular_deadline": regular_dt.isoformat(),
                    "days_until_priority": days_until_priority,
                    "days_until_regular": days_until_regular,
                    "notes": note,
                }
            )

    candidates.sort(key=lambda item: (item["regular_deadline"], item["priority_deadline"], item["term"]))

    # Pick recommended_next_term as earliest non-closed Fall/Spring/Summer
    # (preferring Fall/Spring when currently open or closing soon).
    open_primary = [
        item
        for item in candidates
        if item["season"] in {"fall", "spring"} and item["status"] in {"closing_soon", "open_now"}
    ]
    non_closed_core = [
        item
        for item in candidates
        if item["season"] in {"fall", "spring", "summer"} and item["status"] != "closed"
    ]
    non_closed_any = [item for item in candidates if item["status"] != "closed"]

    if open_primary:
        recommended_next_term = open_primary[0]["term"]
    elif non_closed_core:
        recommended_next_term = non_closed_core[0]["term"]
    elif non_closed_any:
        recommended_next_term = non_closed_any[0]["term"]
    else:
        recommended_next_term = f"Fall {ref_date.year + 1}"

    return {
        "today": ref_date.isoformat(),
        "application_level": level,
        "recommended_next_term": recommended_next_term,
        "seasons": candidates,
    }


def _select_season_entry(seasonal: dict[str, Any], season: str | None) -> dict[str, Any]:
    entries: list[dict[str, Any]] = seasonal.get("seasons") or []
    if season:
        target = season.strip().lower()
        if target in VALID_SEASONS:
            non_closed = [e for e in entries if e["season"] == target and e["status"] != "closed"]
            if non_closed:
                return non_closed[0]
            matching = [e for e in entries if e["season"] == target]
            if matching:
                return matching[0]

    rec_term = seasonal.get("recommended_next_term", "")
    for entry in entries:
        if entry["term"] == rec_term:
            return entry
    if entries:
        return entries[0]
    return {
        "term": rec_term or "Fall 2027",
        "priority_deadline": "",
        "regular_deadline": "",
        "status": "upcoming",
    }


def _normalize_state_filter(state: str) -> tuple[str, str]:
    """Return (full_name_lower, abbr_lower) for matching U.S. states."""
    cleaned = (state or "").strip()
    if not cleaned:
        return "", ""
    upper = cleaned.upper()
    if upper in US_STATE_ABBR:
        return US_STATE_ABBR[upper].lower(), upper.lower()
    lower = cleaned.lower()
    if lower in _STATE_NAME_TO_ABBR:
        return lower, _STATE_NAME_TO_ABBR[lower].lower()
    return lower, lower


def _state_matches(candidate_state: str, filter_full: str, filter_abbr: str) -> bool:
    if not filter_full and not filter_abbr:
        return True
    cand = (candidate_state or "").strip().lower()
    if not cand:
        return False
    if cand in {filter_full, filter_abbr}:
        return True
    return filter_full in cand or (len(filter_abbr) == 2 and cand == filter_abbr)


def _suggest_program(major: str, level: str) -> str:
    cleaned = (major or "").strip()
    if not cleaned:
        return "B.S. Computer Science" if level == "undergraduate" else "MS Computer Science"
    if _DEGREE_MARKER_RE.search(cleaned):
        return cleaned
    prefix = "B.S." if level == "undergraduate" else "MS"
    return f"{prefix} {cleaned}"


def _suggest_route(major: str, level: str) -> str:
    if level == "undergraduate":
        return "common_app_direct"
    lowered = (major or "").strip().lower()
    if any(kw in lowered for kw in _RESEARCH_MAJOR_KEYWORDS):
        return "professor_ra_ta_ga"
    if any(kw in lowered for kw in _PROFESSIONAL_MAJOR_KEYWORDS):
        return "direct_university_rep"
    return "hybrid_both"


def _funding_signal(level: str, route: str) -> str:
    if level == "undergraduate":
        return "Merit scholarships, honors awards & institutional aid (verify international aid eligibility)"
    if route == "professor_ra_ta_ga":
        return "Faculty RA/TA/GA & fellowship funding typical (verify lab funding cycle)"
    if route == "direct_university_rep":
        return "Department merit scholarships & limited assistantships (confirm on program portal)"
    return "Check both department scholarships and faculty RA/TA/GA assistantships"


def _make_http_client() -> httpx.Client:
    return httpx.Client(
        timeout=HTTP_TIMEOUT_SECONDS,
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
    )


def _fetch_openalex_universities(
    client: httpx.Client,
    query: str,
    filter_full: str,
    filter_abbr: str,
    limit: int,
) -> list[dict[str, str]]:
    per_page = min(50, max(limit * 3 if filter_full else limit, limit))
    params: dict[str, Any] = {
        "filter": "country_code:US,type:education",
        "per-page": per_page,
    }
    cleaned_query = (query or "").strip()
    if cleaned_query:
        params["search"] = cleaned_query
    elif filter_full:
        params["search"] = filter_full.title()
    else:
        params["sort"] = "cited_by_count:desc"

    resp = client.get(OPENALEX_INSTITUTIONS_URL, params=params)
    resp.raise_for_status()
    payload = resp.json()
    results = payload.get("results") or []

    parsed: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in results:
        if not isinstance(item, dict):
            continue
        name = (item.get("display_name") or "").strip()
        if not name or name.lower() in seen:
            continue
        geo = item.get("geo") or {}
        country_code = (geo.get("country_code") or "US").upper()
        if country_code != "US":
            continue
        region = (geo.get("region") or "").strip()
        if not _state_matches(region, filter_full, filter_abbr):
            continue
        seen.add(name.lower())
        parsed.append(
            {
                "name": name,
                "country": "US",
                "state": region,
                "homepage_url": (item.get("homepage_url") or "").strip(),
                "ror_or_id": (item.get("ror") or item.get("id") or "").strip(),
            }
        )
        if len(parsed) >= limit:
            break
    return parsed


def _fetch_hipolabs_universities(
    client: httpx.Client,
    query: str,
    filter_full: str,
    filter_abbr: str,
    limit: int,
) -> list[dict[str, str]]:
    params: dict[str, Any] = {"country": "United States"}
    cleaned_query = (query or "").strip()
    if cleaned_query:
        params["name"] = cleaned_query

    resp = client.get(HIPOLABS_SEARCH_URL, params=params)
    resp.raise_for_status()
    results = resp.json()
    if not isinstance(results, list):
        return []

    parsed: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in results:
        if not isinstance(item, dict):
            continue
        name = (item.get("name") or "").strip()
        if not name or name.lower() in seen:
            continue
        state_prov = (item.get("state-province") or "").strip()
        if not _state_matches(state_prov, filter_full, filter_abbr):
            continue
        web_pages = item.get("web_pages") or []
        homepage = str(web_pages[0]).strip() if web_pages else ""
        seen.add(name.lower())
        parsed.append(
            {
                "name": name,
                "country": "US",
                "state": state_prov,
                "homepage_url": homepage,
                "ror_or_id": "",
            }
        )
        if len(parsed) >= limit:
            break
    return parsed


def _curated_fallback_universities(
    query: str,
    filter_full: str,
    filter_abbr: str,
    limit: int,
) -> list[dict[str, str]]:
    q = (query or "").strip().lower()
    state_pool = [
        item
        for item in _CURATED_US_UNIVERSITIES
        if _state_matches(item["state"], filter_full, filter_abbr)
    ]
    if q:
        matches = [
            item
            for item in state_pool
            if q in item["name"].lower() or q in item["state"].lower()
        ]
        pool = matches if matches else (state_pool if state_pool else _CURATED_US_UNIVERSITIES)
    else:
        pool = state_pool if state_pool else _CURATED_US_UNIVERSITIES

    return [
        {
            "name": item["name"],
            "country": "US",
            "state": item["state"],
            "homepage_url": item["homepage_url"],
            "ror_or_id": "",
        }
        for item in pool[:limit]
    ]


def scan_universities(
    query: str = "",
    major: str = "",
    application_level: str = "graduate",
    season: str | None = None,
    state: str = "",
    limit: int = 8,
    today: date | None = None,
) -> dict[str, Any]:
    """Scan U.S. universities via OpenAlex -> Hipolabs -> curated offline fallback."""
    clamped_limit = max(1, min(20, int(limit)))
    level = _normalize_level(application_level)
    seasonal = compute_upcoming_seasons(application_level=level, today=today)
    chosen_season = _select_season_entry(seasonal, season)
    filter_full, filter_abbr = _normalize_state_filter(state)

    suggested_program = _suggest_program(major, level)
    suggested_route = _suggest_route(major, level)
    funding_signal = _funding_signal(level, suggested_route)

    source = "curated_fallback"
    raw_universities: list[dict[str, str]] = []

    try:
        with _make_http_client() as client:
            try:
                raw_universities = _fetch_openalex_universities(
                    client, query, filter_full, filter_abbr, clamped_limit
                )
                if raw_universities:
                    source = "openalex"
            except (httpx.HTTPError, ValueError):
                raw_universities = []

            if not raw_universities:
                try:
                    raw_universities = _fetch_hipolabs_universities(
                        client, query, filter_full, filter_abbr, clamped_limit
                    )
                    if raw_universities:
                        source = "hipolabs"
                except (httpx.HTTPError, ValueError):
                    raw_universities = []
    except Exception:
        raw_universities = []

    if not raw_universities:
        source = "curated_fallback"
        raw_universities = _curated_fallback_universities(
            query, filter_full, filter_abbr, clamped_limit
        )

    universities = [
        {
            "name": uni["name"],
            "country": "US",
            "state": uni["state"],
            "homepage_url": uni["homepage_url"],
            "ror_or_id": uni["ror_or_id"],
            "suggested_program": suggested_program,
            "suggested_term": chosen_season["term"],
            "priority_deadline": chosen_season["priority_deadline"],
            "final_deadline": chosen_season["regular_deadline"],
            "intake_status": chosen_season["status"],
            "suggested_route": suggested_route,
            "funding_signal": funding_signal,
        }
        for uni in raw_universities[:clamped_limit]
    ]

    return {
        "source": source,
        "today": seasonal["today"],
        "application_level": seasonal["application_level"],
        "recommended_next_term": seasonal["recommended_next_term"],
        "seasons": seasonal["seasons"],
        "universities": universities,
    }


def _short_openalex_id(full_id: str) -> str:
    cleaned = (full_id or "").strip().rstrip("/")
    if not cleaned:
        return ""
    return cleaned.rsplit("/", 1)[-1]


def _enrich_author_metrics(
    client: httpx.Client,
    professors: list[dict[str, Any]],
) -> None:
    """Best-effort enrichment of total works_count/cited_by_count from OpenAlex /authors."""
    short_ids = [_short_openalex_id(p.get("openalex_id", "")) for p in professors]
    short_ids = [sid for sid in short_ids if sid.startswith("A")]
    if not short_ids:
        return
    try:
        resp = client.get(
            OPENALEX_AUTHORS_URL,
            params={
                "filter": f"openalex_id:{'|'.join(short_ids)}",
                "per-page": len(short_ids),
            },
        )
        resp.raise_for_status()
        payload = resp.json()
        by_id: dict[str, dict[str, Any]] = {}
        for item in payload.get("results") or []:
            if not isinstance(item, dict):
                continue
            sid = _short_openalex_id(item.get("id") or "")
            if sid:
                by_id[sid] = item
        for prof in professors:
            sid = _short_openalex_id(prof.get("openalex_id", ""))
            author_meta = by_id.get(sid)
            if not author_meta:
                continue
            if author_meta.get("works_count") is not None:
                prof["works_count"] = int(author_meta["works_count"])
            if author_meta.get("cited_by_count") is not None:
                prof["cited_by_count"] = int(author_meta["cited_by_count"])
            if not prof.get("orcid") and author_meta.get("orcid"):
                prof["orcid"] = str(author_meta["orcid"]).strip()
    except (httpx.HTTPError, ValueError, TypeError):
        return


def _build_outreach_hook(top_paper: dict[str, Any] | None, topic: str) -> str:
    topic_label = (topic or "your research area").strip()
    if top_paper and top_paper.get("title"):
        title = top_paper["title"]
        year = top_paper.get("year")
        year_part = f" ({year})" if year else ""
        return (
            f'Reference their paper "{title}"{year_part} and explain briefly how your background connects to {topic_label}.'
        )
    return f"Reference a recent publication from their lab and explain how your background aligns with {topic_label}."


def _fallback_professors_response(university: str, topic: str, reason: str) -> dict[str, Any]:
    topic_clause = f" on '{topic}'" if topic else ""
    return {
        "source": "fallback",
        "university": university,
        "topic": topic,
        "professors": [],
        "note": (
            f"Unable to retrieve live faculty matches for '{university}'{topic_clause} ({reason}). "
            "Retry shortly or check the official university department directory and Google Scholar. "
            f"{EMAIL_VERIFICATION_NOTE}"
        ),
    }


def scan_professors(
    university: str,
    topic: str,
    limit: int = 6,
) -> dict[str, Any]:
    """Find distinct real authors/faculty at a U.S. university via OpenAlex."""
    clamped_limit = max(1, min(15, int(limit)))
    uni_query = (university or "").strip()
    topic_query = (topic or "").strip()

    if not uni_query:
        return _fallback_professors_response(
            university="",
            topic=topic_query,
            reason="university name is required",
        )

    try:
        with _make_http_client() as client:
            inst_resp = client.get(
                OPENALEX_INSTITUTIONS_URL,
                params={
                    "filter": "country_code:US",
                    "search": uni_query,
                    "per-page": 3,
                },
            )
            inst_resp.raise_for_status()
            inst_results = (inst_resp.json() or {}).get("results") or []
            if not inst_results:
                return _fallback_professors_response(
                    uni_query,
                    topic_query,
                    "no matching U.S. institution found in OpenAlex",
                )

            lower_query = uni_query.lower()
            chosen_inst = next(
                (
                    item
                    for item in inst_results
                    if isinstance(item, dict)
                    and (item.get("display_name") or "").strip().lower() == lower_query
                ),
                inst_results[0],
            )
            inst_full_id = (chosen_inst.get("id") or "").strip()
            inst_short_id = _short_openalex_id(inst_full_id)
            inst_name = (chosen_inst.get("display_name") or uni_query).strip()
            if not inst_short_id:
                return _fallback_professors_response(
                    uni_query,
                    topic_query,
                    "matched institution lacked an OpenAlex ID",
                )

            works_params: dict[str, Any] = {
                "filter": f"authorships.institutions.id:{inst_short_id}",
                "sort": "cited_by_count:desc",
                "per-page": 25,
            }
            if topic_query:
                works_params["search"] = topic_query

            works_resp = client.get(OPENALEX_WORKS_URL, params=works_params)
            works_resp.raise_for_status()
            works_results = (works_resp.json() or {}).get("results") or []

            authors_map: dict[str, dict[str, Any]] = {}
            for work in works_results:
                if not isinstance(work, dict):
                    continue
                paper_title = (work.get("display_name") or work.get("title") or "").strip()
                if not paper_title:
                    continue
                paper_year = work.get("publication_year")
                primary_loc = work.get("primary_location") or {}
                paper_url = (
                    (work.get("doi") or "").strip()
                    or (primary_loc.get("landing_page_url") or "").strip()
                    or (work.get("id") or "").strip()
                )
                paper_citations = int(work.get("cited_by_count") or 0)
                paper_entry = {
                    "title": paper_title,
                    "year": paper_year,
                    "url": paper_url,
                    "cited_by_count": paper_citations,
                }

                for authorship in work.get("authorships") or []:
                    if not isinstance(authorship, dict):
                        continue
                    insts = authorship.get("institutions") or []
                    if insts:
                        inst_match = any(
                            _short_openalex_id((inst or {}).get("id") or "") == inst_short_id
                            for inst in insts
                            if isinstance(inst, dict)
                        )
                        if not inst_match:
                            continue

                    author = authorship.get("author") or {}
                    display_name = (author.get("display_name") or "").strip()
                    if not display_name:
                        continue
                    author_id = (author.get("id") or "").strip()
                    key = author_id or display_name.lower()
                    record = authors_map.get(key)
                    if record is None:
                        record = {
                            "name": display_name,
                            "institution": inst_name,
                            "openalex_id": author_id,
                            "openalex_url": author_id,
                            "orcid": (author.get("orcid") or "").strip(),
                            "works_count": 0,
                            "cited_by_count": 0,
                            "_seen_titles": set(),
                            "recent_papers": [],
                        }
                        authors_map[key] = record
                    elif not record["orcid"] and author.get("orcid"):
                        record["orcid"] = str(author["orcid"]).strip()

                    title_key = paper_title.lower()
                    if title_key not in record["_seen_titles"]:
                        record["_seen_titles"].add(title_key)
                        record["recent_papers"].append(paper_entry)
                        record["works_count"] += 1
                        record["cited_by_count"] += paper_citations

            if not authors_map:
                return _fallback_professors_response(
                    inst_name,
                    topic_query,
                    "no matching publications/authors found for that institution and topic",
                )

            ranked = sorted(
                authors_map.values(),
                key=lambda item: (
                    item["cited_by_count"],
                    item["works_count"],
                    len(item["recent_papers"]),
                ),
                reverse=True,
            )[:clamped_limit]

            professors: list[dict[str, Any]] = []
            for rec in ranked:
                papers = sorted(
                    rec["recent_papers"],
                    key=lambda p: (p["cited_by_count"], p["year"] or 0),
                    reverse=True,
                )[:3]
                professors.append(
                    {
                        "name": rec["name"],
                        "institution": rec["institution"],
                        "openalex_id": rec["openalex_id"],
                        "openalex_url": rec["openalex_url"],
                        "orcid": rec["orcid"],
                        "works_count": rec["works_count"],
                        "cited_by_count": rec["cited_by_count"],
                        "recent_papers": papers,
                        "outreach_hook": _build_outreach_hook(papers[0] if papers else None, topic_query),
                        "email_verification_note": EMAIL_VERIFICATION_NOTE,
                    }
                )

            _enrich_author_metrics(client, professors)

            return {
                "source": "openalex",
                "university": inst_name,
                "topic": topic_query,
                "professors": professors,
                "note": (
                    f"Found {len(professors)} researcher(s) at {inst_name} via OpenAlex"
                    f"{f' for {topic_query!r}' if topic_query else ''}. {EMAIL_VERIFICATION_NOTE}"
                ),
            }
    except httpx.HTTPError as exc:
        return _fallback_professors_response(
            uni_query,
            topic_query,
            f"network or API error: {type(exc).__name__}",
        )
    except ValueError:
        return _fallback_professors_response(
            uni_query,
            topic_query,
            "invalid JSON response from OpenAlex",
        )
