"""Live date-aware seasonal calendar + U.S. university & professor/lab scanner."""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import date, datetime, timezone
from typing import Any

import httpx

logger = logging.getLogger("grad_visa_mcp.discovery")

USER_AGENT = "grad-visa-mcp/0.9.0"
HTTP_TIMEOUT_SECONDS = 8.0
DEEPSEEK_TIMEOUT_SECONDS = 25.0

OPENALEX_INSTITUTIONS_URL = "https://api.openalex.org/institutions"
OPENALEX_WORKS_URL = "https://api.openalex.org/works"
OPENALEX_AUTHORS_URL = "https://api.openalex.org/authors"
HIPOLABS_SEARCH_URL = "http://universities.hipolabs.com/search"
TAVILY_SEARCH_URL = "https://api.tavily.com/search"

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}")
_CODE_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)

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


_INTERNSHIP_LEVELS = {
    "internship",
    "intern",
    "j1",
    "j-1",
    "hospitality_intern",
    "trainee",
}

_INTERNSHIP_AFFORDABILITY_RANK: dict[str, int] = {
    "affordable": 0,
    "moderate": 1,
    "expensive": 2,
}

_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "hospitality": (
        "hospitality",
        "hotel",
        "hotels",
        "bhm",
        "culinary",
        "resort",
        "resorts",
        "tourism",
        "lodging",
        "food and beverage",
        "food & beverage",
        "f&b",
        "front desk",
        "housekeeping",
        "banquet",
        "event management",
        "disney",
    ),
    "food_science": (
        "food science",
        "food_science",
        "food tech",
        "food technology",
        "btech food",
        "b.tech food",
        "nutrition",
        "food safety",
        "culinary science",
        "dairy",
        "bioprocess",
    ),
    "cs_it": (
        "cs_it",
        "cs",
        "it",
        "computer science",
        "software",
        "swe",
        "programming",
        "developer",
        "data science",
        "machine learning",
        "ai",
        "cybersecurity",
        "information technology",
    ),
    "business": (
        "business",
        "finance",
        "accounting",
        "management",
        "marketing",
        "consulting",
        "advisory",
        "economics",
        "supply chain",
        "mba",
    ),
    "engineering": (
        "engineering",
        "mechanical",
        "electrical",
        "civil",
        "industrial",
        "aerospace",
        "automation",
        "manufacturing",
        "co-op",
        "coop",
    ),
}

