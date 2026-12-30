"""Pure-Python heuristic visa approval probability & financial affordability estimator.

Zero external dependencies. Evaluates consular 214(b) readiness factors for:
- J-1 Intern (pre-graduation & recent-grad internships)
- F-1 Graduate (MS / PhD / MBA)
- F-1 Undergraduate (Bachelor's)
"""

from __future__ import annotations

import re
from typing import Any

DISCLAIMER = (
    "Heuristic readiness estimate based on consular 214(b) factors — "
    "not an official U.S. Embassy decision."
)

# Curated tier recognition for honest institutional strength weighting
_TOP_UNIVERSITIES = (
    "mit",
    "massachusetts institute of technology",
    "stanford",
    "harvard",
    "caltech",
    "carnegie mellon",
    "cmu",
    "berkeley",
    "cornell",
    "princeton",
    "yale",
    "columbia",
    "university of michigan",
    "georgia tech",
    "georgia institute of technology",
    "uiuc",
    "illinois",
    "ut austin",
    "texas at austin",
    "university of washington",
    "purdue",
    "wisconsin",
    "uw-madison",
    "maryland",
    "ucla",
    "ucsd",
)

_MID_UNIVERSITIES = (
    "georgia (uga)",
    "university of georgia",
    "north carolina state",
    "ncsu",
    "arizona state",
    "asu",
    "minnesota",
    "colorado boulder",
    "texas at dallas",
    "utd",
    "michigan state",
    "south florida",
    "usf",
    "ohio state",
    "university of florida",
    "virginia tech",
    "northeastern",
    "penn state",
)

_STRONG_J1_HOSTS = (
    "four seasons",
    "ritz-carlton",
    "ritz carlton",
    "marriott",
    "hilton",
    "hyatt",
    "omni",
    "broadmoor",
    "disney",
    "intercontinental",
    "st. regis",
    "mandarin oriental",
    "rosewood",
    "fairmont",
)

_REPUTABLE_J1_SPONSORS = (
    "hrc international",
    "alliance abroad",
    "ciee",
    "interexchange",
    "intrax",
    "cultural vistas",
    "spirit cultural",
    "geovisions",
    "wise foundation",
)

_HOSPITALITY_KEYWORDS = (
    "hotel",
    "hospitality",
    "culinary",
    "tourism",
    "resort",
    "f&b",
    "food & beverage",
    "front office",
    "event management",
    "lodging",
)


def _clamp(val: int | float, low: int, high: int) -> int:
    return max(low, min(high, int(round(val))))


def _status_for(score: int, max_score: int) -> str:
    ratio = score / max_score if max_score > 0 else 0.0
    if ratio >= 0.72:
        return "ok"
    if ratio >= 0.45:
        return "warn"
    return "bad"


def _band_for(pct: int) -> str:
    if pct >= 75:
        return "Strong"
    if pct >= 60:
        return "Moderate-High"
    if pct >= 45:
        return "Moderate"
    return "Needs Work"


def _parse_int_opt(val: Any) -> int | None:
    if val is None or val == "":
        return None
    if isinstance(val, bool):
        return None
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return None


def _parse_float_opt(val: Any) -> float | None:
    if val is None or val == "":
        return None
    if isinstance(val, bool):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _parse_gpa_4(text: str) -> tuple[float | None, str]:
    """Parse GPA or percentage string into a normalized 4.0 scale."""
    raw = (text or "").strip()
    if not raw:
        return None, ""
    lower = raw.lower()

    # Check explicit "X / 4" or "X/4.0"
    m = re.search(r"([0-4](?:\.\d{1,2})?)\s*/\s*4(?:\.0+)?", lower)
    if m:
        v = float(m.group(1))
        return max(0.0, min(4.0, v)), f"{v:.2f}/4.0"

    # Check percentage "85%"
    m = re.search(r"(\d{2}(?:\.\d{1,2})?)\s*%", lower)
    if m:
        pct = float(m.group(1))
        if 0 <= pct <= 100:
            gpa = max(0.0, min(4.0, (pct / 100.0) * 4.0 + (0.2 if pct >= 75 else 0.0)))
            return min(4.0, gpa), f"{pct:.1f}%"

    # Check 10-point scale "8.5/10"
    m = re.search(r"(\d{1,2}(?:\.\d{1,2})?)\s*/\s*10(?:\.0+)?", lower)
    if m:
        v10 = float(m.group(1))
        if 0 <= v10 <= 10:
            gpa = max(0.0, min(4.0, (v10 / 10.0) * 4.0))
            return gpa, f"{v10:.2f}/10"

    # Plain number like "3.75"
    m = re.search(r"\b([0-4](?:\.\d{1,2})?)\b", lower)
    if m:
        v = float(m.group(1))
        if v <= 4.0:
            return v, f"{v:.2f}/4.0"

    if "distinction" in lower or "first class" in lower:
        return 3.7, raw
    if "second class" in lower or "merit" in lower:
        return 3.1, raw

    return None, raw


