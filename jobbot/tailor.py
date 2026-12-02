"""Profile + job description -> tailored, ATS-friendly, human-sounding resume (dict)."""
import json
import re
from difflib import SequenceMatcher

from . import ai, ats
from .config import CFG

RESUME_SCHEMA = """{
  "name": "", "headline": "target job title as written in the JD",
  "contact": {"email": "", "phone": "", "location": "", "links": []},
  "summary": "",
  "skills": [{"category": "", "items": [""]}],
  "experience": [{"title": "", "company": "", "location": "", "start": "", "end": "", "bullets": [""]}],
  "projects": [{"name": "", "tech": [""], "link": "", "links": [{"label": "", "url": ""}], "bullets": [""]}],
  "education": [{"degree": "", "school": "", "location": "", "start": "", "end": "", "details": ""}],
  "certifications": [""],
  "achievements": [""]
}"""

WRITING_RULES = f"""TRUTH (non-negotiable):
- Use ONLY facts in the PROFILE. Never invent employers, titles, dates, degrees, certifications, tools or numbers.
- You may rephrase, reorder, merge, shorten or drop items, and name a skill that the described work clearly used.
- If the JD wants something the profile doesn't support, leave it out and list it under "gaps".

ATS:
- Mirror the JD's exact spelling of keywords ("Node.js" vs "NodeJS", "CI/CD", "PostgreSQL") wherever truthful.
- Put the most important JD keywords in the headline, summary, skills AND inside experience bullets (in context, not stuffed).
- Standard sections only. Plain text, no emojis, no symbols-as-bullets, no tables.

IMPACT:
- Every bullet: strong past-tense verb + what you did + how (tools) + result. Lead with the result when there is a number.
- Keep every metric from the profile. Prefer concrete scale (users, requests/sec, rows, % saved, time cut, team size).
- 3-5 bullets for recent roles, 1-3 for older ones; 12-28 words per bullet; most relevant bullets first.
- Projects: include exactly 3 factual bullets per project: what it does, how it was built (name the tech stack),
  and its measurable impact or other verified result. Put the tech stack in a bullet as well as the tech field.
  Never invent an impact when the PROFILE does not provide one.
- Summary: 2-3 sentences, no "I", core strengths and the strongest verified result when available.
  Never infer or calculate years of professional experience from dates.
- Describe internships, academic work, open source, and personal projects accurately; do not present them as
  full-time professional tenure. Use a seniority label only when the PROFILE explicitly supports it.
- Skills: 3-6 categories, JD-relevant first, max ~25 items total.
- Certifications: use PROFILE.certification_details for the verified course focus and stack; put JD-relevant covered tools first.
LENGTH BUDGET (hard limits; the PDF is A4 and must not spill a few lines onto an extra page):
- Target: {CFG['resume'].get('pages', 'auto')} page(s) (auto = one page through
  {CFG['resume'].get('one_page_max_experience_years', 7)} years of experience, otherwise up to two).
- Fit the configured page target while keeping detail proportional to the candidate's experience and role.
  Prioritize recent, relevant work; shorten older or less relevant entries before removing strong evidence.
- Every bullet <= 2 printed lines (<= 28 words). Prefer cutting a weak bullet over shortening every bullet.
- Leave out empty sections entirely (no heading with nothing under it).
- Locations short, max 3 words: "Noida, India", "Remote", "Los Angeles, USA". Title/company/location/dates
  must fit on one line.

SOUND HUMAN (must pass AI-text detectors and a skeptical recruiter):
- Plain, specific, slightly varied sentences, like an engineer wrote them. Vary verbs; never repeat a verb twice in a row.
- Never use these words/phrases: {", ".join(t for t in ats.AI_TELLS if t != chr(0x2014))}.
- No em dashes. No "not only X but also Y". No rule-of-three adjective lists. No buzzword summaries."""


RECRUITER = """You are an experienced technical recruiter who also writes resumes. Review the profile the way
you screen candidates: a 7-second scan of headline, latest
title, stack and numbers, then an ATS keyword check. Write the resume that would pass both: the strongest true
story for THIS job, most relevant work first, nothing a hiring manager would roll their eyes at."""

_BOILER = re.compile(r"\n[^\n]*(about (us|the company)|who we are|benefits|perks|what we offer|equal opportunity|"
                     r"eeo|diversity|privacy notice|how to apply)[^\n]*\n.*?(?=\n[^\n]*(responsibilit|requirement|"
                     r"qualification|you will|what you|skills|experience)[^\n]*\n|\Z)", re.I | re.S)
