"""Google Jobs discovery with tailored materials for manual applications."""
import json

from .. import ats, coverletter, jobpage, render, tailor, tracker
from ..config import CFG, search_locations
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
    if provider not in {"direct", "serpapi"}:
        raise SystemExit("search.google_jobs_provider must be 'direct' or 'serpapi'.")
    if provider == "serpapi" and posted:
        console.print(
            "[yellow]SerpApi's Google Jobs API does not document a posted-time filter; "
            "remove -t/--posted for this provider.[/]"
        )
        return 0
    if provider == "serpapi" and not settings.get("google_jobs_api_key"):
        raise SystemExit(
            "Set SERPAPI_API_KEY in the root .env file to use the SerpApi provider."
        )

    def search_jobs():
        ids = set()
        for search_location in search_locations(location):
            if provider == "serpapi":
                on_query = lambda url: console.print(f"[dim]SerpApi query preview:[/] {url}")
                found_jobs = public_search.google_jobs_api_search(
                    keywords, search_location, max(limit * 5, limit),
                    api_key=settings.get("google_jobs_api_key", ""),
                    skip=skip, on_status=search_status.append, on_query=on_query,
                    search_settings=settings,
                )
            else:
                on_query = lambda url: console.print(f"[dim]Google search URL:[/] {url}")
                found_jobs = public_search.google_search(
                    keywords, search_location, max(limit * 5, limit), skip=skip, posted=posted,
                    on_status=search_status.append, on_query=on_query,
                    search_settings=settings,
                )
            for found_job in found_jobs:
                if found_job["id"] in ids:
                    continue
                ids.add(found_job["id"])
                found_job["_search_location"] = search_location
                yield found_job

    jobs = search_jobs()
    prepared = 0
    found = 0
    tally = {}

    for job in jobs:
        if found >= limit:
            break
        found += 1
        title, company, url = job["title"], job["company"], job["url"]
        console.print(f"\n[bold]{title}[/]" + (f" @ {company}" if company else "")
                      + f"  [dim]{job.get('location') or job.get('_search_location') or location} | {url}[/]")
        record = (P, job["id"], title, company, url)
        if dry_run:
            console.print("  [cyan]dry run: discovery only; no resume generated[/]")
            tracker.record(*record, "dry_run", note="Discovered via Google Jobs; no resume generated.")
            prepared += 1
            tally["dry_run"] = tally.get("dry_run", 0) + 1
            continue

        company_job_id = job.get("company_job_id") or ""
        jd = (job.get("jd") or "").strip()
        try:
            details = jobpage.extract(url)
        except Exception as exc:
            if len(jd) < 80:
                note = str(exc).splitlines()[0][:180]
                tracker.record(*record, "error", note=note, company_job_id=company_job_id)
                console.print(f"  [yellow]Could not read the job description: {note}[/]")
                tally["error"] = tally.get("error", 0) + 1
                continue
            details = {}

        title = details.get("title") or title
        company = details.get("company") or company
        url = details.get("url") or url
        company_job_id = details.get("company_job_id") or company_job_id
        job_location = details.get("location") or job.get("location") or ""
        employment_type = details.get("employment_type") or job.get("employment_type", "")
        jd = (details.get("jd") or jd).strip()
        record = (P, job["id"], title, company, url)
        job.update(
            title=title,
            company=company,
            url=url,
            location=job_location,
            company_job_id=company_job_id,
            employment_type=employment_type,
        )
        if len(jd.strip()) < 80:
            note = "No full job description was available from the employer page."
            tracker.record(*record, "error", note=note, company_job_id=company_job_id)
            console.print(f"  [yellow]{note}[/]")
            tally["error"] = tally.get("error", 0) + 1
            continue

        excluded_companies = [name.lower() for name in settings.get("exclude_companies") or []]
        if any(name in company.lower() for name in excluded_companies):
            tracker.record(*record, "excluded", note="Excluded by search configuration.",
                           company_job_id=company_job_id)
            console.print("  [dim]excluded by config[/]")
            tally["excluded"] = tally.get("excluded", 0) + 1
            continue

        eligible, reason = tailor.search_criteria_gate(
            title, jd, job_location, job.get("_search_location", ""), employment_type,
        )
        if eligible < 100:
            tracker.record(*record, "excluded", note=reason, company_job_id=company_job_id)
            console.print(f"  [dim]excluded ({reason})[/]")
            tally["excluded"] = tally.get("excluded", 0) + 1
            continue
        overlap = ats.quick_match(profile, jd)
        min_overlap = int(apply_settings.get("min_skill_overlap", 2))
        if len(overlap) < min_overlap:
            tracker.record(*record, "low_match", note=f"skill overlap {len(overlap)}",
                           company_job_id=company_job_id)
            console.print(f"  [dim]only {len(overlap)} matching skills; skipped[/]")
            tally["low_match"] = tally.get("low_match", 0) + 1
            continue

        try:
            fit, fit_reason = tailor.fit_check(
                profile, jd, title, job_location, job.get("_search_location", ""), employment_type,
            )
            if fit < apply_settings.get("min_fit", 35):
                tracker.record(*record, "low_fit", note=fit_reason, fit=fit,
                               company_job_id=company_job_id)
                console.print(f"  [yellow]fit {fit}: {fit_reason} -> skipped[/]")
                tally["low_fit"] = tally.get("low_fit", 0) + 1
                continue
            resume, report = tailor.tailor(profile, jd, title, company)
            if report["score"] < apply_settings.get("min_match_score", 45):
                tracker.record(*record, "low_match", report["score"], fit=fit,
                               company_job_id=company_job_id)
                console.print(f"  [yellow]ATS {report['score']} below threshold; skipped[/]")
                tally["low_match"] = tally.get("low_match", 0) + 1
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
            tracker.record(*record, "error", note=note, company_job_id=company_job_id)
            console.print(f"  [red]resume preparation failed: {note}[/]")
            tally["error"] = tally.get("error", 0) + 1
            continue

        report_table(report, pdf)
        note = (f"Found via Google Jobs; open the job link and apply manually. "
                f"Cover letter PDF: {cover_pdf}")
        tracker.record(*record, "apply_manually", report["score"], pdf, note, fit=fit,
                       company_job_id=company_job_id)
        console.print(f"  [green]Resume ready for manual application:[/] {pdf}")
        console.print(f"  [green]Cover letter ready:[/] {cover_pdf}")
        prepared += 1
        tally["apply_manually"] = tally.get("apply_manually", 0) + 1

    if not found:
        reason = search_status[-1] if search_status else "No new parseable results were returned."
        console.print(f"[yellow]{reason}[/]")
    elif not dry_run:
        console.print(f"[dim]{prepared} of {found} Google job(s) prepared; all {found} tracked in Excel.[/]")
        if tally:
            summary = ", ".join(
                f"{status.replace('_', '-')}={count}"
                for status, count in sorted(tally.items())
            )
            console.print(f"[dim]Google result statuses: {summary}[/]")
        if found and not prepared:
            console.print(
                "[yellow]No resumes were prepared. Jobs are usually rejected by "
                "settings/job-search.yaml fresher/title/skill/visa rules or "
                "settings/application-settings.yaml fit and ATS thresholds; "
                "review the Excel Note column for exact reasons.[/]"
            )
    return found