_CURATED_J1_INTERNSHIPS: list[dict[str, Any]] = [
    # --- Hospitality / Hotel Management Hosts ---
    {
        "name": "The Broadmoor",
        "state": "Colorado",
        "homepage_url": "https://www.broadmoor.com/careers",
        "suggested_program": "J-1 Hospitality & Resort Management Internship",
        "funding_signal": "Paid hourly stipend (~$2,750/mo) + low-cost resort employee housing option",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "hospitality",
        "estimated_upfront_usd": 3100,
        "estimated_monthly_stipend_usd": 2750,
        "housing_option": "included",
        "affordability_tier": "affordable",
        "tags": ("hospitality", "hotel", "resort", "culinary", "tourism", "luxury", "front desk", "f&b"),
        "notes": "Historic five-star Colorado resort with seasonal J-1 hospitality/culinary rotations and on-site employee housing options. Confirm exact housing fee deductions in offer letter.",
    },
    {
        "name": "Walt Disney World Hospitality",
        "state": "Florida",
        "homepage_url": "https://jobs.disneycareers.com/",
        "suggested_program": "J-1 Hospitality Operations & Guest Experience Internship",
        "funding_signal": "Paid hourly stipend (~$2,600/mo) + subsidized Flamingo Crossings housing",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "hospitality",
        "estimated_upfront_usd": 3200,
        "estimated_monthly_stipend_usd": 2600,
        "housing_option": "subsidized",
        "affordability_tier": "affordable",
        "tags": ("hospitality", "hotel", "resort", "tourism", "theme park", "culinary", "guest services", "disney"),
        "notes": "Large-scale structured international hospitality rotations with payroll-deducted housing community. Verify J-1 sponsor eligibility and peak-season intake dates directly.",
    },
    {
        "name": "Omni Hotels & Resorts",
        "state": "Texas",
        "homepage_url": "https://www.omnihotels.com/about-omni-hotels/careers",
        "suggested_program": "J-1 Hotel Operations & F&B Management Internship",
        "funding_signal": "Paid stipend (~$2,650/mo) + subsidized housing at select resort properties",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "hospitality",
        "estimated_upfront_usd": 3400,
        "estimated_monthly_stipend_usd": 2650,
        "housing_option": "subsidized",
        "affordability_tier": "affordable",
        "tags": ("hospitality", "hotel", "resort", "culinary", "f&b", "front desk", "tourism", "bhm"),
        "notes": "Major U.S. luxury hotel and resort operator offering rooms division and culinary training plans. Pair with a designated J-1 sponsor for DS-7002 and DS-2019 issuance.",
    },
    {
        "name": "Hilton Worldwide",
        "state": "Virginia",
        "homepage_url": "https://jobs.hilton.com/",
        "suggested_program": "J-1 Hotel Management & Rooms Division Internship",
        "funding_signal": "Paid stipend (~$2,800/mo) + subsidized housing at select properties",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "hospitality",
        "estimated_upfront_usd": 4100,
        "estimated_monthly_stipend_usd": 2800,
        "housing_option": "subsidized",
        "affordability_tier": "moderate",
        "tags": ("hospitality", "hotel", "bhm", "rooms division", "f&b", "culinary", "tourism", "management"),
        "notes": "Global hotel group with strong J-1 rotational plans across front office, banquets, and culinary teams. Requires a U.S. Dept. of State designated J-1 sponsor for DS-2019.",
    },
    {
        "name": "Marriott International",
        "state": "Maryland",
        "homepage_url": "https://careers.marriott.com/",
        "suggested_program": "J-1 Hotel Management & Hospitality Leadership Internship",
        "funding_signal": "Paid stipend (~$2,850/mo) + subsidized housing at select resort locations",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "hospitality",
        "estimated_upfront_usd": 4200,
        "estimated_monthly_stipend_usd": 2850,
        "housing_option": "subsidized",
        "affordability_tier": "moderate",
        "tags": ("hospitality", "hotel", "bhm", "culinary", "resort", "f&b", "front desk", "tourism"),
        "notes": "Largest U.S. hotel portfolio with structured DS-7002 rotational training across managed and resort properties. Confirm property-specific housing and hourly wage before committing.",
    },
    {
        "name": "Hyatt Hotels",
        "state": "Illinois",
        "homepage_url": "https://careers.hyatt.com/",
        "suggested_program": "J-1 Hospitality & Culinary Management Internship",
        "funding_signal": "Paid stipend (~$2,750/mo) + subsidized housing at select resort sites",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "hospitality",
        "estimated_upfront_usd": 4300,
        "estimated_monthly_stipend_usd": 2750,
        "housing_option": "subsidized",
        "affordability_tier": "moderate",
        "tags": ("hospitality", "hotel", "bhm", "culinary", "resort", "f&b", "tourism", "banquet"),
        "notes": "Strong J-1 track record across Hyatt Regency and resort kitchens/operations. Plan 8–12 weeks lead time for DS-7002 review and embassy visa scheduling.",
    },
    {
        "name": "The Ritz-Carlton",
        "state": "Florida",
        "homepage_url": "https://careers.marriott.com/brands/the-ritz-carlton/",
        "suggested_program": "J-1 Luxury Hotel Operations & Culinary Internship",
        "funding_signal": "Paid stipend (~$3,000/mo); self-paid housing in high-cost luxury markets",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "hospitality",
        "estimated_upfront_usd": 5400,
        "estimated_monthly_stipend_usd": 3000,
        "housing_option": "self_paid",
        "affordability_tier": "expensive",
        "tags": ("hospitality", "hotel", "luxury", "resort", "culinary", "bhm", "f&b", "tourism"),
        "notes": "Prestigious luxury brand ideal for hospitality careers; budget higher upfront savings for deposits and transport in coastal resort markets. Requires designated J-1 sponsor.",
    },
    {
        "name": "Four Seasons Resorts",
        "state": "Florida",
        "homepage_url": "https://jobs.fourseasons.com/",
        "suggested_program": "J-1 Luxury Resort & Food/Beverage Internship",
        "funding_signal": "Paid stipend (~$3,100/mo); typically self-paid housing near luxury resorts",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "hospitality",
        "estimated_upfront_usd": 5600,
        "estimated_monthly_stipend_usd": 3100,
        "housing_option": "self_paid",
        "affordability_tier": "expensive",
        "tags": ("hospitality", "hotel", "luxury", "resort", "culinary", "bhm", "f&b", "tourism"),
        "notes": "High-prestige luxury hospitality experience with strong stipend, though higher upfront cost if employee housing is unavailable at the target property.",
    },
    # --- U.S. Dept. of State Designated J-1 Sponsors ---
    {
        "name": "InterExchange Career Training",
        "state": "New York",
        "homepage_url": "https://www.interexchange.org/travel-abroad/career-training-usa/",
        "suggested_program": "J-1 Self-Placed Sponsor & DS-2019 Processing",
        "funding_signal": "Lower sponsor fee model (~$2,900 upfront est.); stipend paid by host (~$2,400/mo)",
        "recommended_route": "j1_sponsor_placement",
        "host_type": "j1_sponsor",
        "field": "hospitality",
        "estimated_upfront_usd": 2900,
        "estimated_monthly_stipend_usd": 2400,
        "housing_option": "self_paid",
        "affordability_tier": "affordable",
        "tags": ("hospitality", "hotel", "culinary", "tourism", "j1 sponsor", "ds-2019", "business", "engineering", "cs_it"),
        "notes": "Cost-effective U.S. designated J-1 sponsor for students who already hold a host offer or apply directly. Confirm exact DS-2019, insurance, and $220 SEVIS fee totals.",
    },
    {
        "name": "Alliance Abroad Group",
        "state": "Texas",
        "homepage_url": "https://www.allianceabroad.com/",
        "suggested_program": "J-1 Hospitality Placement & DS-2019 Sponsorship",
        "funding_signal": "Full placement + DS-2019 sponsor; host stipend (~$2,550/mo) with housing leads",
        "recommended_route": "j1_sponsor_placement",
        "host_type": "j1_sponsor",
        "field": "hospitality",
        "estimated_upfront_usd": 3600,
        "estimated_monthly_stipend_usd": 2550,
        "housing_option": "subsidized",
        "affordability_tier": "affordable",
        "tags": ("hospitality", "hotel", "resort", "culinary", "tourism", "j1 sponsor", "ds-2019", "placement"),
        "notes": "Designated J-1 sponsor specializing in U.S. hotel, resort, and culinary placements with coordinated host matching and housing guidance.",
    },
    {
        "name": "CIEE Exchange",
        "state": "Maine",
        "homepage_url": "https://www.ciee.org/go-abroad/work/internship-usa",
        "suggested_program": "J-1 Internship USA Sponsor & Placement Support",
        "funding_signal": "Established designated sponsor (~$4,200 upfront est.); host stipend (~$2,500/mo)",
        "recommended_route": "j1_sponsor_placement",
        "host_type": "j1_sponsor",
        "field": "hospitality",
        "estimated_upfront_usd": 4200,
        "estimated_monthly_stipend_usd": 2500,
        "housing_option": "self_paid",
        "affordability_tier": "moderate",
        "tags": ("hospitality", "hotel", "tourism", "j1 sponsor", "ds-2019", "business", "cs_it", "engineering", "food_science"),
        "notes": "Well-known U.S. designated J-1 sponsor serving hospitality, business, tech, and engineering interns with DS-7002 vetting and 24/7 compliance support.",
    },
    {
        "name": "HRC International",
        "state": "Georgia",
        "homepage_url": "https://www.hrc-international.com/",
        "suggested_program": "J-1 Luxury Hospitality & Culinary Placement",
        "funding_signal": "Dedicated hospitality recruiter + J-1 sponsor; typical stipend (~$2,700/mo)",
        "recommended_route": "j1_sponsor_placement",
        "host_type": "j1_sponsor",
        "field": "hospitality",
        "estimated_upfront_usd": 4500,
        "estimated_monthly_stipend_usd": 2700,
        "housing_option": "subsidized",
        "affordability_tier": "moderate",
        "tags": ("hospitality", "hotel", "luxury", "resort", "culinary", "bhm", "tourism", "j1 sponsor", "ds-2019"),
        "notes": "Premier J-1 sponsor focused specifically on luxury hotels, fine dining, and resort placements across the U.S. Apply 10–12 weeks ahead for peak seasons.",
    },
    {
        "name": "Cultural Vistas",
        "state": "New York",
        "homepage_url": "https://culturalvistas.org/programs/intern-trainee-usa/",
        "suggested_program": "J-1 Engineering, Tech & Business Sponsorship",
        "funding_signal": "Self-placed J-1 sponsor (~$3,900 upfront est.); typical stipend (~$2,800/mo)",
        "recommended_route": "j1_sponsor_placement",
        "host_type": "j1_sponsor",
        "field": "engineering",
        "estimated_upfront_usd": 3900,
        "estimated_monthly_stipend_usd": 2800,
        "housing_option": "self_paid",
        "affordability_tier": "moderate",
        "tags": ("engineering", "business", "cs_it", "food_science", "hospitality", "j1 sponsor", "ds-2019"),
        "notes": "Trusted designated J-1 sponsor for STEM, engineering, food science, and business interns who secure a U.S. host organization. Verify current sponsor fee schedule online.",
    },
    {
        "name": "Intrax Global Internships",
        "state": "California",
        "homepage_url": "https://www.intraxglobalinternships.com/",
        "suggested_program": "J-1 Business, Hospitality & Tech Sponsorship",
        "funding_signal": "Placement and self-placed J-1 options (~$4,400 upfront est.); host stipend (~$2,600/mo)",
        "recommended_route": "j1_sponsor_placement",
        "host_type": "j1_sponsor",
        "field": "business",
        "estimated_upfront_usd": 4400,
        "estimated_monthly_stipend_usd": 2600,
        "housing_option": "self_paid",
        "affordability_tier": "moderate",
        "tags": ("business", "hospitality", "cs_it", "engineering", "food_science", "j1 sponsor", "ds-2019"),
        "notes": "Long-standing J-1 designated sponsor covering business, hospitality, engineering, and tech internships with DS-2019 sponsorship and onboarding guidance.",
    },
    # --- Other International Student Internship Fields ---
    {
        "name": "Google",
        "state": "California",
        "homepage_url": "https://careers.google.com/students/",
        "suggested_program": "Software Engineering Intern (CS / IT)",
        "funding_signal": "High paid stipend (~$7,800/mo) + relocation/housing stipend support",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "cs_it",
        "estimated_upfront_usd": 2800,
        "estimated_monthly_stipend_usd": 7800,
        "housing_option": "subsidized",
        "affordability_tier": "affordable",
        "tags": ("cs_it", "software engineering", "swe", "computer science", "ai", "ml", "tech", "intern"),
        "notes": "Flagship software engineering internship with competitive compensation and relocation assistance. Direct U.S. students use CPT; international offshore interns require J-1 sponsorship.",
    },
    {
        "name": "Microsoft",
        "state": "Washington",
        "homepage_url": "https://careers.microsoft.com/students/",
        "suggested_program": "Software Engineering Intern (CS / IT)",
        "funding_signal": "High paid stipend (~$7,500/mo) + corporate housing/relocation option",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "cs_it",
        "estimated_upfront_usd": 2800,
        "estimated_monthly_stipend_usd": 7500,
        "housing_option": "subsidized",
        "affordability_tier": "affordable",
        "tags": ("cs_it", "software engineering", "swe", "computer science", "cloud", "tech", "intern"),
        "notes": "Major software and cloud engineering internship program with housing stipend options. Confirm J-1 vs. F-1 CPT eligibility for your enrollment status.",
    },
    {
        "name": "Purdue University Food Science R&D",
        "state": "Indiana",
        "homepage_url": "https://ag.purdue.edu/department/foodsci/",
        "suggested_program": "Food Science & Food Tech R&D Internship",
        "funding_signal": "Paid lab/extension stipend (~$2,400/mo) + lower-cost campus-area housing",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "food_science",
        "estimated_upfront_usd": 2600,
        "estimated_monthly_stipend_usd": 2400,
        "housing_option": "subsidized",
        "affordability_tier": "affordable",
        "tags": ("food_science", "food science", "food tech", "food technology", "r&d", "food safety", "nutrition", "lab"),
        "notes": "Affordable Midwest food science and safety research environment; international visiting interns coordinate DS-2019 sponsorship with the host office or designated J-1 sponsor.",
    },
    {
        "name": "Cornell University Food Science R&D",
        "state": "New York",
        "homepage_url": "https://cals.cornell.edu/food-science",
        "suggested_program": "Food Science & Sensory R&D Internship",
        "funding_signal": "Paid research stipend (~$2,650/mo) + seasonal campus housing options",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "food_science",
        "estimated_upfront_usd": 3500,
        "estimated_monthly_stipend_usd": 2650,
        "housing_option": "subsidized",
        "affordability_tier": "moderate",
        "tags": ("food_science", "food science", "food tech", "food technology", "r&d", "dairy", "sensory", "lab"),
        "notes": "Top U.S. food science and dairy innovation department offering summer R&D opportunities. Verify host lab funding and J-1 Student Intern category lead time.",
    },
    {
        "name": "Siemens",
        "state": "Georgia",
        "homepage_url": "https://www.siemens.com/us/en/company/jobs/students.html",
        "suggested_program": "Engineering & Automation Co-op / Intern",
        "funding_signal": "Paid engineering stipend (~$4,200/mo) + relocation/housing stipend support",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "engineering",
        "estimated_upfront_usd": 3100,
        "estimated_monthly_stipend_usd": 4200,
        "housing_option": "subsidized",
        "affordability_tier": "affordable",
        "tags": ("engineering", "mechanical", "electrical", "automation", "manufacturing", "co-op", "coop"),
        "notes": "Hands-on industrial, electrical, and automation engineering co-op tracks across U.S. plants. Pair with a designated J-1 sponsor when applying from outside the U.S.",
    },
    {
        "name": "Boeing",
        "state": "Virginia",
        "homepage_url": "https://jobs.boeing.com/entry-level",
        "suggested_program": "Aerospace & Mechanical Engineering Co-op / Intern",
        "funding_signal": "Paid engineering stipend (~$4,600/mo) + relocation stipend option",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "engineering",
        "estimated_upfront_usd": 3800,
        "estimated_monthly_stipend_usd": 4600,
        "housing_option": "subsidized",
        "affordability_tier": "moderate",
        "tags": ("engineering", "aerospace", "mechanical", "electrical", "co-op", "coop"),
        "notes": "Note: select defense-adjacent roles require U.S. person status; check commercial engineering postings for international intern/sponsor eligibility before applying.",
    },
    {
        "name": "Deloitte",
        "state": "New York",
        "homepage_url": "https://apply.deloitte.com/careers",
        "suggested_program": "Business, Analytics & Advisory Intern",
        "funding_signal": "Strong paid stipend (~$5,500/mo); self-paid metro housing",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "business",
        "estimated_upfront_usd": 4200,
        "estimated_monthly_stipend_usd": 5500,
        "housing_option": "self_paid",
        "affordability_tier": "moderate",
        "tags": ("business", "consulting", "advisory", "accounting", "finance", "analytics", "management"),
        "notes": "Major advisory and consulting internship track with competitive pay. Confirm international work authorization (J-1 sponsor or CPT) per service line.",
    },
    {
        "name": "J.P. Morgan",
        "state": "New York",
        "homepage_url": "https://careers.jpmorgan.com/global/en/students/programs",
        "suggested_program": "Finance & Business Analyst Intern",
        "funding_signal": "Top stipend (~$8,300/mo); high upfront relocation & NYC self-paid housing",
        "recommended_route": "direct_host_plus_sponsor",
        "host_type": "employer",
        "field": "business",
        "estimated_upfront_usd": 5800,
        "estimated_monthly_stipend_usd": 8300,
        "housing_option": "self_paid",
        "affordability_tier": "expensive",
        "tags": ("business", "finance", "banking", "accounting", "management", "economics"),
        "notes": "High-compensation finance internship in New York and regional hubs; budget higher upfront funds for deposits and flights before the first paycheck.",
    },
]