_EXPERIENCE_DURATION = re.compile(
    r"\b\d+(?:\.\d+)?\s*\+?\s*(?:years?|yrs?)(?:\s+of)?\s+"
    r"(?:(?:professional|full[- ]time|work)\s+)?experience\b"
    r"|\bexperience\s+(?:of|for)\s+\d+(?:\.\d+)?\s*\+?\s*(?:years?|yrs?)\b"
    r"|\b\d+(?:\.\d+)?\s*\+?\s*(?:years?|yrs?)[’']\s+experience\b",
    re.I,
)
_FRESHER_ROLE = re.compile(
    r"\b(?:freshers?|fresh graduates?|entry[- ]level|graduates?|new graduates?|recent graduates?|graduate trainee|campus hire)\b"
    r"|\bno (?:prior |previous |professional |work )?experience (?:is )?"
    r"(?:required|needed|necessary)\b|\bexperience not required\b",
    re.I,
)
_LOCAL_PRESENCE_REQUIREMENTS = (
    re.compile(
        r"\b(?:must|need to|have to|required to|expected to|should)\s+"
        r"(?:currently\s+)?(?:be\s+)?(?:based|located|resident|living|residing)\s+"
        r"(?:in|within|from)\b",
        re.I,
    ),
    re.compile(
        r"\b(?:must|need to|have to|required to|expected to|should)\s+"
        r"(?:currently\s+)?(?:live|reside|relocate|move)\s+(?:in|within|to)\b",
        re.I,
    ),
    re.compile(r"\brelocation\s+(?:is\s+)?required\b", re.I),
    re.compile(r"\b(?:residents?|citizens?)\s+of\b.{0,60}\b(?:only|required)\b", re.I),
    re.compile(
        r"\b(?:candidates|applicants)\b.{0,40}\b(?:must|required|need to|should|only)\b"
        r".{0,35}\b(?:based|located|live|reside)\s+(?:in|within)\b",
        re.I,
    ),
    re.compile(
        r"\b(?:candidates|applicants)\s+(?:who\s+are\s+)?(?:based|located|living|residing)\s+"
        r"(?:in|within)\b.{0,30}\b(?:only|required)\b",
        re.I,
    ),
    re.compile(r"\b(?:residents?|citizens?)\s+only\b", re.I),
)
_LOCAL_WORK_AUTH_REQUIREMENT = re.compile(
    r"\b(?:work authorization|authori[sz]ed to work|eligible to work|visa sponsorship)\b"
    r".{0,45}\b(?:required|needed|mandatory|not available|not offered)\b"
    r"|\bno (?:visa )?sponsorship\b",
    re.I,
)


def compact_jd(jd, limit=6000):
    """Drop company blurb / benefits / EEO boilerplate and blank lines: same signal, ~40% fewer tokens."""
    jd = _BOILER.sub("\n", "\n" + jd)
    jd = re.sub(r"\n\s*\n+", "\n", jd).strip()
    return jd[:limit]


