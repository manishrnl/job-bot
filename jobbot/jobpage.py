"""Extract public job details from LinkedIn and other job-posting pages."""
import json
import re
import urllib.request
import urllib.error
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlsplit

from .config import CFG


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.jsonld = []
        self.title = []
        self.body = []
        self.in_title = False
        self.in_body = False
        self.in_jsonld = False
        self.script = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or "").strip().lower()
            if key and attrs.get("content"):
                self.meta[key] = attrs["content"]
        elif tag == "title":
            self.in_title = True
        elif tag == "body":
            self.in_body = True
        elif tag == "script":
            self.in_jsonld = "ld+json" in (attrs.get("type") or "").lower()
            self.script = []

        if tag in {"script", "style", "noscript", "svg", "nav", "footer"}:
            self.skip_depth += 1
        elif self.in_body and not self.skip_depth and tag in {
            "article", "br", "div", "h1", "h2", "h3", "li", "main", "p", "section"
        }:
            self.body.append("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "body":
            self.in_body = False
        elif tag == "script":
            if self.in_jsonld:
                self.jsonld.append("".join(self.script))
            self.in_jsonld = False
            self.script = []
        if tag in {"script", "style", "noscript", "svg", "nav", "footer"}:
            self.skip_depth = max(0, self.skip_depth - 1)
        elif self.in_body and not self.skip_depth and tag in {
            "article", "div", "h1", "h2", "h3", "li", "main", "p", "section"
        }:
            self.body.append("\n")

    def handle_data(self, data):
        if self.in_jsonld:
            self.script.append(data)
        elif self.in_title:
            self.title.append(data)
        elif self.in_body and not self.skip_depth:
            self.body.append(data)


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def _plain_text(value):
    parser = _TextParser()
    parser.feed(unescape(str(value or "")))
    text = " ".join(parser.parts)
    return re.sub(r"\s+", " ", text).strip()


def _job_postings(value):
    if isinstance(value, list):
        for item in value:
            yield from _job_postings(item)
    elif isinstance(value, dict):
        types = value.get("@type", [])
        if isinstance(types, str):
            types = [types]
        if any(str(item).lower() == "jobposting" for item in types):
            yield value
        for item in value.values():
            if isinstance(item, (dict, list)):
                yield from _job_postings(item)


def _company_name(value):
    if isinstance(value, dict):
        return str(value.get("name") or "").strip()
    return str(value or "").strip()


def _company_job_id(posting):
    identifier = posting.get("identifier")
    if isinstance(identifier, dict):
        return str(identifier.get("value") or "").strip()
    return str(identifier or "").strip()


def _job_location(posting):
    if "telecommute" in str(posting.get("jobLocationType") or "").lower():
        return "Remote"
    locations = posting.get("jobLocation") or []
    if isinstance(locations, dict):
        locations = [locations]
    parts = []
    for location in locations:
        address = location.get("address", {}) if isinstance(location, dict) else {}
        if not isinstance(address, dict):
            continue
        country = address.get("addressCountry") or ""
        if isinstance(country, dict):
            country = country.get("name") or country.get("alternateName") or ""
        parts.extend(
            str(value).strip()
            for value in (address.get("addressLocality"), address.get("addressRegion"), country)
            if value
        )
    return ", ".join(dict.fromkeys(parts))


def _job_employment_type(posting):
    value = posting.get("employmentType") or ""
    if isinstance(value, list):
        return ", ".join(str(item).strip() for item in value if str(item).strip())
    return str(value).strip()


def _fetch_html(url):
    request = urllib.request.Request(url, headers={
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
        "Accept-Language": "en-US,en;q=0.9",
    })
    timeout = max(1, float(CFG.get("search", {}).get("request_timeout_seconds", 20)))
    with urllib.request.urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.geturl(), response.read().decode(charset, "replace")


def _fetch_html_with_browser(url):
    from .browser import session

    with session() as (_, _, page):
        response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(1500)
        if response is not None and response.status in {429, 999}:
            raise urllib.error.HTTPError(
                page.url,
                response.status,
                "The job site is rate limiting automated requests",
                response.headers,
                None,
            )
        return page.url, page.content()


def _extract_linkedin(url):
    match = re.search(r"/jobs/view/(\d+)", urlsplit(url).path, re.I)
    if not match:
        return None
    from .platforms import linkedin_public

    job = linkedin_public.details({"id": match.group(1), "url": url, "title": "", "company": ""})
    if len(job.get("jd", "").strip()) >= 80:
        title = _plain_text(job.get("title"))
        company = _company_name(job.get("company"))
        if not company:
            page_title = re.sub(r"\s*\|\s*LinkedIn Jobs\s*$", "", title, flags=re.I)
            match_title = re.match(r"^(.+?)\s+at\s+(.+?)(?:\s+[—–]\s+.*)?$", page_title, re.I)
            if match_title:
                title, company = match_title.group(1).strip(), match_title.group(2).strip()
        return {
            "url": url,
            "title": title,
            "company": company,
            "jd": job["jd"],
            "employment_type": job.get("employment_type", ""),
        }
    return None


def extract(url):
    """Return title, company, description, and final URL from a public job page."""
    result = _extract_linkedin(url)
    if result:
        return result

    try:
        final_url, markup = _fetch_html(url)
    except urllib.error.HTTPError as exc:
        if exc.code not in {429, 999}:
            raise
        try:
            final_url, markup = _fetch_html_with_browser(url)
        except Exception as browser_exc:
            raise RuntimeError(
                "The job site returned HTTP 429 (Too Many Requests) and blocked automated access. "
                "Wait a few minutes, reduce repeated attempts, or use URL + Job Description mode "
                "with the description pasted manually."
            ) from browser_exc
    parser = _PageParser()
    parser.feed(markup)
    title = ""
    company = ""
    description = ""
    company_job_id = ""
    location = ""
    employment_type = ""
    for script in parser.jsonld:
        try:
            data = json.loads(script)
        except (TypeError, ValueError):
            continue
        posting = next(_job_postings(data), None)
        if posting:
            title = _plain_text(posting.get("title"))
            company = _company_name(posting.get("hiringOrganization"))
            description = _plain_text(posting.get("description"))
            company_job_id = _company_job_id(posting)
            location = _job_location(posting)
            employment_type = _job_employment_type(posting)
            if title and company and description:
                break

    title = title or _plain_text(parser.meta.get("og:title")) or _plain_text("".join(parser.title))
    company = company or _plain_text(parser.meta.get("og:site_name"))
    description = (description or _plain_text(parser.meta.get("og:description"))
                   or _plain_text(parser.meta.get("description"))
                   or _plain_text(" ".join(parser.body)))
    if len(description) < 80:
        raise ValueError(
            "Could not extract a full job description from this URL. "
            "The site may require login or block automated access; pass --jd with a text file instead."
        )
    return {
        "url": final_url,
        "title": title,
        "company": company,
        "jd": description,
        "company_job_id": company_job_id,
        "location": location or _plain_text(parser.meta.get("job:location")),
        "employment_type": employment_type,
    }