def _parse_test_scores(text: str) -> dict[str, Any]:
    raw = (text or "").strip()
    lower = raw.lower()
    out: dict[str, Any] = {
        "raw": raw,
        "ielts": None,
        "toefl": None,
        "duolingo": None,
        "gre": None,
        "gmat": None,
        "sat": None,
        "act": None,
        "oral_ok": False,
    }
    if not raw:
        return out

    m = re.search(r"ielts\s*[:=]?\s*(\d(?:\.\d)?)", lower)
    if m:
        v = float(m.group(1))
        if 1.0 <= v <= 9.0:
            out["ielts"] = v

    m = re.search(r"toefl\s*[:=]?\s*(\d{2,3})", lower)
    if m:
        v = int(m.group(1))
        if 0 <= v <= 120:
            out["toefl"] = v

    m = re.search(r"(?:duolingo|det)\s*[:=]?\s*(\d{2,3})", lower)
    if m:
        v = int(m.group(1))
        if 10 <= v <= 160:
            out["duolingo"] = v

    m = re.search(r"gre\s*[:=]?\s*(\d{3})", lower)
    if m:
        v = int(m.group(1))
        if 260 <= v <= 340:
            out["gre"] = v

    m = re.search(r"gmat\s*[:=]?\s*(\d{3})", lower)
    if m:
        v = int(m.group(1))
        if 200 <= v <= 805:
            out["gmat"] = v

    m = re.search(r"sat\s*[:=]?\s*(\d{3,4})", lower)
    if m:
        v = int(m.group(1))
        if 400 <= v <= 1600:
            out["sat"] = v

    m = re.search(r"act\s*[:=]?\s*(\d{1,2})", lower)
    if m:
        v = int(m.group(1))
        if 1 <= v <= 36:
            out["act"] = v

    if any(
        kw in lower
        for kw in ("oral", "fluent", "english-medium", "english medium", "interview passed", "sponsor passed")
    ):
        out["oral_ok"] = True

    return out


def _english_score_strength(parsed: dict[str, Any]) -> tuple[float, str]:
    """Return normalized 0..1 English strength and human-readable label."""
    ielts = parsed.get("ielts")
    if ielts is not None:
        if ielts >= 7.5:
            return 1.0, f"IELTS {ielts}"
        if ielts >= 7.0:
            return 0.9, f"IELTS {ielts}"
        if ielts >= 6.5:
            return 0.78, f"IELTS {ielts}"
        if ielts >= 6.0:
            return 0.55, f"IELTS {ielts}"
        return 0.3, f"IELTS {ielts}"

    toefl = parsed.get("toefl")
    if toefl is not None:
        if toefl >= 102:
            return 1.0, f"TOEFL {toefl}"
        if toefl >= 92:
            return 0.88, f"TOEFL {toefl}"
        if toefl >= 80:
            return 0.74, f"TOEFL {toefl}"
        if toefl >= 70:
            return 0.52, f"TOEFL {toefl}"
        return 0.3, f"TOEFL {toefl}"

    det = parsed.get("duolingo")
    if det is not None:
        if det >= 130:
            return 0.92, f"Duolingo {det}"
        if det >= 115:
            return 0.78, f"Duolingo {det}"
        if det >= 105:
            return 0.62, f"Duolingo {det}"
        return 0.35, f"Duolingo {det}"

    if parsed.get("oral_ok"):
        return 0.72, "Oral / English-medium noted"

    return 0.0, ""