def _j(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def tailor(profile, jd, title="", company=""):
    target = CFG["resume"].get("min_score", 85)
    jd = compact_jd(jd)
    prompt = f"""{RECRUITER}

{WRITING_RULES}

Return JSON:
{{"keywords": {{"must": ["required skills/tools/certifications, 1-3 words each, JD spelling, max 15"],
               "nice": ["nice-to-have skills/tools/domain terms, 1-3 words each, max 15"]}},
  "resume": {RESUME_SCHEMA},
  "gaps":["JD requirements the profile cannot honestly claim"]}}

JOB: {title} at {company}
JOB DESCRIPTION:
{jd}

PROFILE (the only source of truth):
{_j(profile)}"""
    res = ai.ask_json(prompt)
    must = res.get("keywords", {}).get("must", [])
    nice = res.get("keywords", {}).get("nice", [])
    resume = _fix_contact(res["resume"], profile)
    _set_certifications(resume, profile, jd)
    report = ats.score(resume, must, nice)

    # One refinement pass if needed: fold in missing keywords the profile supports, strip AI tells.
    for _ in range(CFG["resume"].get("refine_passes", 1)):
        # Only worth another AI call if there are AI tells, or missing keywords the profile actually has.
        fixable = [k for k in report["missing_must"] + report["missing_nice"] if ats.has_keyword(ats._norm(_j(profile)), k)]
        if (report["score"] >= target or not fixable) and not report["ai_tells"]:
            break
        report["fixable"] = fixable
        cand = _refine(resume, profile, jd, report)
        _set_certifications(cand, profile, jd)
        new = ats.score(cand, must, nice)
        if new["score"] < report["score"] and len(new["ai_tells"]) >= len(report["ai_tells"]):
            break  # refinement made it worse; keep the previous version
        resume, report = cand, new
    report["gaps"] = res.get("gaps", [])
    report["must"], report["nice"] = must, nice
    return resume, report


def experience_gate(profile, jd):
    """Keep only jobs whose stated experience requirement is within the configured range."""
    text = compact_jd(jd, 4000).lower()
    settings = CFG["search"]
    min_required_years = int(settings["min_required_experience_years"])
    max_setting = settings.get("max_required_experience_years")
    max_required_years = int(max_setting) if max_setting is not None else None
    if str(settings.get("experience_level", "")).lower() == "fresher":
        max_required_years = min(max_required_years, 1) if max_required_years is not None else 1
    if not text:
        return (100, "no experience requirement found") if min_required_years == 0 else (
            0, "experience requirement not found"
        )

    requirements = []
    range_pattern = re.compile(
        r"\b(\d+(?:\.\d+)?)\s*(?:-|to|–|—)\s*(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\b"
    )
    for match in range_pattern.finditer(text):
        requirements.append((float(match.group(1)), float(match.group(2))))
    text_without_ranges = range_pattern.sub(" ", text)

    up_to_pattern = re.compile(r"\bup\s+to\s+(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\b")
    for match in up_to_pattern.finditer(text_without_ranges):
        requirements.append((0, float(match.group(1))))
    text_without_ranges = up_to_pattern.sub(" ", text_without_ranges)

    years_pattern = re.compile(
        r"\b(?P<years>\d+(?:\.\d+)?)\s*(?P<plus>\+|plus)?\s*(?:years?|yrs?)\b"
    )
    for match in years_pattern.finditer(text_without_ranges):
        context = text_without_ranges[max(0, match.start() - 70):match.end() + 70]
        if not re.search(r"\b(experience|exp)\b", context):
            continue
        is_lower_bound = bool(
            match.group("plus")
            or re.search(
                r"\b(at least|minimum|min(?:imum)? of|or more|and above|"
                r"(?<!no )(?<!not )more than|over|greater than)\b",
                context,
            )
        )
        years = float(match.group("years"))
        requirements.append((years, float("inf") if is_lower_bound else years))

    if not requirements:
        return (100, "no experience requirement found") if min_required_years == 0 else (
            0, "experience requirement not found"
        )

    outside_range = [
        (low, high) for low, high in requirements
        if low < min_required_years or (
            max_required_years is not None and high > max_required_years
        )
    ]
    if outside_range:
        low, high = outside_range[0]
        if high == float("inf"):
            return 0, f"requires {low:g}+ years"
        if max_required_years is not None and high > max_required_years:
            if low == high:
                return 0, f"requires {low:g} years"
            return 0, f"experience range exceeds {max_required_years} years"
        return 0, f"requires at least {low:g} years"
    return 100, "experience requirement within configured range"


def _contains_term(text, term):
    term = str(term).strip().lower()
    return bool(term and re.search(
        r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])",
        str(text or "").lower(),
    ))


def search_criteria_gate(title, jd, location="", search_location="", employment_type=""):
    """Apply configured role-stack and experience filters to a job's title and description."""
    settings = CFG["search"]
    text = f"{title}\n{compact_jd(jd, 4000)}".lower()

    for word in settings.get("exclude_title_words") or []:
        if _contains_term(title, word):
            return 0, f"excluded title term: {word}"
    if str(settings.get("experience_level", "")).lower() == "fresher":
        for word in settings.get("fresher_exclude_title_words") or []:
            if _contains_term(title, word):
                return 0, f"seniority not suitable for fresher search: {word}"

    excluded = [str(skill) for skill in settings.get("exclude_skills") or []]
    for skill in excluded:
        if _contains_term(text, skill):
            return 0, f"excluded skill: {skill}"

    required = [str(skill) for skill in settings.get("required_skills_any") or []]
    if required and not any(_contains_term(text, skill) for skill in required):
        return 0, "missing required skills: " + " or ".join(required)

    employment_result = employment_type_gate(jd, employment_type)
    if employment_result[0] == 0:
        return employment_result

    experience_result = experience_gate({}, jd)
    if experience_result[0] == 0:
        return experience_result
    if (
        str(settings.get("experience_level", "")).lower() == "fresher"
        and experience_result[1] == "no experience requirement found"
        and not _FRESHER_ROLE.search(f"{title}\n{compact_jd(jd, 4000)}")
    ):
        return 0, "job is not explicitly identified as a fresher or entry-level role"

    location_result = location_criteria_gate(jd, location, search_location)
    if location_result[0] == 0 or location_result[1] != "location within home country":
        return location_result
    return experience_result


