"""Answers application-form questions: contact fields -> config rules -> cache -> AI."""
import difflib
import hashlib
import json
import re

from . import ai
from .config import CFG, DATA

CACHE_PATH = DATA / "answers_cache.json"
_cache = json.loads(CACHE_PATH.read_text()) if CACHE_PATH.exists() else {}
_job = {"title": "", "company": "", "jd": ""}
_profile = {}

PLACEHOLDERS = {"", "select", "select an option", "please select", "choose", "--", "none selected", "-"}


def set_context(profile, title="", company="", jd=""):
    _profile.clear()
    _profile.update(profile)
    _job.update(title=title, company=company, jd=jd)


def pick_option(answer, options):
    opts = [o for o in options if o.strip().lower() not in PLACEHOLDERS]
    if not opts:
        return None
    a = answer.strip().lower()
    for o in opts:
        if o.strip().lower() == a:
            return o
    for o in opts:
        if a and (a in o.lower() or o.lower() in a):
            return o
    m = difflib.get_close_matches(answer, opts, n=1, cutoff=0.0)
    return m[0] if m else opts[0]


def _contact(q):
    c = _profile.get("contact") or {}
    name = (_profile.get("name") or "").split()
    links = c.get("links") or []
    link = lambda s: next((l for l in links if s in l.lower()), "")
    rules = [
        (("first name",), name[0] if name else ""),
        (("last name", "surname"), name[-1] if len(name) > 1 else ""),
        (("full name", "your name"), _profile.get("name", "")),
        (("email",), c.get("email", "")),
        (("mobile", "phone", "contact number"), re.sub(r"^\+?91[\s-]*", "", c.get("phone", ""))),
        (("linkedin",), link("linkedin")),
        (("github",), link("github")),
        (("portfolio", "website", "personal site"), next((l for l in links if "linkedin" not in l.lower()), "")),
        (("current city", "current location", "city", "location"), c.get("location", "")),
    ]
    for keys, val in rules:
        if val and any(k in q for k in keys):
            return val
    return None


NAV_JUNK = re.compile(r"my network|notifications|for business|messaging|skip to (main|search)", re.I)
META = re.compile(r"not a (form )?question|can.?t answer|cannot answer|unable to|please (share|provide|check)|"
                  r"as an ai|appears to be|i.?m sorry|no answer|scraped|navigation", re.I)
EXPERIENCE_QUESTION = re.compile(
    r"\bexperience\b|\bhow many years\b|\bhow long have you\b|"
    r"\byears?\s+(?:of\s+(?:work|professional|industry)|working|worked|with|in|using)\b", re.I)


def _ctc_units(q, value):
    """CTC in config can be LPA ("7") or rupees ("700000"); answer in the unit the question asks for."""
    try:
        v = float(value.replace(",", "").lower().replace("lpa", "").strip())
    except ValueError:
        return value
    lpa = v / 100000 if v >= 1000 else v
    if re.search(r"rupees|inr|₹|in numbers|absolute|per annum \(in", q) and not re.search(r"lpa|lakh|lac", q):
        return str(int(lpa * 100000))
    return f"{lpa:g}"


def looks_like_question(label):
    return bool(label) and len(label) <= 300 and not NAV_JUNK.search(label)


def default_answer(question, options, numeric):
    """Leave factual questions unanswered when profile/config data cannot support a response."""
    return ""


def answer(question, options=None, numeric=False, long=False):
    q = " ".join(question.lower().split())
    options = [o for o in (options or []) if o]
    experience_question = bool(EXPERIENCE_QUESTION.search(q))

    ans = _contact(q) if not options else None

    skill_specific = (re.search(r"\bexperience\b.*\b(with|in|using|on)\b", q)
                      and not re.search(r"\b(total|overall|industry|it industry|relevant)\b", q))
    if ans is None:
        for rule in CFG.get("answers") or []:
            if skill_specific and any("experience" in m.lower() for m in rule.get("match", [])):
                continue
            if any(m.lower() in q for m in rule.get("match", [])):
                value = str(rule.get("answer", ""))
                if not value.strip():
                    continue
                ans = _ctc_units(q, value) if "ctc" in rule["match"][0] else value
                break

    cache_context = json.dumps(
        {"profile": _profile, "job": _job},
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    )
    profile_key = hashlib.sha256(cache_context.encode("utf-8")).hexdigest()
    key = profile_key + "|" + q + ("|" + "|".join(options) if options else "")
    if ans is None and not experience_question and "cover letter" not in q and key in _cache:
        ans = _cache[key]

    if ans is None:
        ans = _ask_ai(question, options, numeric, long or "cover letter" in q)
        valid = ans and not META.search(ans) and (not options or _matches(ans, options))
        if not valid:
            ans = "" if experience_question else default_answer(q, options, numeric)
        elif not experience_question and "cover letter" not in q:
            _cache[key] = ans
            CACHE_PATH.write_text(json.dumps(_cache, indent=2, ensure_ascii=False))

    if numeric and ans:
        m = re.search(r"\d+(\.\d+)?", ans.replace(",", ""))
        ans = m.group(0) if m else "0"
    if options and ans:
        ans = pick_option(ans, options) or ans
    return ans


def _matches(ans, options):
    a = ans.strip().lower()
    return any(a == o.strip().lower() or (len(a) > 1 and (a in o.lower() or o.lower() in a)) for o in options)


def _brief():
    """Compact profile for form answers (~1/5 of the full JSON): stack + role timeline."""
    p = _profile
    exp = "; ".join(f"{e.get('title')} @ {e.get('company')} ({e.get('start')}-{e.get('end')})"
                    for e in p.get("experience") or [])
    edu = "; ".join(f"{e.get('degree')} {e.get('school')} {e.get('end', '')}" for e in p.get("education") or [])
    return (f"{p.get('name')} | {p.get('headline')} | {(p.get('contact') or {}).get('location', '')}\n"
            f"Skills: {', '.join(p.get('skills') or [])}\nExperience: {exp}\nEducation: {edu}")


def _ask_ai(question, options, numeric, long):
    facts = {r["match"][0]: r["answer"] for r in CFG.get("answers") or [] if r.get("match")}
    fmt = ("Reply with EXACTLY one of these options, copied verbatim: " + json.dumps(options)) if options else \
          ("Reply with a number only (digits, no units)." if numeric else
           ("Reply in 90-140 words, plain and specific, no cliches, no em dashes." if long else
            "Reply in one short line (max 20 words)."))
    prompt = f"""You are filling a job application form on behalf of this candidate. Answer truthfully from
the profile and configured answers. Never invent experience, skills, availability, or eligibility.
Use only the profile or configured answers to state years of experience. Do not count projects or
education as professional employment, and do not assume a minimum number of years for a skill.
Answer logistics, work authorization, salary, and preferences only when supported by configured facts.
For self-ratings, use only evidence in the profile. If a factual answer cannot be determined, return an
empty response. Never explain or ask for clarification.

Question: {question}
{fmt}

Job: {_job['title']} at {_job['company']}
Job (excerpt): {_job['jd'][:1200]}
Known answers: {json.dumps(facts, separators=(",", ":"))}
Candidate: {_brief()}"""
    try:
        out = ai.ask(prompt, fast=not long).strip()
    except RuntimeError:
        return ""
    if long or not out:
        return out
    return out.splitlines()[0].strip().strip('"')