def _institution_tier(names: list[str], level: str) -> tuple[str, int, str]:
    joined = " | ".join(n.lower() for n in names if n)
    if not joined:
        return "none", 6, "No target host/university added yet."

    if level == "internship":
        if any(k in joined for k in _STRONG_J1_HOSTS):
            return "top", 14, "Recognized hospitality/enterprise host brand strengthens DS-7002 credibility."
        if any(k in joined for k in _REPUTABLE_J1_SPONSORS):
            return "mid", 12, "Reputable designated J-1 sponsor tracked; confirm final host property."
        return "standard", 10, "Custom host/sponsor tracked — verify Department of State designation."

    if any(k in joined for k in _TOP_UNIVERSITIES):
        return "top", 14, "Highly recognized U.S. institution(s) on your list."
    if any(k in joined for k in _MID_UNIVERSITIES):
        return "mid", 12, "Strong accredited U.S. university list."
    return "standard", 10, "Verify SEVP accreditation and program ranking details."


def _compute_internship_financials(
    profile: dict[str, Any],
    overrides: dict[str, Any],
) -> tuple[int, dict[str, Any], list[str], list[str], list[str]]:
    route = str(
        overrides.get("application_route")
        or profile.get("application_route")
        or profile.get("recommended_route")
        or "direct_host_plus_sponsor"
    )
    is_full_placement = route == "j1_sponsor_placement"
    sponsor_fee = 3200 if is_full_placement else 1750
    sevis_fee = 220
    mrv_fee = 185
    flight_est = 1100

    housing = str(
        overrides.get("housing_provided")
        if "housing_provided" in overrides
        else profile.get("housing_provided") or ""
    ).strip().lower()
    if housing == "included":
        settlement_deposit = 0
        monthly_living = 400
        housing_label = "Included staff housing"
    elif housing == "subsidized":
        settlement_deposit = 300
        monthly_living = 850
        housing_label = "Subsidized housing"
    else:
        housing = "self_paid"
        settlement_deposit = 800
        monthly_living = 1450
        housing_label = "Self-paid housing"

    duration = _parse_int_opt(
        overrides.get("internship_duration_months")
        if "internship_duration_months" in overrides
        else profile.get("internship_duration_months")
    )
    duration = max(1, min(24, duration if duration is not None else 12))

    monthly_stipend = _parse_int_opt(
        overrides.get("expected_stipend_monthly_usd")
        if "expected_stipend_monthly_usd" in overrides
        else profile.get("expected_stipend_monthly_usd")
    )
    monthly_stipend = max(0, monthly_stipend if monthly_stipend is not None else 0)

    available_budget = _parse_int_opt(
        overrides.get("annual_budget_usd")
        if "annual_budget_usd" in overrides
        else profile.get("annual_budget_usd")
    )
    available_budget = max(0, available_budget if available_budget is not None else 0)

    upfront_cost = sponsor_fee + sevis_fee + mrv_fee + flight_est + settlement_deposit
    net_outcome = (monthly_stipend - monthly_living) * duration - upfront_cost
    annual_cost_est = upfront_cost + monthly_living * min(duration, 12)

    cost_items = [
        {
            "label": (
                "J-1 Sponsor Fee (Full Placement)"
                if is_full_placement
                else "J-1 Sponsor Fee (Self-Arranged DS-2019)"
            ),
            "amount_usd": sponsor_fee,
        },
        {"label": "J-1 SEVIS I-901 Fee", "amount_usd": sevis_fee},
        {"label": "DS-160 / MRV Visa Fee", "amount_usd": mrv_fee},
        {"label": "Round-Trip Flight Estimate", "amount_usd": flight_est},
    ]
    if settlement_deposit > 0:
        cost_items.append(
            {"label": f"Initial Settlement / Deposit ({housing_label})", "amount_usd": settlement_deposit}
        )

    strengths: list[str] = []
    risks: list[str] = []
    tips: list[str] = []
    actions: list[str] = []

    if is_full_placement:
        tips.append("Apply directly to hotel/host HR and use a self-arranged J-1 sponsor to save ~$1,450 in sponsor fees.")
    if housing == "self_paid":
        tips.append("Target resort/hotel hosts offering included or subsidized staff housing to cut living costs by $600–$1,050/month.")
    if monthly_stipend < 1500:
        tips.append("Prioritize paid J-1 hosts ($1,800+/mo or hourly + shift meals) so your stipend offsets living and upfront fees.")
    if not tips:
        tips.append("Keep a liquid buffer of at least 1 month of expenses even when housing is included.")

    if monthly_stipend >= monthly_living and net_outcome >= 0:
        verdict = "Self-Sustaining"
        score = 23 if available_budget >= upfront_cost or upfront_cost <= 3600 else 20
        strengths.append(
            f"Self-sustaining J-1 budget: est. net +${net_outcome:,} over {duration} months ({housing_label})."
        )
    elif net_outcome >= -3000 or (
        monthly_stipend >= monthly_living * 0.85 and available_budget >= upfront_cost
    ):
        verdict = "Manageable"
        score = 18 if available_budget >= upfront_cost else 15
        if available_budget < upfront_cost:
            risks.append(
                f"Available budget (${available_budget:,}) is below upfront J-1 cost (${upfront_cost:,})."
            )
            actions.append(f"Prepare at least ${upfront_cost:,} in liquid sponsor/family buffer for upfront fees & flights.")
    elif available_budget >= upfront_cost and (
        monthly_stipend >= monthly_living * 0.6 or available_budget >= max(0, -net_outcome)
    ):
        verdict = "Tight — Reduce Upfront Cost"
        score = 11
        risks.append(
            f"Tight J-1 cash flow: est. net ${net_outcome:,} over {duration} months with ${upfront_cost:,} upfront."
        )
        actions.append("Switch to a self-arranged sponsor or subsidized-housing host to cut upfront/monthly burn.")
    else:
        verdict = "Too Expensive — Seek Paid + Housing Host"
        score = 5
        risks.append(
            f"High out-of-pocket burden: est. net ${net_outcome:,} over {duration} months "
            f"(upfront ${upfront_cost:,} vs budget ${available_budget:,})."
        )
        actions.append("Avoid unpaid/low-stipend full-placement deals; target paid hosts with staff housing.")

    # Bonus/adjustment for clear budget proof
    if available_budget >= upfront_cost and score < 25:
        score = _clamp(score + 2, 0, 25)
    elif monthly_stipend == 0 and available_budget < upfront_cost:
        score = _clamp(score - 2, 0, 25)

    breakdown = {
        "mode": "internship",
        "upfront_cost_usd": upfront_cost,
        "monthly_stipend_usd": monthly_stipend,
        "monthly_living_usd": monthly_living,
        "duration_months": duration,
        "net_outcome_usd": net_outcome,
        "annual_cost_estimate_usd": annual_cost_est,
        "available_budget_usd": available_budget,
        "affordability_verdict": verdict,
        "cost_items": cost_items,
        "cost_saving_tips": tips,
    }
    return score, breakdown, strengths, risks, actions