_EMPLOYMENT_TYPE_ALIASES = {
    "full-time": ("full-time", "full time", "fulltime", "full_time", "permanent", "regular"),
    "part-time": ("part-time", "part time", "parttime", "part_time"),
    "contract": ("contract", "contractor", "fixed term", "fixed-term", "fixed_term"),
    "internship": ("internship", "intern"),
    "temporary": ("temporary", "temp role"),
    "apprenticeship": ("apprenticeship", "apprentice"),
    "freelance": ("freelance", "freelancer"),
}


def employment_type_gate(jd, employment_type=""):
    allowed = CFG.get("search", {}).get("employment_types") or []
    if isinstance(allowed, str):
        allowed = [allowed]
    if not allowed:
        return 100, "employment type not restricted"

    text = f"{employment_type}\n{jd}".lower()
    detected = set()
    for kind, aliases in _EMPLOYMENT_TYPE_ALIASES.items():
        if any(_contains_term(text, alias) for alias in aliases):
            detected.add(kind)
    accepted = set()
    for value in allowed:
        normalized = str(value).strip().lower().replace("_", "-")
        for kind, aliases in _EMPLOYMENT_TYPE_ALIASES.items():
            if normalized == kind or normalized in aliases:
                accepted.add(kind)
    if not accepted:
        raise ValueError(f"Unsupported search.employment_types value: {', '.join(map(str, allowed))}")
    if detected & accepted:
        return 100, "employment type matches configuration"
    return 0, "job employment type is missing or not selected"


_COUNTRY_ALIASES = {
    "india": ("india",),
    "united states": ("united states of america", "united states", "usa", "u s", "us"),
    "australia": ("australia",),
    "canada": ("canada",),
    "united kingdom": ("united kingdom", "great britain", "uk", "england", "scotland", "wales"),
    "new zealand": ("new zealand",),
    "singapore": ("singapore",),
    "germany": ("germany",),
    "france": ("france",),
    "ireland": ("ireland",),
    "netherlands": ("netherlands", "the netherlands", "holland"),
    "japan": ("japan",),
    "united arab emirates": ("united arab emirates", "uae"),
    "saudi arabia": ("saudi arabia",),
}


def _canonical_country(value):
    normalized = re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()
    for country, aliases in _COUNTRY_ALIASES.items():
        if normalized == country or normalized in aliases:
            return country
    return normalized


def _country_in_text(value, candidates):
    normalized = re.sub(r"[^a-z0-9]+", " ", str(value or "").lower())
    for country in candidates:
        canonical = _canonical_country(country)
        aliases = _COUNTRY_ALIASES.get(canonical, (canonical,))
        for alias in aliases:
            words = re.sub(r"[^a-z0-9]+", " ", alias).strip()
            if words and re.search(r"(?<![a-z0-9])" + re.escape(words) + r"(?![a-z0-9])", normalized):
                return canonical
    return ""


def _remote_work_modes(text):
    normalized = str(text or "").lower()
    normalized = re.sub(
        r"\b(?:not\s+(?:a\s+)?|no\s+|non[- ]|isn['’]?t\s+(?:a\s+)?|is not\s+(?:a\s+)?)remote\b",
        " ",
        normalized,
    )
    normalized = re.sub(
        r"\bremote\b.{0,35}\b(?:not available|not offered|unavailable|not permitted)\b",
        " ",
        normalized,
    )
    modes = set()
    if re.search(r"\bremote\b|\bwork from anywhere\b|\bfully distributed\b", normalized):
        modes.add("remote")
    if re.search(r"\bhybrid\b", normalized):
        modes.add("hybrid")
    return modes


def _country_regex(country):
    aliases = _COUNTRY_ALIASES.get(country, (country,))
    alternatives = sorted(
        {
            r"\s+".join(re.escape(word) for word in re.sub(r"[^a-z0-9]+", " ", alias.lower()).split())
            for alias in aliases
            if alias
        },
        key=len,
        reverse=True,
    )
    return r"(?:" + "|".join(alternatives) + r")" if alternatives else ""


