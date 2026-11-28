"""Google Jobs discovery with tailored materials for manual applications."""
import json

from .. import ats, coverletter, jobpage, render, tailor, tracker
from ..config import CFG
from ..pipeline import console, report_table
from . import public_search

P = "google"


def profile_search_keywords(profile, configured_keywords=()):
    """Use role-focused profile fields, followed by configured search preferences."""
    candidates = [profile.get("headline", "")]
    candidates.extend(
        role.get("title", "")
        for role in (profile.get("experience") or [])[:2]
        if isinstance(role, dict)
    )
    candidates.extend(configured_keywords or [])

    keywords, seen = [], set()
    for candidate in candidates:
        for keyword in str(candidate or "").split(","):
            keyword = keyword.strip()
            key = keyword.casefold()
            if keyword and key not in seen:
                seen.add(key)
                keywords.append(keyword)
    return keywords


def apply(profile, keywords, location, limit, dry_run=False, posted=None):
    """Find Google Jobs listings and prepare resumes without submitting applications."""
    settings = CFG["search"]
    apply_settings = CFG["apply"]
    skip = lambda job_id: tracker.seen(P, job_id)
    search_status = []
    provider = str(settings.get("google_jobs_provider") or "direct").strip().lower()
    if provider == "serpapi":
        if posted:
            console.print(
                "[yellow]SerpApi's Google Jobs API does not document a posted-time filter; "
                "remove -t/--posted for this provider.[/]"
            )
            return 0
        if not settings.get("google_jobs_api_key"):
            raise SystemExit(
                "Set search.google_jobs_api_key in config.yaml to use the SerpApi provider."
            )
        on_query = lambda url: console.print(f"[dim]SerpApi query preview:[/] {url}")
        jobs = public_search.google_jobs_api_search(
            keywords, location, max(limit * 5, limit),
            api_key=settings.get("google_jobs_api_key", ""),
            skip=skip, on_status=search_status.append, on_query=on_query,
        )
    elif provider == "direct":
        on_query = lambda url: console.print(f"[dim]Google search URL:[/] {url}")
        jobs = public_search.google_search(
            keywords, location, max(limit * 5, limit), skip=skip, posted=posted,
            on_status=search_status.append, on_query=on_query,
        )
    else:
        raise SystemExit("search.google_jobs_provider must be 'direct' or 'serpapi'.")
    prepared = 0
    found = 0

    for job in jobs:
        if prepared >= limit:
            break
        found += 1
        title, company, url = job["title"], job["company"], job["url"]
        console.print(f"\n[bold]{title}[/]" + (f" @ {company}" if company else "")
                      + f"  [dim]{job.get('location') or location} | {url}[/]")
        if dry_run:
            console.print("  [cyan]dry run: discovery only; no resume generated[/]")
            prepared += 1
            continue

        record = (P, job["id"], title, company, url)
        jd = (job.get("jd") or "").strip()
        try:
            details = jobpage.extract(url)
        except Exception as exc:
            if len(jd) < 80:
                note = str(exc).splitlines()[0][:180]
                tracker.record(*record, "error", note=note)
                console.print(f"  [yellow]Could not read the job description: {note}[/]")
                continue
            details = {}

        title = details.get("title") or title
        company = details.get("company") or company
        url = details.get("url") or url
        jd = (details.get("jd") or jd).strip()
        record = (P, job["id"], title, company, url)
        if len(jd.strip()) < 80:
            note = "No full job description was available from the employer page."
            tracker.record(*record, "error", note=note)
            console.print(f"  [yellow]{note}[/]")
            continue

        excluded_titles = [word.lower() for word in settings.get("exclude_title_words") or []]
        excluded_companies = [name.lower() for name in settings.get("exclude_companies") or []]
        if any(word in title.lower() for word in excluded_titles) or any(
                name in company.lower() for name in excluded_companies):
            tracker.record(*record, "excluded", note="Excluded by search configuration.")
            console.print("  [dim]excluded by config[/]")
            continue

        eligible, reason = tailor.search_criteria_gate(title, jd)
        if eligible < 100:
            tracker.record(*record, "excluded", note=reason)
            console.print(f"  [dim]excluded ({reason})[/]")
            continue
        overlap = ats.quick_match(profile, jd)
        min_overlap = int(apply_settings.get("min_skill_overlap", 2))
        if len(overlap) < min_overlap:
            tracker.record(*record, "low_match", note=f"skill overlap {len(overlap)}")
            console.print(f"  [dim]only {len(overlap)} matching skills; skipped[/]")
            continue

        try:
            fit, fit_reason = tailor.fit_check(profile, jd, title)
            if fit < apply_settings.get("min_fit", 35):
                tracker.record(*record, "low_fit", note=fit_reason, fit=fit)
                console.print(f"  [yellow]fit {fit}: {fit_reason} -> skipped[/]")
                continue
            resume, report = tailor.tailor(profile, jd, title, company)
            if report["score"] < apply_settings.get("min_match_score", 45):
                tracker.record(*record, "low_match", report["score"], fit=fit)
                console.print(f"  [yellow]ATS {report['score']} below threshold; skipped[/]")
                continue
            letter = coverletter.write(profile, jd, title, company)
            cover_pdf = render.save_cover_letter(letter, render.slug(company, title))
            pdf = render.save(resume, company or title)
            pdf.with_suffix(".json").write_text(json.dumps({
                "job": {**job, "title": title, "company": company, "url": url, "jd": jd},
                "resume": resume,
                "report": report,
                "cover_letter": letter,
                "cover_letter_pdf": str(cover_pdf),
            }, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception as exc:
            note = str(exc).splitlines()[0][:180]
            tracker.record(*record, "error", note=note)
            console.print(f"  [red]resume preparation failed: {note}[/]")
            continue

        report_table(report, pdf)
        note = (f"Found via Google Jobs; open the job link and apply manually. "
                f"Cover letter PDF: {cover_pdf}")
        tracker.record(*record, "apply_manually", report["score"], pdf, note, fit=fit)
        console.print(f"  [green]Resume ready for manual application:[/] {pdf}")
        console.print(f"  [green]Cover letter ready:[/] {cover_pdf}")
        prepared += 1

    if not found:
        reason = search_status[-1] if search_status else "No new parseable results were returned."
        console.print(f"[yellow]{reason}[/]")
    return prepared