def _normalize_level(application_level: str | None) -> str:
    raw = (application_level or "graduate").strip().lower()
    if raw in _INTERNSHIP_LEVELS:
        return "internship"
    if raw in {"undergrad", "undergraduate", "bachelor", "bachelors"}:
        return "undergraduate"
    return "graduate"


def _internship_season_deadlines(season: str, intake_year: int) -> tuple[date, date, str]:
    """Return (priority_deadline, regular_deadline, base_note) for U.S. J-1 internship windows."""
    if season == "summer":
        return (
            date(intake_year, 2, 1),
            date(intake_year, 3, 15),
            "Summer Peak (May–Aug): highest demand for resorts, coastal hotels, theme parks, and corporate interns. Allow 8–12 weeks for DS-7002, DS-2019, and J-1 visa interview.",
        )
    if season == "fall":
        return (
            date(intake_year, 6, 15),
            date(intake_year, 7, 15),
            "Fall / Holiday (Sep–Dec): strong hospitality demand for convention hotels and year-end banquets. Allow 8–12 weeks for J-1 sponsor review and DS-2019 processing.",
        )
    if season == "winter":
        return (
            date(intake_year - 1, 9, 1),
            date(intake_year - 1, 10, 15),
            "Winter Resort (Dec–Mar): peak ski, mountain, and warm-weather resort hiring. Allow 8–12 weeks ahead for DS-7002 signing, DS-2019 issuance, and embassy appointment.",
        )
    # spring
    return (
        date(intake_year - 1, 10, 15),
        date(intake_year - 1, 11, 30),
        "Spring / Rolling (Jan–May): rolling placements for hotels, F&B, and corporate interns. Start J-1 sponsor paperwork 8–12 weeks before your target start date.",
    )