def _requires_local_presence(text, country=""):
    normalized = re.sub(r"[^a-z0-9]+", " ", str(text or "").lower())
    normalized = re.sub(
        r"\b(?:not|never)\s+(?:required|expected|necessary)\s+to\s+"
        r"(?:be\s+)?(?:based|located|resident|living|residing|live|reside|relocate|move)\s+"
        r"(?:in|within|from|to)\b",
        " ",
        normalized,
    )
    normalized = re.sub(
        r"\bno\s+(?:need|requirement)\s+to\s+"
        r"(?:be\s+)?(?:based|located|resident|living|residing|live|reside|relocate|move)\s+"
        r"(?:in|within|from|to)\b",
        " ",
        normalized,
    )
    normalized = re.sub(r"\bnot\s+(?:restricted|limited)\s+to\b", " ", normalized)
    if any(pattern.search(normalized) for pattern in _LOCAL_PRESENCE_REQUIREMENTS):
        return True

    countries = (country,) if country else _COUNTRY_ALIASES
    for candidate_country in countries:
        country_pattern = _country_regex(candidate_country)
        if not country_pattern:
            continue
        country_scoped_remote = re.compile(
            r"\b(?:remote|telecommute|work remotely)\b.{0,45}\b"
            r"(?:only\s+(?:in|within|from)\s+|restricted\s+to\s+|limited\s+to\s+|"
            r"within\s+|in\s+|from\s+)(?:the\s+)?"
            + country_pattern
            + r"(?![a-z0-9])",
            re.I,
        )
        country_only_applicants = re.compile(
            r"\b(?:"
            + country_pattern
            + r"\s+(?:based\s+)?(?:candidates|applicants|residents|citizens)\b"
            + r"|(?:for|to)\s+(?:the\s+)?"
            + country_pattern
            + r"\s+(?:based\s+)?(?:candidates|applicants)\b)"
            r".{0,30}\b(?:only|restricted|eligible|required)\b"
            r"|\b(?:only|restricted|limited)\s+(?:to\s+|for\s+)?(?:candidates|applicants)\b"
            r".{0,35}\b(?:in|from|within)\s+(?:the\s+)?"
            + country_pattern
            + r"(?![a-z0-9])",
            re.I,
        )
        country_based_applicants = re.compile(
            r"\b(?:for|to)\s+(?:the\s+)?"
            + country_pattern
            + r"\s+(?:based\s+)?(?:candidates|applicants)\b",
            re.I,
        )
        country_restricted_applicants = re.compile(
            r"\b(?:only|restricted|limited)\s+(?:the\s+)?"
            + country_pattern
            + r"\s+(?:based\s+)?(?:candidates|applicants|residents|citizens)\b",
            re.I,
        )
        country_limited_remote = re.compile(
            r"\b(?:remote|telecommute|work remotely)\b.{0,45}\b(?:the\s+)?"
            + country_pattern
            + r"\b.{0,20}\b(?:only|restricted|limited)\b",
            re.I,
        )
        if (
            country_scoped_remote.search(normalized)
            or country_only_applicants.search(normalized)
            or country_based_applicants.search(normalized)
            or country_restricted_applicants.search(normalized)
            or country_limited_remote.search(normalized)
        ):
            return True
    return False


def _requires_local_work_authorization(text, country=""):
    normalized = re.sub(r"[^a-z0-9]+", " ", str(text or "").lower())
    normalized = re.sub(
        r"\b(?:work authorization|authori[sz]ed to work|eligible to work|visa sponsorship)\b"
        r".{0,45}\bnot\s+(?:required|needed|mandatory)\b",
        " ",
        normalized,
    )
    normalized = re.sub(
        r"\b(?:not|never)\s+(?:required|needed|mandatory)\s+to\s+"
        r"(?:be\s+)?(?:authorized|authorised|eligible|permitted)\s+to\s+work\b",
        " ",
        normalized,
    )
    normalized = re.sub(
        r"\bno\s+(?:work authorization|visa|work permit)\b.{0,30}\b(?:required|needed)\b"
        r"|\b(?:work visa|work permit)\b.{0,30}\bnot\s+(?:required|needed|mandatory)\b",
        " ",
        normalized,
    )
    country_pattern = _country_regex(country)
    if not country_pattern:
        return bool(
            _LOCAL_WORK_AUTH_REQUIREMENT.search(normalized)
            or re.search(
                r"\b(?:must|need to|required to|have to)\s+(?:be\s+)?"
                r"(?:authorized|authorised|eligible|permitted)\s+to\s+work\b",
                normalized,
            )
        )

    country_term = r"(?<![a-z0-9])(?:the\s+)?" + country_pattern + r"(?![a-z0-9])"
    requirements = (
        rf"\b(?:authorized|authorised|eligible|permitted)\s+to\s+work\s+(?:in|within)\s+{country_term}",
        rf"\bwork\s+authorization\s+(?:in|for)\s+{country_term}\s+(?:is\s+)?(?:required|needed|mandatory)\b",
        rf"\b(?:visa|work permit)\s+(?:for|in)\s+{country_term}\s+(?:is\s+)?(?:required|needed|mandatory)\b",
        rf"\b{country_term}\s+(?:work authorization|work eligibility)\b.{0,30}"
        rf"\b(?:required|needed|mandatory)\b",
        r"\b(?:must|need to|required to)\s+(?:have|hold)\s+(?:a\s+)?(?:valid\s+)?"
        r"(?:work authorization|work visa|work permit)\b",
    )
    return (
        bool(_LOCAL_WORK_AUTH_REQUIREMENT.search(normalized))
        or any(re.search(pattern, normalized) for pattern in requirements)
    )