def _compute_degree_financials(
    profile: dict[str, Any],
    overrides: dict[str, Any],
    level: str,
    tier: str,
) -> tuple[int, dict[str, Any], list[str], list[str], list[str]]:
    is_ug = level == "undergraduate"
    if tier == "top":
        annual_cost_est = 66000 if is_ug else 58000
    elif tier == "mid":
        annual_cost_est = 42000 if is_ug else 38000
    else:
        annual_cost_est = 36000 if is_ug else 34000

    funding_source = str(
        overrides.get("funding_source")
        if "funding_source" in overrides
        else profile.get("funding_source") or ""
    ).strip().lower()
    available_budget = _parse_int_opt(
        overrides.get("annual_budget_usd")
        if "annual_budget_usd" in overrides
        else profile.get("annual_budget_usd")
    )
    available_budget = max(0, available_budget if available_budget is not None else 0)

    sevis_fee = 350
    mrv_fee = 185
    flight_est = 1100
    settlement = 1500
    upfront_cost = sevis_fee + mrv_fee + flight_est + settlement

    effective_annual_covered = available_budget
    if funding_source == "assistantship_scholarship":
        effective_annual_covered = max(available_budget, int(annual_cost_est * 0.85))
    elif funding_source == "mixed" and available_budget == 0:
        effective_annual_covered = int(annual_cost_est * 0.5)

    annual_gap = annual_cost_est - effective_annual_covered
    net_outcome = effective_annual_covered - annual_cost_est - upfront_cost

    cost_items = [
        {"label": "Estimated Tuition & Living (Year 1)", "amount_usd": annual_cost_est},
        {"label": "F-1 SEVIS I-901 Fee", "amount_usd": sevis_fee},
        {"label": "DS-160 / MRV Visa Fee", "amount_usd": mrv_fee},
        {"label": "Flight & Initial Settlement Estimate", "amount_usd": flight_est + settlement},
    ]

    strengths: list[str] = []
    risks: list[str] = []
    tips: list[str] = []
    actions: list[str] = []

    if funding_source == "assistantship_scholarship":
        verdict = "Self-Sustaining"
        score = 24 if available_budget >= int(annual_cost_est * 0.25) or available_budget == 0 else 25
        strengths.append("Assistantship / scholarship funding significantly strengthens 214(b) & I-20 credibility.")
        tips.append("Bring the official signed funding/scholarship letter showing exact tuition waiver and stipend.")
    elif available_budget >= annual_cost_est:
        verdict = "Self-Sustaining"
        score = 23 if funding_source in {"family_savings", "mixed"} else 21
        strengths.append(f"Reported annual budget (${available_budget:,}) covers est. Year 1 cost (${annual_cost_est:,}).")
        tips.append("Keep liquid bank statements seasoned for 3–6 months before your consular interview.")
    elif available_budget >= int(annual_cost_est * 0.8) or (
        funding_source in {"family_savings", "education_loan", "mixed"}
        and available_budget >= int(annual_cost_est * 0.7)
    ):
        verdict = "Manageable"
        score = 18 if funding_source != "education_loan" else 16
        tips.append("Target merit scholarships or RA/TA/GA waivers to eliminate the remaining gap.")
        if annual_gap > 0:
            actions.append(f"Document how the remaining ~${annual_gap:,}/yr gap is covered via loan/scholarship/savings.")
    elif available_budget >= int(annual_cost_est * 0.45):
        verdict = "Tight — Reduce Upfront Cost"
        score = 11
        risks.append(
            f"Budget gap: est. Year 1 cost is ~${annual_cost_est:,} vs reported ${available_budget:,}."
        )
        tips.append("Prioritize lower-tuition public universities or apply before priority RA/TA/merit deadlines.")
        actions.append("Add lower-cost backup schools or secure an education loan sanction letter before visa filing.")
    else:
        verdict = "Too Expensive — Seek Paid + Housing Host"
        score = 5
        risks.append(
            f"Underfunded relative to I-20 estimate (~${annual_cost_est:,}/yr vs ${available_budget:,} entered)."
        )
        tips.append("Enter your full family savings + loan + scholarship budget, or target funded assistantships.")
        actions.append("Secure documented funding (savings, loan sanction, or scholarship) matching your I-20 amount.")

    if funding_source == "education_loan":
        tips.append("Carry the official bank loan sanction letter plus sponsor income proof for the interview.")

    breakdown = {
        "mode": "degree",
        "upfront_cost_usd": upfront_cost,
        "monthly_stipend_usd": 0,
        "monthly_living_usd": round((annual_cost_est * 0.42) / 12),
        "duration_months": 12,
        "net_outcome_usd": net_outcome,
        "annual_cost_estimate_usd": annual_cost_est,
        "available_budget_usd": available_budget,
        "affordability_verdict": verdict,
        "cost_items": cost_items,
        "cost_saving_tips": tips,
    }
    return score, breakdown, strengths, risks, actions