def _season_start_info(season: str, intake_year: int, level: str) -> tuple[date, str]:
    """Return (estimated_start_date, human_window_label) for a U.S. intake or J-1 window."""
    if level == "internship":
        if season == "summer":
            return date(intake_year, 5, 15), f"May–Aug {intake_year}"
        if season == "fall":
            return date(intake_year, 9, 1), f"Sep–Dec {intake_year}"
        if season == "winter":
            return date(intake_year - 1, 12, 1), f"Dec {intake_year - 1}–Mar {intake_year}"
        return date(intake_year, 1, 15), f"Jan–May {intake_year}"
    if season == "fall":
        return date(intake_year, 8, 25), f"Late Aug {intake_year}"
    if season == "spring":
        return date(intake_year, 1, 15), f"Mid Jan {intake_year}"
    if season == "summer":
        return date(intake_year, 5, 18), f"Mid May {intake_year}"
    return date(intake_year, 1, 5), f"Early Jan {intake_year}"


def _season_deadlines(season: str, intake_year: int, level: str) -> tuple[date, date, str]:
    """Return (priority_deadline, regular_deadline, base_note) for a U.S. intake."""
    if level == "internship":
        return _internship_season_deadlines(season, intake_year)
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
            start_dt, start_window = _season_start_info(season, year, level)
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
                    "course_start_date": start_dt.isoformat(),
                    "course_start_window": start_window,
                    "days_until_priority": days_until_priority,
                    "days_until_regular": days_until_regular,
                    "notes": note,
                }
            )

    candidates.sort(key=lambda item: (item["regular_deadline"], item["priority_deadline"], item["term"]))

    # Pick recommended_next_term as earliest non-closed Fall/Spring/Summer
    # (preferring Fall/Spring when currently open or closing soon; for internships,
    # preferring Summer/Fall peak windows when currently open or closing soon).
    if level == "internship":
        open_peak = [
            item
            for item in candidates
            if item["season"] in {"summer", "fall"} and item["status"] in {"closing_soon", "open_now"}
        ]
        open_any = [
            item
            for item in candidates
            if item["status"] in {"closing_soon", "open_now"}
        ]
        non_closed_any = [item for item in candidates if item["status"] != "closed"]
        if open_peak:
            recommended_next_term = open_peak[0]["term"]
        elif open_any:
            recommended_next_term = open_any[0]["term"]
        elif non_closed_any:
            recommended_next_term = non_closed_any[0]["term"]
        else:
            recommended_next_term = f"Summer {ref_date.year + 1}"
    else:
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
        "course_start_date": "",
        "course_start_window": "",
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


def _openalex_params(params: dict[str, Any]) -> dict[str, Any]:
    out = dict(params)
    api_key = os.getenv("OPENALEX_API_KEY", "").strip()
    if api_key:
        out["api_key"] = api_key
    return out


def _parse_openalex_institutions(
    results: list[Any],
    filter_full: str,
    filter_abbr: str,
    limit: int,
    seen: set[str],
    parsed: list[dict[str, str]],
) -> None:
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


def _fetch_openalex_universities(
    client: httpx.Client,
    query: str,
    filter_full: str,
    filter_abbr: str,
    limit: int,
) -> list[dict[str, str]]:
    cleaned_query = (query or "").strip()
    parsed: list[dict[str, str]] = []
    seen: set[str] = set()

    if not cleaned_query and filter_full:
        top_params: dict[str, Any] = {
            "filter": "country_code:US,type:education",
            "sort": "cited_by_count:desc",
            "per-page": 100,
        }
        top_resp = client.get(OPENALEX_INSTITUTIONS_URL, params=_openalex_params(top_params))
        top_resp.raise_for_status()
        top_results = (top_resp.json() or {}).get("results") or []
        _parse_openalex_institutions(top_results, filter_full, filter_abbr, limit, seen, parsed)

        if len(parsed) < limit:
            supp_params: dict[str, Any] = {
                "filter": "country_code:US,type:education",
                "search": filter_full.title(),
                "per-page": min(50, limit * 3),
            }
            supp_resp = client.get(OPENALEX_INSTITUTIONS_URL, params=_openalex_params(supp_params))
            supp_resp.raise_for_status()
            supp_results = (supp_resp.json() or {}).get("results") or []
            _parse_openalex_institutions(supp_results, filter_full, filter_abbr, limit, seen, parsed)
        return parsed

    per_page = min(50, max(limit * 3 if filter_full else limit, limit))
    params: dict[str, Any] = {
        "filter": "country_code:US,type:education",
        "per-page": per_page,
    }
    if cleaned_query:
        params["search"] = cleaned_query
    else:
        params["sort"] = "cited_by_count:desc"

    resp = client.get(OPENALEX_INSTITUTIONS_URL, params=_openalex_params(params))
    resp.raise_for_status()
    payload = resp.json()
    results = payload.get("results") or []
    _parse_openalex_institutions(results, filter_full, filter_abbr, limit, seen, parsed)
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