def location_criteria_gate(jd, location="", search_location=""):
    """Keep foreign jobs only when their location, work mode, and authorization fit settings."""
    settings = CFG.get("search") or {}
    country = CFG.get("country") or {}
    home_country = _canonical_country(country.get("home_country"))
    relocation_allowed = bool(
        country.get("want_to_apply_for_jobs_if_strictly_wants_to_relocate_to_their_country", False)
    )
    configured_visas = (CFG.get("visa") or {}).get("countries") or []
    if isinstance(configured_visas, str):
        configured_visas = [configured_visas]
    visa_countries = {_canonical_country(value) for value in configured_visas if str(value).strip()}

    possible_countries = {home_country, *visa_countries, *_COUNTRY_ALIASES.keys()}
    job_country = (_country_in_text(location, possible_countries)
                   or _country_in_text(search_location, possible_countries))
    job_text = f"{location}\n{jd}"

    if not job_country:
        if not country.get("search_outside_home_country"):
            if not home_country:
                return 0, "job country is unknown"
            if settings.get("remote_only") or home_country not in visa_countries:
                if "remote" not in _remote_work_modes(job_text):
                    return 0, "no work authorization configured; only explicitly remote roles are eligible"
            if home_country not in visa_countries and (
                _requires_local_presence(job_text)
                or _requires_local_work_authorization(job_text, home_country)
            ):
                return 0, "remote role requires local residence or work authorization"
            return 100, "location within home country"
        if settings.get("remote_only") and "remote" not in _remote_work_modes(job_text):
            return 0, "job country is unknown and remote work is not explicit"
        configured_modes = country.get("outside_home_work_modes") or ["remote"]
        if isinstance(configured_modes, str):
            configured_modes = [configured_modes]
        allowed_modes = {str(mode).strip().lower() for mode in configured_modes}
        found_modes = _remote_work_modes(job_text)
        if not (allowed_modes & found_modes):
            return 0, "job country is unknown and the configured remote work mode is not explicit"
        if _requires_local_presence(job_text):
            if not relocation_allowed:
                return 0, "job requires local residence or relocation"
            return 0, "job country is unknown; work authorization cannot be verified"
        if _requires_local_work_authorization(job_text):
            return 0, "job requires country-specific work authorization that is not configured"
        return 100, "remote role has no detected local-residence requirement"

    if job_country == home_country:
        if settings.get("remote_only") or job_country not in visa_countries:
            if "remote" not in _remote_work_modes(job_text):
                return 0, "no work authorization configured; only explicitly remote roles are eligible"
        if job_country not in visa_countries and (
            _requires_local_presence(job_text, job_country)
            or _requires_local_work_authorization(job_text, job_country)
        ):
            return 0, "remote role requires local residence or work authorization"
        return 100, "location within home country"

    if not country.get("search_outside_home_country"):
        return 0, f"outside-country search is disabled ({job_country})"

    configured_modes = country.get("outside_home_work_modes") or ["remote"]
    if isinstance(configured_modes, str):
        configured_modes = [configured_modes]
    allowed_modes = {str(mode).strip().lower() for mode in configured_modes}
    found_modes = _remote_work_modes(job_text)
    if not (allowed_modes & found_modes):
        return 0, "outside-country job is not in an allowed remote/hybrid mode"

    if _requires_local_presence(job_text, job_country):
        if not relocation_allowed:
            return 0, "job requires local residence or relocation"
        if job_country not in visa_countries:
            return 0, f"no work authorization configured for {job_country}"
    if _requires_local_work_authorization(job_text, job_country) and job_country not in visa_countries:
        return 0, f"no work authorization configured for {job_country}"

    return 100, "remote work mode matches configuration"


