"""Public search helpers for job discovery without logging into a site.

This mirrors the LinkedIn job-search pattern so additional sources like Hirist and
company career portals can be added with the same interface:

    jobs = list(search(keywords, location, want, skip=...))

Each yielded item is a dict shaped like:
    {"id": ..., "title": ..., "company": ..., "location": ..., "url": ...}
"""

import html
import json
import re
import time
from urllib.error import HTTPError
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from .linkedin_public import search as linkedin_search


def _get(url, tries=3):
    last_err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/125.0.0.0 Safari/537.36"
                    ),
                    "Accept-Language": "en-US,en;q=0.9",
                },
            )
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as exc:  # pragma: no cover - used at runtime only
            last_err = exc
    raise RuntimeError(f"HTTP fetch failed for {url}: {last_err}")


def slugify(text):
    text = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return text or "jobs"


def _clean_text(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _google_external_url(href):
    href = html.unescape((href or "").strip())
    if not href:
        return ""
    href = urljoin("https://www.google.com", href)
    parsed = urlsplit(href)
    host = (parsed.hostname or "").lower()
    if host == "google.com" or host.endswith(".google.com"):
        if parsed.path in {"/url", "/aclk"}:
            params = urllib.parse.parse_qs(parsed.query)
            for key in ("q", "url", "adurl"):
                targets = params.get(key) or []
                if targets:
                    return _google_external_url(targets[0])
        return ""
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return ""
    return href.split("#", 1)[0]


class _GoogleJobsParser(HTMLParser):
    """Extract public Google Jobs cards and their external application links."""

    FIELDS = {
        "title": {"BjJfJf", "tNxQIb"},
        "company": {"vNEEBe", "a3jPc"},
        "location": {"Qk80Jf", "FqK3wc"},
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cards = []
        self.card = None
        self.card_depth = 0
        self.depth = 0
        self.capture = None

    def handle_starttag(self, tag, attrs):
        self.depth += 1
        attrs = dict(attrs)
        classes = set((attrs.get("class") or "").split())
        if self.card is None and tag in {"div", "li"} and "EimVGf" in classes:
            self.card = {
                "id": attrs.get("data-job-id") or attrs.get("data-id") or "",
                "title": "",
                "company": "",
                "location": "",
                "links": [],
            }
            self.card_depth = self.depth

        if self.card is None:
            return
        if not self.card["id"]:
            self.card["id"] = attrs.get("data-job-id") or attrs.get("data-id") or ""
        if tag == "a" and attrs.get("href"):
            self.card["links"].append(attrs["href"])
        for field, field_classes in self.FIELDS.items():
            if not self.card[field] and classes.intersection(field_classes):
                self.capture = (field, self.depth, [])
                break

    def handle_data(self, data):
        if self.capture:
            self.capture[2].append(data)

    def handle_endtag(self, tag):
        if self.capture and self.capture[1] == self.depth:
            field, _, parts = self.capture
            self.card[field] = re.sub(r"\s+", " ", " ".join(parts)).strip()
            self.capture = None
        if self.card is not None and self.card_depth == self.depth:
            self.cards.append(self.card)
            self.card = None
            self.card_depth = 0
            self.capture = None
        self.depth = max(0, self.depth - 1)


GOOGLE_POSTED_FILTERS = {"1h": "qdr:h", "24h": "qdr:d", "1w": "qdr:w"}


def _google_challenge_page(page):
    page = (page or "").lower()
    return any(marker in page for marker in ("unusual traffic", "/sorry/", "recaptcha"))


def _google_configured_query(keyword, location="", search_settings=None):
    """Build a Google Jobs query from live search settings without hardcoding role rules."""
    settings = search_settings or {}
    clean_keyword = str(keyword).strip()
    if "|" in clean_keyword:
        clean_keyword = clean_keyword.split("|", 1)[0].strip()
    parts = [clean_keyword] if clean_keyword else []
    parts.append("jobs")

    experience_level = str(settings.get("experience_level") or "").strip()
    if experience_level and experience_level.lower() not in {"any", "all"}:
        parts.append(experience_level)

    if location:
        parts.append(str(location).strip())
    return " ".join(part for part in parts if part).strip()


def _is_remote_location(location):
    return str(location or "").strip().casefold() in {"remote", "work from home", "wfh"}


def google_jobs_api_search(keywords, location, want, api_key, skip=lambda job_id: False,
                           on_status=None, on_query=None, search_settings=None):
    """Search Google Jobs through SerpApi's documented JSON API."""
    if not api_key:
        raise ValueError("Set SERPAPI_API_KEY in the root .env file to use the SerpApi provider.")
    if isinstance(keywords, str):
        keywords = [keywords]

    def report(message):
        if on_status:
            on_status(message)

    seen = set()
    count = 0
    for keyword in keywords:
        remote_location = _is_remote_location(location)
        query_location = "Remote" if remote_location else ""
        query = _google_configured_query(keyword, query_location, search_settings)
        search_params = {
            "engine": "google_jobs",
            "q": query,
            "api_key": api_key,
            "hl": "en",
        }
        if location and not remote_location:
            search_params["location"] = location
        if on_query:
            display_url = "https://www.google.com/search?" + urllib.parse.urlencode({
                "q": " ".join(part for part in (query, "" if remote_location else location) if part),
                "udm": "8",
                "hl": "en",
            })
            on_query(display_url)

        request = urllib.request.Request(
            "https://serpapi.com/search.json?" + urllib.parse.urlencode(search_params),
            headers={"Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8", "replace"))
        except HTTPError as exc:
            try:
                body = exc.read().decode("utf-8", "replace")
            except OSError:
                body = ""
            finally:
                exc.close()
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                payload = None
            detail = (
                payload.get("error") or payload.get("message")
                if isinstance(payload, dict)
                else body
            ) or str(exc.reason)
            detail = re.sub(r"\s+", " ", str(detail)).strip()
            for secret in {
                api_key,
                urllib.parse.quote(api_key, safe=""),
                urllib.parse.quote_plus(api_key),
            }:
                detail = detail.replace(secret, "[redacted]")
            report(f"Google Jobs provider request failed: HTTP {exc.code}: {detail[:180]}")
            return
        except (OSError, json.JSONDecodeError) as exc:
            detail = str(exc).replace(api_key, "[redacted]").splitlines()[0][:180]
            report(f"Google Jobs provider request failed: {detail}")
            return
        if not isinstance(data, dict):
            report("Google Jobs provider returned an invalid response.")
            return
        if data.get("error"):
            report("Google Jobs provider returned an error; check provider credentials and quota.")
            return

        for result in data.get("jobs_results") or []:
            if not isinstance(result, dict):
                continue
            links = result.get("apply_options") or []
            external_url = next(
                (_google_external_url(option.get("link")) for option in links
                 if isinstance(option, dict) and option.get("link")
                 and _google_external_url(option["link"])),
                "",
            )
            if not external_url:
                continue
            job_id = str(result.get("job_id") or external_url)
            extensions = result.get("detected_extensions") or {}
            if job_id in seen:
                continue
            seen.add(job_id)
            if skip(job_id):
                continue
            count += 1
            yield {
                "id": job_id,
                "title": result.get("title") or "",
                "company": result.get("company_name") or "",
                "location": result.get("location") or location,
                "url": external_url,
                "jd": result.get("description") or "",
                "employment_type": (
                    extensions.get("schedule_type", "") if isinstance(extensions, dict) else ""
                ),
            }
            if count >= want:
                return

    if not count:
        report("Google Jobs provider returned no new listings with external application links.")


class _GoogleRenderer:
    """Render public Jobs pages with a temporary browser when raw HTML has no cards."""

    def __init__(self):
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

        self._timeout_error = PlaywrightTimeoutError
        self._playwright = sync_playwright().start()
        try:
            try:
                self._browser = self._playwright.chromium.launch(channel="chrome", headless=True)
            except Exception:
                self._browser = self._playwright.chromium.launch(headless=True)
            self._page = self._browser.new_page()
        except Exception:
            self._playwright.stop()
            raise

    def get(self, url):
        self._page.goto(url, wait_until="domcontentloaded", timeout=30000)
        try:
            self._page.wait_for_selector("div.EimVGf", timeout=8000)
        except self._timeout_error:
            pass
        return self._page.content()

    def close(self):
        try:
            self._browser.close()
        finally:
            self._playwright.stop()


def google_search(keywords, location, want, skip=lambda job_id: False, posted=None,
                  on_status=None, on_query=None, search_settings=None):
    """Search Google's public Jobs panel and yield normalized external job links.

    Google may rate-limit or change its public HTML; this uses ordinary low-volume
    requests and does not attempt to bypass access controls or bot challenges.
    """
    if isinstance(keywords, str):
        keywords = [keywords]
    seen = set()
    count = 0
    renderer = None
    card_count = 0
    linked_card_count = 0
    skipped_count = 0

    def report(message):
        if on_status:
            on_status(message)

    try:
        for keyword in keywords:
            if count >= want:
                return
            query = _google_configured_query(keyword, location, search_settings)
            params = {"q": query, "udm": "8", "hl": "en", "num": "10"}
            if posted:
                try:
                    params["tbs"] = GOOGLE_POSTED_FILTERS[str(posted).lower()]
                except KeyError as exc:
                    choices = ", ".join(GOOGLE_POSTED_FILTERS)
                    raise ValueError(f"Google Jobs supports posted-time filters: {choices}") from exc
            url = "https://www.google.com/search?" + urllib.parse.urlencode(params)
            if on_query:
                on_query(url)
            try:
                page = _get(url, tries=1)
            except Exception as exc:
                report(f"Google request failed ({type(exc).__name__}); stopped.")
                return
            if _google_challenge_page(page):
                report(
                    "Google returned an automated-traffic challenge to this HTTP request. "
                    "It may not appear in your normal browser because the request context differs. "
                    "Stopped without retrying or bypassing the challenge. For structured results, "
                    "configure the optional SerpApi Google Jobs provider."
                )
                return
            parser = _GoogleJobsParser()
            parser.feed(page)
            has_external_links = any(
                card["title"] and any(_google_external_url(link) for link in card["links"])
                for card in parser.cards
            )
            if not parser.cards or not has_external_links:
                try:
                    if renderer is None:
                        renderer = _GoogleRenderer()
                    page = renderer.get(url)
                except Exception as exc:
                    report(f"Google page rendering failed ({type(exc).__name__}); stopped.")
                    return
                if _google_challenge_page(page):
                    report(
                        "Google returned an automated-traffic challenge to this browser request. "
                        "Stopped without retrying or bypassing the challenge."
                    )
                    return
                parser = _GoogleJobsParser()
                parser.feed(page)
            card_count += len(parser.cards)
            for card in parser.cards:
                title = card["title"]
                external_url = next((_google_external_url(link) for link in card["links"]
                                     if _google_external_url(link)), "")
                job_id = card["id"] or external_url
                if not title or not external_url or job_id in seen:
                    continue
                seen.add(job_id)
                linked_card_count += 1
                if skip(job_id):
                    skipped_count += 1
                    continue
                count += 1
                yield {
                    "id": job_id,
                    "title": title,
                    "company": card["company"],
                    "location": card["location"],
                    "url": external_url,
                }
                if count >= want:
                    return
            time.sleep(1)
        if not count:
            if not card_count:
                report("No job cards appeared in the HTTP or rendered results.")
            elif not linked_card_count:
                report("Google job cards appeared, but no external application links were extractable.")
            elif skipped_count == linked_card_count:
                report("All matching Google listings were already processed.")
            else:
                report("Google returned no new parseable job listings.")
    finally:
        if renderer is not None:
            try:
                renderer.close()
            except Exception:
                pass


def hirist_search(keywords, location, want, skip=lambda job_id: False):
    """Search Hirist public pages by keyword.

    This is intentionally simple and mirrors the LinkedIn API style. It focuses on
    the public `/k/<keyword>-jobs` pages and yields a consistent job dict.
    """
    seen = set()
    count = 0
    for keyword in keywords:
        if count >= want:
            break
        slug = slugify(keyword)
        url = f"https://www.hirist.tech/k/{slug}-jobs"
        params = {}
        if location:
            params["location"] = location
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        try:
            page = _get(url)
        except Exception:
            continue
        for match in re.finditer(r"https://www\.hirist\.tech/j/[A-Za-z0-9-]+", page):
            jid = match.group(0)
            if jid in seen or skip(jid):
                continue
            seen.add(jid)
            count += 1
            yield {
                "id": jid,
                "title": keyword,
                "company": "Hirist",
                "location": location or "India",
                "url": jid,
            }
            if count >= want:
                return


def company_search(company, keywords, location, want, skip=lambda job_id: False):
    """Generic company-career search adapter.

    This is a template for public job pages such as TCS, Infosys, Wipro, Capgemini,
    Cognizant or LTIMindtree. Most company portals use site-specific URLs and HTML,
    so this is intentionally a thin adapter around an actual company parser.
    """
    company = (company or "").strip()
    if not company:
        return []

    if company.lower() == "hirist":
        yield from hirist_search(keywords, location, want, skip)
        return

    # For large Indian IT companies, the usual path is a custom company-specific
    # parser. Keep the interface consistent, but do not guess unsupported URLs.
    raise NotImplementedError(
        f"No public search parser is wired for '{company}' yet. "
        "Add a site-specific search function before using it."
    )


def search(source, keywords, location, want, skip=lambda job_id: False):
    """Dispatcher for supported public search sources."""
    source = (source or "linkedin").lower()
    if source == "linkedin":
        yield from linkedin_search(keywords, location, want, skip)
        return
    if source == "hirist":
        yield from hirist_search(keywords, location, want, skip)
        return
    if source == "google":
        yield from google_search(keywords, location, want, skip)
        return
    if source in {"tcs", "infosys", "wipro", "capgemini", "cognizant", "ltimindtree", "hcltech"}:
        yield from company_search(source, keywords, location, want, skip)
        return
    raise ValueError(f"Unsupported public search source: {source}")