def _detect_internship_field(text: str) -> str:
    """Detect canonical internship field key from a free-text query or major."""
    lowered = (text or "").strip().lower()
    if not lowered:
        return ""
    for field_key, aliases in _FIELD_ALIASES.items():
        for alias in aliases:
            if len(alias) <= 3:
                if re.search(rf"\b{re.escape(alias)}\b", lowered):
                    return field_key
            elif alias in lowered:
                return field_key
    return ""


def _internship_entry_matches_text(entry: dict[str, Any], text: str, detected_field: str) -> bool:
    """Return True if a curated J-1 internship entry matches the search text or field."""
    lowered = (text or "").strip().lower()
    if not lowered and not detected_field:
        return True
    if detected_field:
        return entry["field"] == detected_field or detected_field in entry["tags"]
    haystack = " ".join(
        [
            entry["name"],
            entry["state"],
            entry["suggested_program"],
            entry["funding_signal"],
            entry["host_type"],
            entry["field"],
            entry["notes"],
            " ".join(entry["tags"]),
        ]
    ).lower()
    if lowered and lowered in haystack:
        return True
    tokens = [tok for tok in re.split(r"[^a-z0-9+&]+", lowered) if len(tok) >= 3]
    stop_words = {"and", "the", "for", "usa", "intern", "internship", "internships", "program", "with"}
    meaningful = [tok for tok in tokens if tok not in stop_words]
    if meaningful and any(tok in haystack for tok in meaningful):
        return True
    return False


def _make_deepseek_client() -> httpx.Client:
    return httpx.Client(
        timeout=DEEPSEEK_TIMEOUT_SECONDS,
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
    )


def _strip_emails(text: str) -> str:
    return _EMAIL_RE.sub("[verify on official directory]", str(text or "")).strip()


def _safe_http_url(url: str) -> str:
    u = str(url or "").strip()
    if u.lower().startswith(("https://", "http://")):
        return u
    return ""


def _extract_json_payload(text: str) -> Any:
    raw = (text or "").strip()
    if not raw:
        return None
    fenced = _CODE_FENCE_RE.search(raw)
    if fenced:
        raw = fenced.group(1).strip()
    try:
        return json.loads(raw)
    except ValueError:
        pass
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(raw[start : end + 1])
        except ValueError:
            pass
    start = raw.find("[")
    end = raw.rfind("]")
    if start != -1 and end > start:
        try:
            return json.loads(raw[start : end + 1])
        except ValueError:
            pass
    return None