def compute_visa_probability(
    workspace: dict[str, Any],
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute a transparent heuristic visa readiness & financial affordability estimate.

    Never mutates ``workspace``. ``overrides`` lets users simulate "what-if" changes
    (e.g., higher stipend, included housing, better IELTS, assistantship, home ties)
    without writing to the database.
    """
    ov = dict(overrides or {})
    prof = dict(workspace.get("student_profile") or {})
    tables = workspace.get("tables") or {}
    unis = list(tables.get("universities") or [])
    docs = list(tables.get("documents") or [])
    visa_sessions = list(tables.get("visa_qa_sessions") or [])

    level = str(ov.get("application_level") or prof.get("application_level") or "graduate").strip().lower()
    if level not in {"undergraduate", "graduate", "internship"}:
        level = "graduate"

    visa_type = (
        "J-1 Intern"
        if level == "internship"
        else ("F-1 Undergraduate" if level == "undergraduate" else "F-1 Graduate")
    )

    program = str(
        ov.get("target_us_program")
        or prof.get("target_us_program")
        or prof.get("target_us_master_program")
        or ""
    )
    major = str(ov.get("bachelor_major") or prof.get("bachelor_major") or "")
    prior_edu = str(
        ov.get("prior_education")
        or prof.get("prior_education")
        or prof.get("bachelor_degree")
        or ""
    )
    exp = str(ov.get("research_or_work_experience") or prof.get("research_or_work_experience") or "")

    gpa_text = str(
        ov.get("gpa_or_percentage") if "gpa_or_percentage" in ov else prof.get("gpa_or_percentage") or ""
    )
    gpa_4, gpa_label = _parse_gpa_4(gpa_text)

    tests_text = str(
        ov.get("test_scores_summary") if "test_scores_summary" in ov else prof.get("test_scores_summary") or ""
    )
    parsed_tests = _parse_test_scores(tests_text)

    strengths: list[str] = []
    risks: list[str] = []
    actions: list[str] = []

    # 1. Academic & Training Fit (max 20)
    if gpa_4 is None:
        acad_score = 11
        acad_detail = "Add your GPA or percentage for a sharper academic fit estimate."
    elif gpa_4 >= 3.6:
        acad_score = 19
        acad_detail = f"Strong academic standing ({gpa_label})."
        strengths.append(f"Strong academic record ({gpa_label}).")
    elif gpa_4 >= 3.2:
        acad_score = 16
        acad_detail = f"Solid academic standing ({gpa_label})."
    elif gpa_4 >= 2.8:
        acad_score = 12
        acad_detail = f"Acceptable academic standing ({gpa_label}); pair with strong experience/SOP."
        risks.append(f"Moderate GPA ({gpa_label}) may invite closer academic-fit questioning.")
    else:
        acad_score = 8
        acad_detail = f"Lower GPA ({gpa_label}); prepare a crisp explanation and highlight improvement."
        risks.append(f"Low GPA ({gpa_label}) increases consular scrutiny on academic preparedness.")
        actions.append("Prepare a concise 20-second explanation of GPA trend and practical strengths.")

    combined_text = f"{program} {major} {prior_edu} {exp}".lower()
    if level == "internship":
        if any(k in combined_text for k in _HOSPITALITY_KEYWORDS) and (
            "hotel" in prior_edu.lower()
            or "hospitality" in prior_edu.lower()
            or "bhm" in prior_edu.lower()
            or "culinary" in prior_edu.lower()
            or "tourism" in prior_edu.lower()
            or "hospitality" in major.lower()
        ):
            acad_score = _clamp(acad_score + 2, 0, 20)
            acad_detail += " Direct degree-to-internship alignment for DS-7002."
            strengths.append("Strong degree-to-internship alignment supports J-1 training purpose.")
        elif exp.strip():
            acad_score = _clamp(acad_score + 1, 0, 20)
    else:
        if exp.strip():
            acad_score = _clamp(acad_score + 1, 0, 20)
            if len(exp.strip()) >= 25:
                acad_detail += " Relevant work/research experience supports program fit."
    acad_score = _clamp(acad_score, 0, 20)

    # 2. Institution / Host & Sponsor Strength (max 15)
    override_tier = str(ov.get("university_tier") or "").strip().lower()
    override_inst = ov.get("selected_institution") or ov.get("universities")
    if override_tier in {"top", "mid", "any", "standard"}:
        if override_tier == "top":
            tier, inst_score, inst_detail = (
                "top",
                14,
                "Simulated top-tier host/institution strengthens consular credibility.",
            )
        elif override_tier == "mid":
            tier, inst_score, inst_detail = (
                "mid",
                12,
                "Simulated accredited mid-tier institution / designated J-1 sponsor.",
            )
        else:
            tier, inst_score, inst_detail = (
                "standard",
                10,
                "Simulated standard accredited institution / custom J-1 host.",
            )
    else:
        if isinstance(override_inst, str) and override_inst.strip():
            inst_names = [override_inst.strip()]
        elif isinstance(override_inst, list):
            inst_names = [str(x.get("name") if isinstance(x, dict) else x) for x in override_inst]
        else:
            inst_names = [str(u.get("name") or "") for u in unis]
        tier, inst_score, inst_detail = _institution_tier(inst_names, level)
    if tier == "top":
        strengths.append(inst_detail)
    elif tier == "none":
        actions.append("Add at least 1–3 target hosts/universities to anchor your readiness score.")

    # 3. English & Standardized Tests (max 15)
    eng_ratio, eng_label = _english_score_strength(parsed_tests)
    if level == "internship":
        if eng_ratio >= 0.78:
            test_score = _clamp(11 + eng_ratio * 4, 0, 15)
            test_detail = f"Strong English communication ({eng_label}) for sponsor oral screening."
            strengths.append(f"Strong English profile ({eng_label}).")
        elif eng_ratio >= 0.55:
            test_score = 11
            test_detail = f"Adequate English ({eng_label}); practice hotel/workplace oral answers."
        elif eng_ratio > 0:
            test_score = 7
            test_detail = f"English score ({eng_label}) is below many J-1 host cutoffs."
            risks.append(f"English score ({eng_label}) may slow sponsor oral screening.")
            actions.append("Practice spoken English mock interviews and consider retaking IELTS/Duolingo.")
        else:
            test_score = 6
            test_detail = "No English score or oral screening noted yet."
            actions.append("Add your IELTS/TOEFL/Duolingo score or note sponsor oral interview status.")
    else:
        eng_pts = eng_ratio * 9.0 if eng_ratio > 0 else 2.5
        std_pts = 0.0
        std_label = ""
        if level == "undergraduate":
            sat = parsed_tests.get("sat")
            act = parsed_tests.get("act")
            if sat is not None:
                std_label = f"SAT {sat}"
                std_pts = 6.0 if sat >= 1400 else (4.5 if sat >= 1250 else 3.0)
            elif act is not None:
                std_label = f"ACT {act}"
                std_pts = 6.0 if act >= 31 else (4.5 if act >= 26 else 3.0)
            else:
                std_pts = 3.0  # test-optional baseline
        else:
            gre = parsed_tests.get("gre")
            gmat = parsed_tests.get("gmat")
            if gre is not None:
                std_label = f"GRE {gre}"
                std_pts = 6.0 if gre >= 320 else (4.5 if gre >= 308 else 3.0)
            elif gmat is not None:
                std_label = f"GMAT {gmat}"
                std_pts = 6.0 if gmat >= 680 else (4.5 if gmat >= 600 else 3.0)
            else:
                std_pts = 3.0  # GRE-optional baseline

        test_score = _clamp(eng_pts + std_pts, 0, 15)
        parts = [p for p in (eng_label, std_label) if p]
        if parts:
            test_detail = "Parsed: " + ", ".join(parts) + "."
            if test_score >= 12:
                strengths.append(f"Competitive test profile ({', '.join(parts)}).")
        else:
            test_detail = "No English or standardized test scores entered yet."
            risks.append("Missing English test score lowers readiness confidence.")
            actions.append("Enter your IELTS/TOEFL/Duolingo and GRE/SAT scores (if applicable).")

    # 4. Financials & Affordability (max 25)
    if level == "internship":
        fin_score, fin_breakdown, fin_strengths, fin_risks, fin_actions = _compute_internship_financials(
            prof, ov
        )
    else:
        fin_score, fin_breakdown, fin_strengths, fin_risks, fin_actions = _compute_degree_financials(
            prof, ov, level, tier
        )
    strengths.extend(fin_strengths)
    risks.extend(fin_risks)
    actions.extend(fin_actions)

    # 5. Documents Readiness (max 10)
    if "docs_ready_pct" in ov and ov["docs_ready_pct"] is not None:
        docs_pct = max(0.0, min(100.0, float(ov["docs_ready_pct"])))
        doc_detail = f"Simulated document readiness: {int(round(docs_pct))}%."
    elif docs:
        ready_count = sum(1 for d in docs if str(d.get("status")) in {"ready", "submitted"})
        in_prog = sum(1 for d in docs if str(d.get("status")) == "in_progress")
        docs_pct = ((ready_count + 0.4 * in_prog) / len(docs)) * 100.0
        doc_detail = f"{ready_count}/{len(docs)} documents ready/submitted ({in_prog} in progress)."
    else:
        docs_pct = 0.0
        doc_detail = "No documents tracked yet."

    doc_score = _clamp((docs_pct / 100.0) * 10.0, 0, 10)
    if docs_pct >= 75:
        strengths.append("Document checklist is well prepared.")
    elif docs_pct < 40:
        risks.append("Many required application/visa documents are still missing.")
        actions.append(
            "Complete core J-1 docs (NOC, DS-7002, DS-2019, $220 SEVIS) first."
            if level == "internship"
            else "Prioritize I-20 financial proof, transcripts, and English score sends."
        )

    # 6. Home Ties & Mock Interview Practice (max 15)
    home_ties = str(
        ov.get("home_ties_summary") if "home_ties_summary" in ov else prof.get("home_ties_summary") or ""
    ).strip()
    ht_lower = home_ties.lower()

    ties_pts = 0
    if home_ties:
        ties_pts = 6
        strong_markers = (
            "return",
            "graduate",
            "graduation",
            "final year",
            "degree",
            "family business",
            "job offer",
            "career",
            "property",
            "enrollment",
            "noc",
            "semester",
            "bachelor",
        )
        if len(home_ties) >= 40 and any(k in ht_lower for k in strong_markers):
            ties_pts = 9
            strengths.append("Clear home-country ties documented for 214(b) review.")
        elif any(k in ht_lower for k in strong_markers):
            ties_pts = 8
    else:
        risks.append("No home-country ties summary written yet (critical for 214(b) approval).")
        actions.append(
            "Write a 1–2 sentence return-to-complete-degree plan (NOC, remaining semesters, career goals)."
            if level == "internship"
            else "Document concrete home-country career/family ties in Setup."
        )

    ov_sessions = _parse_int_opt(ov.get("visa_qa_sessions"))
    ov_avg = _parse_float_opt(ov.get("visa_avg_readiness"))
    if ov_sessions is not None or ov_avg is not None:
        s_count = ov_sessions if ov_sessions is not None else len(visa_sessions)
        avg_r = ov_avg if ov_avg is not None else (
            sum(float(v.get("readiness_score") or 3) for v in visa_sessions) / len(visa_sessions)
            if visa_sessions
            else 0.0
        )
    elif visa_sessions:
        s_count = len(visa_sessions)
        avg_r = sum(float(v.get("readiness_score") or 3) for v in visa_sessions) / s_count
    else:
        s_count = 0
        avg_r = 0.0

    if s_count >= 3 and avg_r >= 4.0:
        prac_pts = 6
    elif s_count >= 2 and avg_r >= 3.5:
        prac_pts = 5
    elif s_count >= 1:
        prac_pts = 3 if avg_r >= 3.0 else 2
    else:
        prac_pts = 0
        actions.append("Complete at least 3 timed mock visa Q&As (30–45 seconds each).")

    ht_score = _clamp(ties_pts + prac_pts, 0, 15)
    ht_detail = (
        f"Home ties: {'documented' if home_ties else 'missing'}. "
        f"Mock practice: {s_count} session(s)"
        + (f", avg {avg_r:.1f}/5." if s_count > 0 else ".")
    )

    factors = [
        {
            "key": "academic_fit",
            "label": "Academic & Training Fit",
            "score": acad_score,
            "max_score": 20,
            "status": _status_for(acad_score, 20),
            "detail": acad_detail,
        },
        {
            "key": "institution_strength",
            "label": "Host / Sponsor Strength" if level == "internship" else "Institution Strength",
            "score": inst_score,
            "max_score": 15,
            "status": _status_for(inst_score, 15),
            "detail": inst_detail,
        },
        {
            "key": "test_english",
            "label": "English Screening" if level == "internship" else "English & Standardized Tests",
            "score": test_score,
            "max_score": 15,
            "status": _status_for(test_score, 15),
            "detail": test_detail,
        },
        {
            "key": "financials",
            "label": "Financials & Affordability",
            "score": fin_score,
            "max_score": 25,
            "status": _status_for(fin_score, 25),
            "detail": (
                f"{fin_breakdown['affordability_verdict']}: "
                + (
                    f"net ${fin_breakdown['net_outcome_usd']:,} over {fin_breakdown['duration_months']} mo, upfront ${fin_breakdown['upfront_cost_usd']:,}."
                    if level == "internship"
                    else f"budget ${fin_breakdown['available_budget_usd']:,} vs est. ${fin_breakdown['annual_cost_estimate_usd']:,}/yr."
                )
            ),
        },
        {
            "key": "documents",
            "label": "Document Readiness",
            "score": doc_score,
            "max_score": 10,
            "status": _status_for(doc_score, 10),
            "detail": doc_detail,
        },
        {
            "key": "home_ties_practice",
            "label": "Home Ties & Mock Practice",
            "score": ht_score,
            "max_score": 15,
            "status": _status_for(ht_score, 15),
            "detail": ht_detail,
        },
    ]

    raw_total = sum(f["score"] for f in factors)
    probability_pct = _clamp(raw_total, 15, 92)
    band = _band_for(probability_pct)

    # Deduplicate while preserving order
    def _dedupe(items: list[str]) -> list[str]:
        seen: set[str] = set()
        out_list: list[str] = []
        for item in items:
            if item and item not in seen:
                seen.add(item)
                out_list.append(item)
        return out_list

    return {
        "visa_type": visa_type,
        "probability_pct": probability_pct,
        "band": band,
        "factors": factors,
        "strengths": _dedupe(strengths)[:5],
        "risks": _dedupe(risks)[:5],
        "action_items": _dedupe(actions)[:5],
        "financial_breakdown": fin_breakdown,
        "disclaimer": DISCLAIMER,
    }