def fit_check(
    profile, jd, title="", location="", search_location="", employment_type="",
):
    """Fast small-model screen (~5s) so we don't spend a full tailoring run on a job you can't get."""
    gate = search_criteria_gate(title, jd, location, search_location, employment_type)
    if gate[0] == 0:
        return gate

    search_settings = CFG["search"]
    required_skills = search_settings.get("required_skills_any") or []
    excluded_skills = search_settings.get("exclude_skills") or []
    brief = {k: profile.get(k) for k in ("headline", "skills")}
    brief["experience"] = [{k: e.get(k) for k in ("title", "company", "start", "end")} for e in profile.get("experience") or []]
    prompt = f"""Rate how well this candidate fits this job, 0-100, like a recruiter screening in 10 seconds.
Score the core stack/role overlap, not every listed tool. Treat these configured required skills as the role
criteria: {required_skills}. Do not recommend jobs requiring these excluded skills: {excluded_skills}.
Experience requirements above the configured limit have already been filtered out.
Return JSON: {{"fit": 0, "reason": "max 12 words"}}

JOB: {title}
{compact_jd(jd, 3500)}

CANDIDATE: {_j(brief)}"""
    try:
        r = ai.ask_json(prompt, fast=True)
        return int(r.get("fit", 0)), str(r.get("reason", ""))
    except Exception:
        return 100, "fit check failed, not filtering"


def build_base(profile, role=""):
    """A polished general resume when there's no specific JD."""
    role = role or CFG["resume"].get("target_role") or profile.get("headline", "")
    prompt = f"""{RECRUITER}

Write the strongest general resume
for this person targeting "{role}" roles, optimized for ATS keyword search on LinkedIn/Naukri/Hirist.

{WRITING_RULES}

Return JSON: {{"keywords": ["top 20 keywords recruiters search for this role that the profile supports"],
              "resume": {RESUME_SCHEMA}}}

PROFILE (the only source of truth):
{_j(profile)}"""
    res = ai.ask_json(prompt)
    resume = _fix_contact(res["resume"], profile)
    _set_certifications(resume, profile, role)
    report = ats.score(resume, res.get("keywords", []))
    if report["ai_tells"]:
        resume = _refine(resume, profile, "", report)
        _set_certifications(resume, profile, role)
        report = ats.score(resume, res.get("keywords", []))
    report["must"], report["nice"], report["gaps"] = res.get("keywords", []), [], []
    return resume, report


def _refine(resume, profile, jd, report):
    prompt = f"""Improve this resume JSON. Keep the same schema and return only the resume JSON.

{WRITING_RULES}

Fix these issues:
- Missing JD keywords that the PROFILE supports: {report.get('fixable', [])}.
  Work each one naturally into a bullet, the summary or skills.
- Banned AI-sounding words found: {report['ai_tells']}. Rewrite those sentences in plain language.
- Only {report['quantified_pct']}% of bullets have numbers. Surface any numbers the PROFILE has; never invent.

RESUME:
{_j(resume)}

PROFILE (only source of truth):
{_j(profile)}"""
    out = ai.ask_json(prompt)
    return _fix_contact(out.get("resume", out), profile)


def _fix_contact(resume, profile):
    """Contact details always come from the profile/config, never from the model."""
    resume["name"] = profile.get("name") or resume.get("name", "")
    resume["contact"] = {**(resume.get("contact") or {}), **{k: v for k, v in (profile.get("contact") or {}).items() if v}}
    resume["certification_links"] = [dict(link) for link in profile.get("certification_links") or []]
    _restore_project_links(resume, profile)
    _ensure_project_bullets(resume, profile)
    profile_text = " ".join((profile.get("headline") or "", profile.get("summary") or ""))
    if re.search(r"\b(fresher|entry[- ]level)\b", profile_text, re.I):
        if _EXPERIENCE_DURATION.search(resume.get("summary") or "") and profile.get("summary"):
            resume["summary"] = profile["summary"]
    return resume