def _deepseek_web_json(
    system_prompt: str,
    user_prompt: str,
    raw_search_query: str,
) -> Any:
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        return None
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip().rstrip("/")
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-flash").strip() or "deepseek-flash"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        with _make_deepseek_client() as client:
            # Primary: Fast, deterministic two-step /v1/tools/search -> /chat/completions synthesis
            try:
                sr = client.post(
                    f"{base_url}/v1/tools/search",
                    headers=headers,
                    json={
                        "query": raw_search_query,
                        "count": 8,
                        "need_content": False,
                    },
                )
                if sr.status_code == 200:
                    s_data = sr.json() or {}
                    results = s_data.get("results") or []
                    if isinstance(results, list) and results:
                        snippets = []
                        for idx, item in enumerate(results[:8], 1):
                            if not isinstance(item, dict):
                                continue
                            title = str(item.get("title") or "").strip()
                            url = _safe_http_url(str(item.get("url") or ""))
                            snip = str(item.get("snippet") or item.get("summary") or item.get("content") or "").strip()
                            snippets.append(f"{idx}. {title}\n   URL: {url}\n   Snippet: {snip[:350]}")
                        synth_user = (
                            f"{user_prompt}\n\nLive web search results:\n"
                            + "\n".join(snippets)
                            + "\n\nReturn ONLY the requested JSON using facts grounded in the results above."
                        )
                        cr = client.post(
                            f"{base_url}/chat/completions",
                            headers=headers,
                            json={
                                "model": model,
                                "messages": [
                                    {"role": "system", "content": system_prompt},
                                    {"role": "user", "content": synth_user},
                                ],
                                "temperature": 0.1,
                            },
                        )
                        if cr.status_code == 200:
                            c_data = cr.json() or {}
                            content = (
                                ((c_data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                            )
                            parsed = _extract_json_payload(content)
                            if parsed is not None:
                                return parsed
                        else:
                            logger.warning(
                                "DeepSeek synthesis HTTP %s: %s",
                                cr.status_code,
                                (cr.text or "")[:240],
                            )
                else:
                    logger.warning(
                        "DeepSeek /v1/tools/search HTTP %s: %s",
                        sr.status_code,
                        (sr.text or "")[:240],
                    )
            except Exception as exc:
                logger.warning("DeepSeek two-step web search error: %s", type(exc).__name__)

            # Secondary fallback: Native deepseek_web_search tool (only accept finished JSON stop)
            try:
                resp = client.post(
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json={
                        "model": model,
                        "tools": [{"type": "deepseek_web_search"}],
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.1,
                    },
                )
                if resp.status_code == 200:
                    data = resp.json() or {}
                    choice = (data.get("choices") or [{}])[0]
                    if choice.get("finish_reason") == "stop":
                        content = (choice.get("message") or {}).get("content") or ""
                        parsed = _extract_json_payload(content)
                        if parsed is not None:
                            return parsed
                    logger.warning("DeepSeek inline web_search did not finish with JSON (finish_reason=%s).", choice.get("finish_reason"))
                else:
                    logger.warning(
                        "DeepSeek inline web_search HTTP %s: %s",
                        resp.status_code,
                        (resp.text or "")[:240],
                    )
            except Exception as exc:
                logger.warning("DeepSeek inline web_search error: %s", type(exc).__name__)
            return None
    except Exception as exc:
        logger.warning("DeepSeek client setup error: %s", type(exc).__name__)
        return None


def _fetch_deepseek_universities(
    query: str,
    major: str,
    level: str,
    state: str,
    chosen_season: dict[str, Any],
    limit: int,
    today: date,
) -> list[dict[str, Any]]:
    if not os.getenv("DEEPSEEK_API_KEY", "").strip():
        return []
    term = str(chosen_season.get("term") or "Fall 2027")
    suggested_program = _suggest_program(major, level)
    suggested_route = _suggest_route(major, level)
    sys_prompt = (
        "You are a U.S. university admissions researcher with live web search. "
        "Return ONLY valid JSON with key 'universities' (array). Never invent URLs or email addresses."
    )
    user_prompt = (
        f"Today is {today.isoformat()}. Use live web search to find up to {limit} real accredited U.S. universities "
        f"strong for {level} program '{major or query or 'general studies'}' "
        f"(keyword: '{query or 'any'}', state filter: '{state or 'any U.S. state'}') targeting {term}. "
        "Return JSON strictly in this schema:\n"
        '{"universities": [{"name": "Official University Name", "state": "Full US State", '
        '"homepage_url": "https://...", "suggested_program": "Exact program name", '
        '"priority_deadline": "YYYY-MM-DD or empty", "final_deadline": "YYYY-MM-DD or empty", '
        '"course_start_date": "YYYY-MM-DD or empty", "funding_signal": "Short factual funding note"}]}'
    )
    raw_q = f"US universities {level} {major or query} {state} admission deadline {term}".strip()
    payload = _deepseek_web_json(sys_prompt, user_prompt, raw_q)
    items = payload.get("universities") if isinstance(payload, dict) else (payload if isinstance(payload, list) else None)
    if not isinstance(items, list):
        return []

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        name = _strip_emails(str(item.get("name") or "")).strip()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        out.append(
            {
                "name": name,
                "country": "US",
                "state": _strip_emails(str(item.get("state") or "")),
                "homepage_url": _safe_http_url(str(item.get("homepage_url") or "")),
                "ror_or_id": "",
                "suggested_program": _strip_emails(str(item.get("suggested_program") or suggested_program)),
                "suggested_term": term,
                "priority_deadline": str(item.get("priority_deadline") or chosen_season["priority_deadline"]).strip(),
                "final_deadline": str(item.get("final_deadline") or chosen_season["regular_deadline"]).strip(),
                "course_start_date": str(item.get("course_start_date") or chosen_season.get("course_start_date", "")).strip(),
                "intake_status": chosen_season["status"],
                "suggested_route": suggested_route,
                "funding_signal": _strip_emails(str(item.get("funding_signal") or _funding_signal(level, suggested_route))),
                "source": "deepseek_web_search",
            }
        )
        if len(out) >= limit:
            break
    return out


def _fetch_deepseek_internships(
    field: str,
    query: str,
    state: str,
    chosen_season: dict[str, Any],
    limit: int,
    today: date,
) -> list[dict[str, Any]]:
    if not os.getenv("DEEPSEEK_API_KEY", "").strip():
        return []
    term = str(chosen_season.get("term") or "Summer 2027")
    sys_prompt = (
        "You are a U.S. J-1 international student internship researcher with live web search. "
        "Return ONLY valid JSON with key 'internships' (array). Never return personal email addresses."
    )
    user_prompt = (
        f"Today is {today.isoformat()}. Use live web search to find up to {limit} real U.S. J-1 internship host employers "
        f"or U.S. Dept. of State designated J-1 sponsors for field '{field or query or 'Hospitality / Hotel Management'}' "
        f"(keyword: '{query or 'any'}', state: '{state or 'any U.S. state'}') targeting {term}. "
        "Return JSON strictly in this schema:\n"
        '{"internships": [{"name": "Organization Name", "state": "Full US State or Multi-State", '
        '"homepage_url": "https://...", "suggested_program": "J-1 track/role", '
        '"host_type": "employer" | "j1_sponsor" | "live_listing", '
        '"estimated_upfront_usd": 3500, "estimated_monthly_stipend_usd": 2500, '
        '"housing_option": "included" | "subsidized" | "self_paid" | "unknown", '
        '"affordability_tier": "affordable" | "moderate" | "expensive" | "verify", '
        '"funding_signal": "Short factual stipend/fee note", "notes": "Concise verification note"}]}'
    )
    raw_q = f"US J-1 internship {field or query or 'hospitality'} international student sponsor {state} {term}".strip()
    payload = _deepseek_web_json(sys_prompt, user_prompt, raw_q)
    items = payload.get("internships") if isinstance(payload, dict) else (payload if isinstance(payload, list) else None)
    if not isinstance(items, list):
        return []

    def _safe_int(val: Any, hi: int = 50000) -> int:
        try:
            n = int(float(str(val).replace(",", "").replace("$", "").strip()))
            return max(0, min(hi, n))
        except (TypeError, ValueError):
            return 0

    valid_host = {"employer", "j1_sponsor", "live_listing"}
    valid_housing = {"included", "subsidized", "self_paid", "unknown"}
    valid_tier = {"affordable", "moderate", "expensive", "verify"}

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        name = _strip_emails(str(item.get("name") or "")).strip()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        ht = str(item.get("host_type") or "live_listing").strip().lower()
        if ht not in valid_host:
            ht = "live_listing"
        ho = str(item.get("housing_option") or "unknown").strip().lower()
        if ho not in valid_housing:
            ho = "unknown"
        tier = str(item.get("affordability_tier") or "verify").strip().lower()
        if tier not in valid_tier:
            tier = "verify"
        out.append(
            {
                "name": name,
                "country": "US",
                "state": _strip_emails(str(item.get("state") or state or "USA")),
                "homepage_url": _safe_http_url(str(item.get("homepage_url") or "")),
                "ror_or_id": "",
                "suggested_program": _strip_emails(str(item.get("suggested_program") or field or "J-1 Internship")),
                "suggested_term": term,
                "priority_deadline": chosen_season["priority_deadline"],
                "final_deadline": chosen_season["regular_deadline"],
                "course_start_date": chosen_season.get("course_start_date", ""),
                "intake_status": chosen_season["status"],
                "funding_signal": _strip_emails(str(item.get("funding_signal") or "")),
                "recommended_route": "j1_sponsor_placement" if ht == "j1_sponsor" else "direct_host_plus_sponsor",
                "suggested_route": "j1_sponsor_placement" if ht == "j1_sponsor" else "direct_host_plus_sponsor",
                "source": "deepseek_web_search",
                "host_type": ht,
                "field": (field or "hospitality").strip(),
                "estimated_upfront_usd": _safe_int(item.get("estimated_upfront_usd"), 25000),
                "estimated_monthly_stipend_usd": _safe_int(item.get("estimated_monthly_stipend_usd"), 20000),
                "housing_option": ho,
                "affordability_tier": tier,
                "notes": _strip_emails(
                    str(item.get("notes") or "Live DeepSeek web result — verify current J-1 eligibility, fees, and stipend directly.")
                ),
            }
        )
        if len(out) >= limit:
            break
    return out


def _fetch_deepseek_professors(
    university: str,
    topic: str,
    limit: int,
    today: date,
) -> list[dict[str, Any]]:
    if not os.getenv("DEEPSEEK_API_KEY", "").strip():
        return []
    sys_prompt = (
        "You are an academic faculty research assistant with live web search. "
        "Return ONLY valid JSON with key 'professors' (array). "
        "CRITICAL: NEVER guess, infer, or return any email addresses anywhere in the response."
    )
    user_prompt = (
        f"Today is {today.isoformat()}. Use live web search to find up to {limit} real, currently active professors "
        f"or lab PIs at '{university}' researching '{topic or 'relevant faculty research'}'. "
        "Include up to 2 recent publications and their official faculty/lab profile URL. Do NOT include any emails. "
        "Return JSON strictly in this schema:\n"
        '{"professors": [{"name": "Prof Full Name", "profile_url": "https://...", '
        '"recent_papers": [{"title": "Paper Title", "year": 2025, "url": "https://..."}]}]}'
    )
    raw_q = f"{university} professor lab faculty {topic} recent publications".strip()
    payload = _deepseek_web_json(sys_prompt, user_prompt, raw_q)
    items = payload.get("professors") if isinstance(payload, dict) else (payload if isinstance(payload, list) else None)
    if not isinstance(items, list):
        return []

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        name = _strip_emails(str(item.get("name") or "")).strip()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        raw_papers = item.get("recent_papers") or []
        papers: list[dict[str, Any]] = []
        if isinstance(raw_papers, list):
            for pp in raw_papers[:2]:
                if not isinstance(pp, dict):
                    continue
                ptitle = _strip_emails(str(pp.get("title") or "")).strip()
                if not ptitle:
                    continue
                pyear = pp.get("year")
                try:
                    pyear_val: int | None = int(pyear) if pyear is not None and str(pyear).strip() else None
                except (TypeError, ValueError):
                    pyear_val = None
                papers.append(
                    {
                        "title": ptitle,
                        "year": pyear_val,
                        "url": _safe_http_url(str(pp.get("url") or "")),
                        "cited_by_count": 0,
                    }
                )
        prof_url = _safe_http_url(str(item.get("profile_url") or item.get("homepage_url") or ""))
        out.append(
            {
                "name": name,
                "institution": university,
                "openalex_id": "",
                "openalex_url": prof_url,
                "orcid": "",
                "works_count": len(papers),
                "cited_by_count": 0,
                "recent_papers": papers,
                "outreach_hook": _strip_emails(_build_outreach_hook(papers[0] if papers else None, topic)),
                "email_verification_note": EMAIL_VERIFICATION_NOTE,
            }
        )
        if len(out) >= limit:
            break
    return out


def _fetch_tavily_internships(
    field: str,
    query: str,
    state: str,
    chosen_season: dict[str, Any],
    limit: int,
) -> list[dict[str, Any]]:
    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    if not api_key:
        return []
    term = str(chosen_season.get("term") or "").strip()
    search_q = f"US J-1 internship {field or query or 'hospitality'} international student {state} {term}".strip()
    max_results = max(1, min(5, int(limit)))
    try:
        with _make_http_client() as client:
            resp = client.post(
                TAVILY_SEARCH_URL,
                json={
                    "api_key": api_key,
                    "query": search_q,
                    "max_results": max_results,
                    "search_depth": "basic",
                },
            )
            resp.raise_for_status()
            payload = resp.json() or {}
    except Exception:
        return []

    raw_results = payload.get("results") or []
    if not isinstance(raw_results, list):
        return []

    live_entries: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for item in raw_results:
        if not isinstance(item, dict):
            continue
        title = (item.get("title") or "").strip()
        url = (item.get("url") or "").strip()
        snippet = re.sub(r"\s+", " ", (item.get("content") or "").strip())
        if not title or not url or url.lower() in seen_urls:
            continue
        seen_urls.add(url.lower())
        if len(snippet) > 180:
            snippet = snippet[:177].rstrip() + "..."
        live_entries.append(
            {
                "name": title[:120],
                "country": "US",
                "state": (state or "USA").strip(),
                "homepage_url": url,
                "ror_or_id": "",
                "suggested_program": (field or query or "J-1 Internship").strip(),
                "suggested_term": chosen_season["term"],
                "priority_deadline": chosen_season["priority_deadline"],
                "final_deadline": chosen_season["regular_deadline"],
                "intake_status": chosen_season["status"],
                "funding_signal": snippet,
                "recommended_route": "direct_host_plus_sponsor",
                "suggested_route": "direct_host_plus_sponsor",
                "source": "live_web_tavily",
                "host_type": "live_listing",
                "field": (field or "hospitality").strip(),
                "estimated_upfront_usd": 0,
                "estimated_monthly_stipend_usd": 0,
                "housing_option": "unknown",
                "affordability_tier": "verify",
                "notes": "Live web search listing — verify J-1 sponsor eligibility, stipend, and fees directly.",
            }
        )
        if len(live_entries) >= max_results:
            break
    return live_entries


def scan_internships(
    query: str = "",
    field: str = "",
    season: str | None = None,
    state: str = "",
    limit: int = 8,
    today: date | None = None,
) -> dict[str, Any]:
    """Scan curated U.S. J-1 internship hosts and designated sponsors with financial estimates."""
    clamped_limit = max(1, min(20, int(limit)))
    seasonal = compute_upcoming_seasons(application_level="internship", today=today)
    chosen_season = _select_season_entry(seasonal, season)
    filter_full, filter_abbr = _normalize_state_filter(state)

    q_text = (query or "").strip()
    f_text = (field or "").strip()
    q_field = _detect_internship_field(q_text)
    f_field = _detect_internship_field(f_text)
    detected_field = f_field or q_field
    combined_search = f"{f_text} {q_text}".strip()
    q_lower = q_text.lower()

    pool = [
        item
        for item in _CURATED_J1_INTERNSHIPS
        if _state_matches(item["state"], filter_full, filter_abbr)
    ]

    if combined_search or detected_field:
        matched: list[dict[str, Any]] = []
        for item in pool:
            q_ok = True if not q_text else _internship_entry_matches_text(item, q_text, q_field)
            f_ok = True if not f_text else _internship_entry_matches_text(item, f_text, f_field)
            if q_ok and f_ok:
                matched.append(item)
        if matched:
            pool = matched
        elif f_text and q_text:
            pool = [
                item
                for item in pool
                if _internship_entry_matches_text(item, f_text, f_field)
            ]
        else:
            pool = matched

    def _sort_key(item: dict[str, Any]) -> tuple[int, int, int, int, str]:
        name_hit = 0 if (q_lower and q_lower in item["name"].lower()) else 1
        if detected_field == "hospitality":
            priority = 0 if item["field"] == "hospitality" else (1 if "hospitality" in item["tags"] else 2)
        elif detected_field:
            if item["field"] == detected_field:
                priority = 0
            elif detected_field in item["tags"]:
                priority = 1
            else:
                priority = 2
        else:
            # Default: surface affordable hospitality hosts + sponsors first for J-1 discovery
            priority = 0 if item["field"] == "hospitality" else 1
        afford_rank = _INTERNSHIP_AFFORDABILITY_RANK.get(item["affordability_tier"], 3)
        return (name_hit, priority, afford_rank, int(item["estimated_upfront_usd"]), item["name"])

    pool.sort(key=_sort_key)

    entries: list[dict[str, Any]] = [
        {
            "name": item["name"],
            "country": "US",
            "state": item["state"],
            "homepage_url": item["homepage_url"],
            "ror_or_id": "",
            "suggested_program": item["suggested_program"],
            "suggested_term": chosen_season["term"],
            "priority_deadline": chosen_season["priority_deadline"],
            "final_deadline": chosen_season["regular_deadline"],
            "course_start_date": chosen_season.get("course_start_date", ""),
            "intake_status": chosen_season["status"],
            "funding_signal": item["funding_signal"],
            "recommended_route": item["recommended_route"],
            "suggested_route": item["recommended_route"],
            "source": "curated_j1_directory",
            "host_type": item["host_type"],
            "field": item["field"],
            "estimated_upfront_usd": int(item["estimated_upfront_usd"]),
            "estimated_monthly_stipend_usd": int(item["estimated_monthly_stipend_usd"]),
            "housing_option": item["housing_option"],
            "affordability_tier": item["affordability_tier"],
            "notes": item["notes"],
        }
        for item in pool[:clamped_limit]
    ]

    ds_entries = _fetch_deepseek_internships(
        field=field,
        query=query,
        state=state,
        chosen_season=chosen_season,
        limit=clamped_limit,
        today=date.fromisoformat(seasonal["today"]),
    )
    if ds_entries:
        if len(ds_entries) >= clamped_limit:
            combined = ds_entries[:clamped_limit]
            src_tag = "deepseek_web_search"
        else:
            seen_names = {e["name"].lower() for e in ds_entries}
            deduped_curated = [e for e in entries if e["name"].lower() not in seen_names]
            combined = (ds_entries + deduped_curated)[:clamped_limit]
            src_tag = "deepseek_web_search+curated_j1"
        return {
            "source": src_tag,
            "today": seasonal["today"],
            "application_level": "internship",
            "recommended_next_term": seasonal["recommended_next_term"],
            "seasons": seasonal["seasons"],
            "internships": combined,
            "universities": combined,
        }

    live_entries = _fetch_tavily_internships(
        field=field,
        query=query,
        state=state,
        chosen_season=chosen_season,
        limit=clamped_limit,
    )
    if live_entries:
        combined = (live_entries + entries)[:clamped_limit]
        return {
            "source": "live_web_tavily+curated_j1",
            "today": seasonal["today"],
            "application_level": "internship",
            "recommended_next_term": seasonal["recommended_next_term"],
            "seasons": seasonal["seasons"],
            "internships": combined,
            "universities": combined,
        }

    return {
        "source": "curated_j1_directory",
        "today": seasonal["today"],
        "application_level": "internship",
        "recommended_next_term": seasonal["recommended_next_term"],
        "seasons": seasonal["seasons"],
        "internships": entries,
        "universities": entries,
    }


def scan_universities(
    query: str = "",
    major: str = "",
    application_level: str = "graduate",
    season: str | None = None,
    state: str = "",
    limit: int = 8,
    today: date | None = None,
) -> dict[str, Any]:
    """Scan U.S. universities via OpenAlex -> Hipolabs -> curated offline fallback.

    For internship/J-1 levels, delegates cleanly to scan_internships().
    """
    level = _normalize_level(application_level)
    if level == "internship":
        return scan_internships(
            query=query,
            field=major,
            season=season,
            state=state,
            limit=limit,
            today=today,
        )
    clamped_limit = max(1, min(20, int(limit)))
    seasonal = compute_upcoming_seasons(application_level=level, today=today)
    chosen_season = _select_season_entry(seasonal, season)
    filter_full, filter_abbr = _normalize_state_filter(state)

    suggested_program = _suggest_program(major, level)
    suggested_route = _suggest_route(major, level)
    funding_signal = _funding_signal(level, suggested_route)

    ds_unis = _fetch_deepseek_universities(
        query=query,
        major=major,
        level=level,
        state=state,
        chosen_season=chosen_season,
        limit=clamped_limit,
        today=date.fromisoformat(seasonal["today"]),
    )
    if ds_unis:
        return {
            "source": "deepseek_web_search",
            "today": seasonal["today"],
            "application_level": seasonal["application_level"],
            "recommended_next_term": seasonal["recommended_next_term"],
            "seasons": seasonal["seasons"],
            "universities": ds_unis[:clamped_limit],
        }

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
            "course_start_date": chosen_season.get("course_start_date", ""),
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
            params=_openalex_params(
                {
                    "filter": f"openalex_id:{'|'.join(short_ids)}",
                    "per-page": len(short_ids),
                }
            ),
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

    ds_profs = _fetch_deepseek_professors(
        university=uni_query,
        topic=topic_query,
        limit=clamped_limit,
        today=datetime.now(timezone.utc).date(),
    )
    if ds_profs:
        return {
            "source": "deepseek_web_search",
            "university": uni_query,
            "topic": topic_query,
            "professors": ds_profs,
            "note": (
                f"Found {len(ds_profs)} active researcher(s) at {uni_query} via DeepSeek Live Web Search"
                f"{f' for {topic_query!r}' if topic_query else ''}. {EMAIL_VERIFICATION_NOTE}"
            ),
        }

    try:
        with _make_http_client() as client:
            inst_resp = client.get(
                OPENALEX_INSTITUTIONS_URL,
                params=_openalex_params(
                    {
                        "filter": "country_code:US",
                        "search": uni_query,
                        "per-page": 3,
                    }
                ),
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

            min_year = date.today().year - 5
            works_sort = "relevance_score:desc" if topic_query else "cited_by_count:desc"
            works_params: dict[str, Any] = {
                "filter": f"authorships.institutions.id:{inst_short_id},publication_year:>{min_year - 1}",
                "sort": works_sort,
                "per-page": 25,
            }
            if topic_query:
                works_params["search"] = topic_query

            works_resp = client.get(OPENALEX_WORKS_URL, params=_openalex_params(works_params))
            works_resp.raise_for_status()
            works_results = (works_resp.json() or {}).get("results") or []

            if not works_results:
                fallback_works_params: dict[str, Any] = {
                    "filter": f"authorships.institutions.id:{inst_short_id}",
                    "sort": works_sort,
                    "per-page": 25,
                }
                if topic_query:
                    fallback_works_params["search"] = topic_query
                works_resp = client.get(OPENALEX_WORKS_URL, params=_openalex_params(fallback_works_params))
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