def _set_certifications(resume, profile, jd=""):
    """Add verified certificate focus and stack, ordered by relevance to the job."""
    certificates = profile.get("certifications") or []
    details = profile.get("certification_details") or []
    jd_lower = (jd or "").lower()

    def mention_position(topic):
        base = str(topic).split(" (")[0]
        aliases = [str(topic), base]
        if base.lower().startswith("apache kafka"):
            aliases.append("Kafka")
        if base.lower().startswith("spring cloud microservices"):
            aliases.extend(("Spring Cloud", "Microservices"))
        if base.lower().startswith("ci/cd"):
            aliases.append("CI/CD")
        found = [jd_lower.find(alias.lower()) for alias in aliases
                 if alias and jd_lower.find(alias.lower()) >= 0]
        return min(found) if found else -1

    lines = []
    for cert in certificates[:3]:
        cert_name = str(cert.get("name", "")) if isinstance(cert, dict) else str(cert)
        detail = next((item for item in details
                       if item.get("certification", "").lower() == cert_name.lower()), {})
        stack = list(detail.get("core_stack") or [])
        stack = [item for _, item in sorted(
            enumerate(stack),
            key=lambda pair: (mention_position(pair[1]) < 0,
                              mention_position(pair[1]) if mention_position(pair[1]) >= 0
                              else len(jd_lower) + pair[0]),
        )]
        provider = detail.get("provider") or ""
        heading = cert_name + (f", {provider}" if provider and provider.lower() not in cert_name.lower() else "")
        detail_parts = []
        if detail.get("focus"):
            detail_parts.append(f"Focus: {detail['focus']}")
        if stack:
            detail_parts.append("Core stack: " + ", ".join(stack))
        lines.append(heading + ("\n" + " | ".join(detail_parts) if detail_parts else ""))
    if lines:
        resume["certifications"] = lines


def _restore_project_links(resume, profile):
    """Reattach each source project's original URL to its matching tailored project, unchanged."""
    source = [p for p in profile.get("projects") or [] if p.get("link") or p.get("links")]
    used = set()
    for project in resume.get("projects") or []:
        idx, original = _match_source_project(project, source, used)
        if original:
            project["link"] = original.get("link", "")
            project["links"] = [dict(link) for link in original.get("links") or []]
            used.add(idx)
        else:
            project.pop("link", None)


def _match_source_project(project, sources, used):
    name = re.sub(r"[^a-z0-9]+", " ", (project.get("name") or "").lower()).strip()
    if not name:
        return None, None
    candidates = []
    for i, original in enumerate(sources):
        if i in used:
            continue
        original_name = re.sub(r"[^a-z0-9]+", " ", (original.get("name") or "").lower()).strip()
        if original_name:
            candidates.append((SequenceMatcher(None, name, original_name).ratio(), i))
    candidates.sort(reverse=True)
    if not candidates or candidates[0][0] < 0.82 or (
        len(candidates) > 1 and candidates[0][0] - candidates[1][0] < 0.12
    ):
        return None, None
    idx = candidates[0][1]
    return idx, sources[idx]


def _ensure_project_bullets(resume, profile):
    """Fill omitted project bullets from verified source facts, without inventing results."""
    sources = profile.get("projects") or []
    used = set()
    for project in resume.get("projects") or []:
        idx, original = _match_source_project(project, sources, used)
        if not original:
            continue
        used.add(idx)
        details = [str(detail).strip() for detail in original.get("details") or [] if str(detail).strip()]
        tech = [str(item).strip() for item in original.get("tech") or [] if str(item).strip()]
        if len(project.get("bullets") or []) >= 3 or not details or not tech:
            continue

        purpose = details[0]
        tech_source_detail = max(
            enumerate(details),
            key=lambda pair: (sum(item.lower() in pair[1].lower() for item in tech), -pair[0]),
        )[1]
        tech_detail = tech_source_detail
        if not any(item.lower() in tech_detail.lower() for item in tech):
            tech_detail = f"Implemented the project using {', '.join(tech)}."
        elif not all(item.lower() in tech_detail.lower() for item in tech):
            tech_detail = f"{tech_detail.rstrip(' .;')}. Tech stack: {', '.join(tech)}."

        impact_candidates = [detail for detail in details if detail not in (purpose, tech_source_detail)]
        if not impact_candidates:
            impact_candidates = [detail for detail in details if detail != purpose]
        if not impact_candidates:
            continue
        impact = max(
            enumerate(impact_candidates),
            key=lambda pair: (
                bool(re.search(r"\d|%", pair[1]))
                + bool(re.search(r"\b(reduc\w*|improv\w*|increas\w*|automat\w*|sav\w*|process\w*)\b", pair[1], re.I)),
                -pair[0],
            ),
        )[1]
        impact = re.sub(r"^Improving\b", "Improved", impact, flags=re.I)
        impact = re.sub(r"^Reducing\b", "Reduced", impact, flags=re.I)
        impact = re.sub(r"^Increasing\b", "Increased", impact, flags=re.I)
        project["bullets"] = [purpose, tech_detail, impact]
