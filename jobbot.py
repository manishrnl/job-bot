#!/usr/bin/env python3
"""jobbot: LinkedIn-profile -> tailored ATS resume -> auto apply. Run `./jb` for the menu or `./jb -h`."""
import argparse
import csv
import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from rich.prompt import Prompt
from rich.table import Table

from jobbot import ai, ats, coverletter, jobpage, render, tailor, tracker
from jobbot import profile as prof
from jobbot.config import CFG, LEGACY_PROFILE_PATH, OUT, PROFILE_PATH, save_settings
from jobbot.dashboard_data import deduplicate_jobs_csv
from jobbot.pipeline import console, report_table, tailored_resume

LOGIN_URLS = {
    "linkedin": "https://www.linkedin.com/login",
    "hirist": "https://www.hirist.tech/login",
    "naukri": "https://www.naukri.com/nlogin/login",
}


def cmd_init(a):
    paths = [Path(p).expanduser() for p in a.pdf]
    for p in paths:
        if not p.exists():
            raise SystemExit(f"File not found: {p}")
    console.print(f"Using AI backend: [bold]{ai.backend()}[/]")
    with console.status("Reading your profile..."):
        p = prof.build(paths)
    console.print(f"[green]Saved {PROFILE_PATH}[/]: {p.get('name')} | {len(p.get('experience', []))} roles, "
                  f"{len(p.get('skills', []))} skills, {len(p.get('projects', []))} projects")
    if not (p.get("contact") or {}).get("phone"):
        console.print("[yellow]No phone number found. Add it in settings/personal-details.yaml.[/]")
    if sys.stdin.isatty():
        cmd_complete(a)
    else:
        console.print("Next: [bold]./jb complete[/] to fill in what the PDF didn't have.")


def _months(s):
    import datetime
    if not s or s.lower().startswith("present"):
        d = datetime.date.today()
        return d.year * 12 + d.month
    try:
        d = datetime.datetime.strptime(s[:8].strip(), "%b %Y")
        return d.year * 12 + d.month
    except ValueError:
        return None


def total_years(p):
    months = 0
    for x in p.get("experience") or []:
        if "intern" in (x.get("title") or "").lower():
            continue
        s, e = _months(x.get("start")), _months(x.get("end") or "Present")
        if s and e and e >= s:
            months += e - s + 1
    return months // 12


def _save_config(cfg):
    save_settings(cfg)


def _set_answer(cfg, first_match, value):
    for r in cfg["answers"]:
        if r["match"][0] == first_match:
            r["answer"] = str(value)
            return


def cmd_complete(a):
    """Ask for profile details missing from PDFs and save the split settings."""
    p = prof.load()
    cfg = CFG
    c = p.setdefault("contact", {})
    ask = lambda q, d="": Prompt.ask(q, default=d or None) or ""
    console.print("\n[bold]Filling in what the PDF didn't have[/] (Enter keeps the value in brackets)\n")

    c["phone"] = ask("Phone", c.get("phone", ""))
    c["location"] = ask("Current city", c.get("location", ""))
    links = list(c.get("links") or [])
    if not any("github" in l for l in links):
        gh = ask("GitHub URL (blank to skip)")
        if gh:
            links.append(gh)
    if not any("github" not in l and "linkedin" not in l for l in links):
        site = ask("Portfolio/website URL (blank to skip)")
        if site:
            links.append(site)
    c["links"] = links

    for ed in p.get("education") or []:
        if not ed.get("end"):
            ed["start"] = ask(f"{ed.get('degree')}: start year", ed.get("start", ""))
            ed["end"] = ask(f"{ed.get('degree')}: end year", ed.get("end", ""))
            cg = ask("CGPA/percentage (blank to skip)")
            if cg:
                ed["details"] = f"CGPA: {cg}" if "." in cg and float(cg.rstrip('%')) <= 10 else f"Score: {cg}"

    if not p.get("projects") and Prompt.ask("Add projects? (resumes with 1-3 projects do better)",
                                            choices=["y", "n"], default="y") == "y":
        while True:
            name = ask("Project name (blank to finish)")
            if not name:
                break
            p.setdefault("projects", []).append({
                "name": name,
                "tech": [t.strip() for t in ask("Tech used (comma separated)").split(",") if t.strip()],
                "link": ask("Link (blank to skip)"),
                "details": [d.strip() for d in ask("What it does + any numbers (separate points with ;)").split(";") if d.strip()],
            })
    prof.save(p)

    cfg["contact"].update(phone=c["phone"], location=c["location"], links=c["links"])
    _set_answer(cfg, "total experience", ask("Total years of experience", str(total_years(p))))
    _set_answer(cfg, "notice period", ask("Notice period in days", "30"))
    _set_answer(cfg, "current ctc", ask("Current CTC in rupees per year (e.g. 800000)"))
    _set_answer(cfg, "expected ctc", ask("Expected CTC in rupees per year"))
    for rule in cfg.get("answers") or []:
        if not str(rule.get("answer", "")).strip() and rule.get("match"):
            label = str(rule["match"][0]).capitalize()
            rule["answer"] = Prompt.ask(f"Application answer for {label} (blank to skip)", default="").strip()
    cfg["search"]["keywords"] = [k.strip() for k in ask(
        "Job titles to search (comma separated)", ", ".join(cfg["search"]["keywords"])).split(",") if k.strip()]
    cfg["search"]["location"] = ask("Job location to search", cfg["search"]["location"])
    cfg["resume"]["target_role"] = ask(
        "Main target role for the master resume",
        cfg["resume"].get("target_role") or p.get("headline") or cfg["search"]["keywords"][0],
    )
    _save_config(cfg)
    console.print("\n[green]Saved the profile and split settings under settings/.[/] Next: [bold]./jb build[/]")


def cmd_build(a):
    p = prof.load()
    if a.url:
        url = a.url.strip()
        if not _is_http_url(url):
            raise SystemExit("Job URL must be a valid http or https URL")
        jd = getattr(a, "jd", "")
        jd_text = getattr(a, "jd_text", "")
        title = getattr(a, "title", "")
        company = getattr(a, "company", "")
        try:
            details = jobpage.extract(url)
        except Exception as exc:
            if not jd and not jd_text:
                raise SystemExit(f"Could not read the job page: {exc}") from exc
            details = {"url": url, "title": "", "company": "", "jd": ""}
        if jd:
            jd_path = Path(jd).expanduser()
            if not jd_path.is_file():
                raise SystemExit(f"Job description file not found: {jd_path}")
            jd_text = jd_path.read_text(encoding="utf-8").strip()
        if jd_text:
            details["jd"] = jd_text
        role = title or a.role or details.get("title", "") or p.get("headline", "") or CFG["resume"].get("target_role", "")
        company = company or details.get("company", "")
        if not details.get("jd", "").strip():
            raise SystemExit("No job description was available from the URL or --jd input")
        with console.status("Writing a resume for the job..."):
            resume, rep = tailor.tailor(p, details["jd"], role, company)
            pdf = render.save(resume, render.slug(company or "job", role))
            letter = coverletter.write(p, details["jd"], role, company)
            cover_pdf = render.save_cover_letter(letter, render.slug(company, role))
            pdf.with_suffix(".json").write_text(json.dumps({
                "job": details,
                "resume": resume,
                "report": rep,
                "cover_letter": letter,
                "cover_letter_pdf": str(cover_pdf),
            }, indent=2, ensure_ascii=False), encoding="utf-8")
        job_url = details.get("url") or url
        tracker.record(
            "manual", details.get("company_job_id") or job_url, role,
            company, job_url, "apply_manually", rep["score"], pdf,
            f"Resume and cover letter tailored from job URL; apply manually. Cover letter PDF: {cover_pdf}",
        )
    else:
        with console.status("Writing your master resume..."):
            resume, rep = tailor.build_base(p, a.role)
            pdf = render.save(resume, render.slug("master", a.role or CFG["resume"].get("target_role", "")))
            pdf.with_suffix(".json").write_text(
                json.dumps({"resume": resume, "report": rep}, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
    report_table(rep, pdf)


def _is_http_url(value):
    parsed_url = urlsplit(str(value).strip())
    return parsed_url.scheme.lower() in {"http", "https"} and bool(parsed_url.netloc)


def _read_jd(a):
    if a.jd:
        return Path(a.jd).expanduser().read_text()
    console.print("Paste the job description, then press Ctrl-D:")
    return sys.stdin.read()


def cmd_tailor(a):
    p = prof.load()
    if a.url:
        from jobbot.browser import session
        with session() as (pw, ctx, page):
            page.goto(a.url, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            jd = page.inner_text("body")
            title = a.title or page.title()
            url = page.url or a.url
            pdf, report = tailored_resume(p, jd, title, a.company, pw=pw)
        tracker.record(
            "manual", url, title, a.company, url, "apply_manually", report["score"], pdf,
            "Resume tailored from job URL; apply manually.",
        )
    else:
        tailored_resume(p, _read_jd(a), a.title, a.company)


def cmd_score(a):
    path = Path(a.resume).expanduser()
    text = prof.pdf_text(path) if path.suffix.lower() == ".pdf" else path.read_text()
    jd = _read_jd(a)
    with console.status("Extracting JD keywords..."):
        kw = ai.ask_json("List the keywords an ATS would match for this job description. JSON: "
                         '{"must": [max 15 required hard skills/tools, JD spelling], "nice": [max 15 nice-to-have]}\n\n'
                         + jd[:12000])
    rep = ats.score(text, kw.get("must", []), kw.get("nice", []))
    report_table(rep)


def cmd_login(a):
    from jobbot.browser import session
    url = LOGIN_URLS.get(a.site, a.site)
    with session(headless=False) as (pw, ctx, page):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
        except Exception as e:
            raise SystemExit(
                f"Could not reach {url}. Check your internet/DNS and try again. "
                "If LinkedIn is blocked on this network, use a different connection or log in through a browser with working internet access."
            ) from e
        input(f"Log in to {a.site} in the browser window (solve any captcha/OTP), then press Enter here... ")
    console.print("[green]Session saved.[/] You won't need to log in again until it expires.")


def cmd_use_chrome(a):
    import subprocess
    from jobbot.browser import chrome_profiles, import_chrome
    profs = chrome_profiles()
    if not profs:
        raise SystemExit(
            "No Chrome profiles were found. Install or launch Chrome once, sign in, and retry. "
            "If you use a different Chrome profile or browser, use './jb login linkedin' instead."
        )
    t = Table("#", "Chrome profile", "Account")
    for i, (d, name, email) in enumerate(profs, 1):
        t.add_row(str(i), name, email or "-")
    if a.profile:
        want = a.profile.strip().lower()
        i = next((n for n, (d, name, email) in enumerate(profs, 1)
                  if want in (d.lower(), name.lower(), (email or "").lower())), None)
        if i is None:
            console.print(t)
            raise SystemExit(f"No Chrome profile matching '{a.profile}'. Use a name from the table above.")
    else:
        console.print(t)
        i = int(Prompt.ask("Which profile is logged in to LinkedIn/Hirist?",
                           choices=[str(n) for n in range(1, len(profs) + 1)]))
    if sys.platform == "win32":
        running = "chrome.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq chrome.exe"],
                                                 capture_output=True, text=True).stdout.lower()
    else:
        name = "Google Chrome" if sys.platform == "darwin" else "chrome"
        running = subprocess.run(["pgrep", "-x", name], capture_output=True).returncode == 0
    if running:
        console.print("[yellow]Chrome is open. Quit it (Cmd+Q) so your latest logins are saved to disk.[/]")
        input("Press Enter after quitting Chrome... ")
    with console.status("Copying profile..."):
        import_chrome(profs[i - 1][0])
    console.print(f"[green]Done. The bot now uses a copy of '{profs[i - 1][1]}' with your logins.[/] "
                  "You can reopen Chrome; both run side by side.")


def cmd_apply(a):
    apply_url = getattr(a, "url", "").strip()
    if apply_url:
        if getattr(a, "live", False):
            raise SystemExit("The URL workflow is review-and-submit manually; it does not support --live.")
        from types import SimpleNamespace
        cmd_prepare(SimpleNamespace(
            url=apply_url,
            jd=getattr(a, "jd", ""),
            jd_text="",
            title=getattr(a, "title", ""),
            company=getattr(a, "company", ""),
        ))
        return
    if a.live and a.platform == "google":
        raise SystemExit(
            "Google Jobs does not submit applications. Omit --live to prepare documents for manual applications."
        )
    if a.live and a.platform == "url":
        raise SystemExit(
            "The URL workflow is review-and-submit manually; it does not support --live."
        )
    dry_run = a.dry_run or (a.platform in {"linkedin", "hirist"} and not a.live)
    p = prof.load()
    s = CFG["search"]
    keywords = a.keywords or s.get("keywords") or []
    if not keywords:
        from jobbot.platforms.google_jobs import profile_search_keywords
        keywords = profile_search_keywords(p)
    location = a.location or s.get("location", "")
    limit = a.limit or CFG["apply"].get("max_per_run", 10)
    posted = a.posted
    google_positional_keywords = []
    if a.platform == "google":
        for term in a.urls:
            if term.lower().startswith("time-"):
                if posted:
                    raise SystemExit("Specify Google posted time once, either as -t or time-<duration>")
                posted = term[5:]
            else:
                google_positional_keywords.append(term)
        if posted:
            posted = str(posted).strip().lower()
            if posted.startswith("time-"):
                posted = posted[5:]
            if posted.endswith("min"):
                posted = posted[:-3] + "m"
            if posted == "60m":
                posted = "1h"
    if posted:
        from jobbot.platforms.linkedin_public import posted_seconds
        if not posted_seconds(posted):
            raise SystemExit("--posted takes values like 30m, 1h, 6h, 24h, 3d, 1w")
        if a.platform != "google":
            CFG["search"]["posted_within"] = posted
    if a.platform == "google":
        if posted and posted not in {"1h", "24h", "1w"}:
            raise SystemExit("Google Jobs supports approximate posted-time filters: 1h/60min, 24h, or 1w")
        from jobbot.platforms import google_jobs
        query_terms = list(a.keywords or []) + google_positional_keywords
        if query_terms:
            if any(_is_http_url(term) for term in query_terms):
                raise SystemExit(
                    "A job URL is not a Google Jobs search keyword. "
                    'Use `jb build --url "https://..."` to build a resume for a posting.'
                )
            keywords = [
                part.strip()
                for term in query_terms
                for part in str(term).split(",")
                if part.strip()
            ]
        else:
            keywords = google_jobs.profile_search_keywords(p, s.get("keywords") or [])
        contact = p.get("contact") or {}
        location = a.location or s.get("location") or contact.get("location", "")
        if not keywords:
            raise SystemExit("No search roles found. Add a profile headline, experience title, or search.keywords in settings/job-search.yaml")
        console.print(f"AI: [bold]{ai.backend()}[/] | Google Jobs | limit {limit} | "
                      f"{'[cyan]DRY RUN (discovery only)[/]' if dry_run else '[bold]MANUAL APPLICATION PREP[/]'}")
        console.print(f"Search: {', '.join(keywords)} | location: {location or 'anywhere'}"
                      + (f" | posted: {posted}" if posted else ""))
        with tracker.batch_excel_updates():
            count = google_jobs.apply(p, keywords, location, limit, dry_run=dry_run, posted=posted)
        console.print(f"\n[bold green]Done: {count} Google job(s) found and tracked.[/]")
        return

    blank = [r["match"][0] for r in CFG.get("answers") or [] if str(r.get("answer", "")).strip() == ""]
    if blank and not dry_run:
        raise SystemExit(f"Fill these in settings/answers.yaml before a live run: {', '.join(blank)}")
    console.print(f"AI: [bold]{ai.backend()}[/] | limit {limit} | {'[cyan]DRY RUN[/]' if dry_run else '[bold red]LIVE[/]'}")
    from jobbot.browser import session
    with session() as (pw, ctx, page):
        if a.platform == "url":
            from jobbot.platforms import generic
            for u in a.urls:
                console.print(f"=> {generic.apply(pw, page, p, u)}")
            return
        if not keywords:
            raise SystemExit("No keywords. Pass --keywords or set search.keywords in settings/job-search.yaml")
        if a.platform == "linkedin":
            from jobbot.platforms import linkedin as plat
        else:
            from jobbot.platforms import hirist as plat
        n = plat.apply(pw, page, p, keywords, location, limit, dry_run=dry_run)
    tracker.write_run_summary(a.platform, submitted=n, dry_run=dry_run, limit=limit)
    console.print(f"\n[bold green]Done: {n} application(s) {'simulated' if dry_run else 'submitted'}.[/]")


def cmd_manual(a):
    settings = CFG["search"]
    keywords = a.keywords or settings.get("keywords") or []
    location = a.location or settings.get("location", "")
    limit = a.limit or CFG["apply"].get("max_per_run", 10)
    if a.posted:
        from jobbot.platforms.linkedin_public import posted_seconds
        if not posted_seconds(a.posted):
            raise SystemExit("--posted takes values like 30m, 1h, 6h, 24h, 3d, 1w")
        settings["posted_within"] = a.posted
    if not keywords:
        raise SystemExit("No keywords. Pass --keywords or set search.keywords in settings/job-search.yaml")
    profile_data = prof.load()
    from jobbot.platforms.linkedin import prepare_manual
    console.print(f"Preparing up to {limit} tailored resumes for offsite applications; no applications will be submitted.")
    count = prepare_manual(profile_data, keywords, location, limit)
    console.print(f"\n[bold green]Done: {count} resume(s) ready for manual application.[/]")


def cmd_prepare(a):
    jd_path = Path(a.jd).expanduser() if getattr(a, "jd", None) else None
    jd = str(getattr(a, "jd_text", "") or "").strip()
    if jd_path:
        if not jd_path.is_file():
            raise SystemExit(f"Job description file not found: {jd_path}")
        jd = jd_path.read_text(encoding="utf-8").strip()
        if not jd:
            raise SystemExit(f"Job description file is empty: {jd_path}")

    url = str(getattr(a, "url", "") or "").strip()
    if url:
        if not urlsplit(url).scheme:
            url = "https://" + url
        parsed_url = urlsplit(url)
        if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
            raise SystemExit("Job URL must be a valid http or https URL")

    page_job = {}
    title_override = str(getattr(a, "title", "") or "").strip()
    company_override = str(getattr(a, "company", "") or "").strip()
    if url and (not jd or not title_override or not company_override):
        from jobbot import jobpage
        try:
            page_job = jobpage.extract(url)
        except Exception as exc:
            if not jd:
                raise SystemExit(f"Could not read the job page: {exc}") from exc
            console.print(f"[yellow]Could not read job-page details; using the provided JD: {exc}[/]")
    jd = jd or page_job.get("jd", "")
    if not jd:
        raise SystemExit("No job description was available from the URL or --jd file")

    title = str(getattr(a, "title", "") or "").strip() or page_job.get("title", "")
    company = str(getattr(a, "company", "") or "").strip() or page_job.get("company", "")
    if url and not company:
        company = parsed_url.hostname or ""
        company = company.removeprefix("www.")
    profile_data = prof.load()
    with console.status("Tailoring resume and cover letter..."):
        resume, report = tailor.tailor(profile_data, jd, title, company)
        title = title or resume.get("headline") or CFG["resume"].get("target_role", "")
        letter = coverletter.write(profile_data, jd, title, company)
        name_hint = render.slug(company, title)
        resume_pdf = render.save(resume, company or title)
        cover_pdf = render.save_cover_letter(letter, name_hint)
        resume_pdf.with_suffix(".json").write_text(json.dumps({
            "job": {"title": title, "company": company, "url": url,
                    "jd_source": str(jd_path) if jd_path else "job page"},
            "resume": resume,
            "report": report,
            "cover_letter": letter,
            "cover_letter_pdf": str(cover_pdf),
        }, indent=2, ensure_ascii=False), encoding="utf-8")

    jd_source = jd_path.name if jd_path else "fetched from job page"
    note = f"Cover letter PDF: {cover_pdf}; job description: {jd_source}"
    job_id = url or "jd:" + hashlib.sha256(jd.encode("utf-8")).hexdigest()[:20]
    tracker.record("manual", job_id, title, company, url, "apply_manually",
                   report["score"], resume_pdf, note)
    report_table(report, resume_pdf)
    console.print(f"\n[green]Status:[/] Apply Manually\nResume: {resume_pdf}\nCover letter: {cover_pdf}")


def _update_jobs_csv(csv_path, delete_urls=None, status_urls=None):
    """Delete prepared rows and mark failed rows in the source Jobs CSV."""
    csv_path = Path(csv_path)
    deduplicate_jobs_csv(csv_path)
    delete_urls = {str(url).strip() for url in (delete_urls or ()) if str(url).strip()}
    status_urls = {
        str(url).strip(): status
        for url, status in (status_urls or {}).items()
        if str(url).strip()
    }
    with csv_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        fieldnames = [str(header).strip() for header in (reader.fieldnames or []) if header is not None]
        if not fieldnames:
            raise SystemExit(f"Jobs CSV has no header row: {csv_path}")

        status_header = next((
            header for header in fieldnames
            if str(header).strip().lower() in {"status", "application status"}
        ), None)
        if status_header is None:
            status_header = "Status"
            fieldnames.append(status_header)

        link_header = next((
            header for header in fieldnames
            if str(header).strip().lower() in {"link", "job link", "job url", "linkedin job", "url"}
        ), None)
        retained = []
        for row in reader:
            row_url = str(row.get(link_header, "") or "").strip() if link_header else ""
            if row_url in delete_urls:
                continue
            if row_url in status_urls:
                row[status_header] = status_urls[row_url]
            retained.append(row)

    temp_path = csv_path.with_name(csv_path.name + ".tmp")
    with temp_path.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(retained)
    os.replace(temp_path, csv_path)


def cmd_batch_csv(a):
    csv_path = Path(a.csv).expanduser()
    if not csv_path.is_absolute():
        csv_path = (Path(__file__).resolve().parent / csv_path).resolve()
    if not csv_path.is_file():
        data_dir = csv_path.parent
        if data_dir.is_dir():
            csv_path = next((
                candidate for candidate in data_dir.iterdir()
                if candidate.is_file() and candidate.suffix.lower() == ".csv"
                and candidate.stem.casefold() in {"jobs", "job"}
            ), csv_path)
    if not csv_path.is_file():
        raise SystemExit(f"Jobs CSV not found: {csv_path}")
    deduplicate_jobs_csv(csv_path)

    profile_data = prof.load()
    rows = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if not reader.fieldnames:
            raise SystemExit(f"Jobs CSV has no header row: {csv_path}")
        for csv_row, row in enumerate(reader, start=2):
            normalized = {
                str(key or "").strip().lower(): str(value or "").strip()
                for key, value in row.items()
            }
            link = next((
                normalized.get(name, "")
                for name in ("job link", "job url", "linkedin job", "url", "link")
                if normalized.get(name, "")
            ), "")
            if not link:
                continue
            rows.append({
                "csv_row": csv_row,
                "url": link,
                "title": next((
                    normalized.get(name, "")
                    for name in ("job title", "title", "position", "role")
                    if normalized.get(name, "")
                ), ""),
                "company": next((
                    normalized.get(name, "")
                    for name in ("company", "employer")
                    if normalized.get(name, "")
                ), ""),
            })

    if not rows:
        raise SystemExit("No rows with a job link were found in the CSV.")

    from jobbot import jobpage
    records = []
    with tracker.batch_excel_updates():
        for index, row in enumerate(rows, start=1):
            url = row["url"]
            console.print(f"[bold cyan]Job {index}/{len(rows)}:[/] {row['title'] or url}")
            try:
                details = jobpage.extract(url)
                jd = details.get("jd", "")
                title = row["title"] or details.get("title", "")
                company = row["company"] or details.get("company", "")
            except Exception as exc:
                console.print(f"[yellow]Skipped:[/] Could not read job description: {exc}")
                _update_jobs_csv(csv_path, status_urls={url: "Error"})
                records.append({
                    "row": index, "url": url, "title": row["title"], "company": row["company"],
                    "status": "Error", "score": "", "resume": "", "cover_letter": "",
                    "job_description": "", "error": str(exc),
                })
                continue
            if not jd:
                console.print("[yellow]Skipped:[/] Job page did not provide a description.")
                _update_jobs_csv(csv_path, status_urls={url: "Error"})
                records.append({
                    "row": index, "url": url, "title": title, "company": company,
                    "status": "Error", "score": "", "resume": "", "cover_letter": "",
                    "job_description": "", "error": "No job description found",
                })
                continue

            try:
                resume, report = tailor.tailor(profile_data, jd, title, company)
                title = title or resume.get("headline") or CFG["resume"].get("target_role", "")
                letter = coverletter.write(profile_data, jd, title, company)
                name_hint = render.slug(company, title)
                resume_pdf = render.save(resume, name_hint)
                cover_pdf = render.save_cover_letter(letter, name_hint)
                resume_pdf.with_suffix(".json").write_text(json.dumps({
                    "job": {"title": title, "company": company, "url": url,
                            "description": jd, "jd_source": "Jobs.csv batch"},
                    "resume": resume,
                    "report": report,
                    "cover_letter": letter,
                    "cover_letter_pdf": str(cover_pdf),
                }, indent=2, ensure_ascii=False), encoding="utf-8")
                tracker.record(
                    "csv_batch", url, title, company, url, "apply_manually",
                    report["score"], resume_pdf,
                    f"Cover letter PDF: {cover_pdf}",
                )
                _update_jobs_csv(csv_path, delete_urls={url})
                records.append({
                    "row": index, "url": url, "title": title, "company": company,
                    "status": "Prepared", "score": report["score"],
                    "resume": str(resume_pdf), "cover_letter": str(cover_pdf),
                    "job_description": jd, "error": "",
                })
                console.print(f"[green]Prepared:[/] {resume_pdf.name} + {cover_pdf.name}")
            except Exception as exc:
                console.print(f"[yellow]Skipped:[/] Could not prepare documents: {exc}")
                _update_jobs_csv(csv_path, status_urls={url: "Error"})
                records.append({
                    "row": index, "url": url, "title": title, "company": company,
                    "status": "Error", "score": "", "resume": "", "cover_letter": "",
                    "job_description": jd, "error": str(exc),
                })

    from openpyxl import Workbook
    excel_path = OUT / "prepared_jobs.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Prepared Jobs"
    headers = [
        "Row", "Job Title", "Company", "Job Link", "Status", "ATS Score",
        "Resume PDF", "Cover Letter PDF", "Job Description", "Error",
    ]
    worksheet.append(headers)
    for record in records:
        worksheet.append([
            record["row"], record["title"], record["company"], record["url"],
            record["status"], record["score"], record["resume"], record["cover_letter"],
            record["job_description"], record["error"],
        ])
    for column, width in {
        "A": 8, "B": 28, "C": 24, "D": 55, "E": 14, "F": 12,
        "G": 55, "H": 55, "I": 80, "J": 40,
    }.items():
        worksheet.column_dimensions[column].width = width
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions
    workbook.save(excel_path)

    prepared = sum(record["status"] == "Prepared" for record in records)
    console.print(
        f"\n[bold green]Batch complete:[/] {prepared}/{len(rows)} job(s) prepared.\n"
        f"Excel details: {excel_path}"
    )


def cmd_history(a):
    if getattr(a, "refresh", False):
        path = tracker.export_excel()
        console.print(f"[green]Updated Excel history:[/] {path}")
    t = Table("When", "Site", "Status", "ATS", "Fit", "Title", "Company", "Link")
    for at, plat, status, score, fit, title, company, url in tracker.rows(a.n, a.status):
        t.add_row(at.replace("T", " ")[:16], plat, status, str(score or ""), str(fit or ""),
                  (title or "")[:40], (company or "")[:22], url or "")
    console.print(t)


def cmd_clean(a):
    import shutil
    from jobbot.config import BROWSER_DIR, DATA
    targets = [(OUT, "generated resumes (output/)", True),
               (DATA / "debug", "debug screenshots", True),
               (DATA / "answers_cache.json", "cached form answers", True),
               (DATA / "jobs.db", "application history + stats", a.all or a.history),
               (DATA / "applications.xlsm", "Excel application history", a.all or a.history),
               (DATA / "applications_updated.xlsm", "updated Excel application history", a.all or a.history),
               (DATA / "applications_formatted.xlsm", "formatted Excel application history", a.all or a.history),
               (DATA / "applications.xlsx", "legacy Excel application history", a.all or a.history),
               (DATA / "applications_updated.xlsx", "legacy updated Excel application history", a.all or a.history),
               (DATA / "applications.csv", "legacy CSV history", a.all or a.history),
               (PROFILE_PATH, "imported profile", a.all),
               (LEGACY_PROFILE_PATH, "legacy imported profile", a.all),
               (BROWSER_DIR, "saved browser login", a.all or a.logout)]
    chosen = [(p, label) for p, label, on in targets if on and p.exists()]
    if not chosen:
        return console.print("Nothing to clean.")
    for p, label in chosen:
        console.print(f"  - {label}: {p}")
    if not a.yes and Prompt.ask("Delete these?", choices=["y", "n"], default="n") != "y":
        return console.print("Cancelled.")
    for p, _ in chosen:
        if p.is_dir():
            shutil.rmtree(p)
        else:
            p.unlink()
    OUT.mkdir(exist_ok=True)
    console.print("[green]Cleaned.[/]")


def cmd_stats(a):
    s = tracker.stats()
    console.print(f"\n[bold green]Applied total: {s['total_applied']}[/]   today: [bold]{s['applied_today']}[/]   "
                  f"avg ATS score of applied: [bold]{s['avg_score'] or '-'}[/]")
    if s["by_platform"]:
        console.print("By site: " + ", ".join(f"{k} {v}" for k, v in s["by_platform"].items()))
    t = Table("Status", "Jobs", title="All jobs seen")
    for k, v in sorted(s["by_status"].items(), key=lambda x: -x[1]):
        t.add_row(k, str(v))
    console.print(t)
    if s["per_day"]:
        d = Table("Day", "Applied", title="Last 14 days")
        for day, n in s["per_day"]:
            d.add_row(day, "█" * min(n, 40) + f" {n}")
        console.print(d)
    console.print(f"[dim]Macro-enabled application workbook: {tracker.DATA / 'applications.xlsm'}[/]")


def menu():
    console.print("[bold]jobbot[/]  your resume + auto-apply assistant\n")
    has_profile = PROFILE_PATH.exists()
    opts = [
        ("1", "Import LinkedIn profile PDF", "init"),
        ("2", "Build master resume (no JD)", "build"),
        ("3", "Tailor resume for a job description", "tailor"),
        ("4", "Score an existing resume against a JD", "score"),
        ("5", "Use my Chrome logins / log in to a site", "login"),
        ("6", "Auto-apply on LinkedIn (Easy Apply)", "linkedin"),
        ("7", "Auto-apply on Hirist (beta)", "hirist"),
        ("8", "Pre-fill an application on any URL", "url"),
        ("9", "Application history + stats", "history"),
        ("10", "Clean old resumes / data", "clean"),
        ("11", "Prepare resumes for offsite LinkedIn jobs", "manual"),
    ]
    for k, label, _ in opts:
        console.print(f"  [bold cyan]{k}[/]  {label}")
    if not has_profile:
        console.print("\n[yellow]Start with 1.[/]")
    choice = Prompt.ask("\nChoose", choices=[o[0] for o in opts])
    action = dict((o[0], o[2]) for o in opts)[choice]
    argv = {
        "init": lambda: ["init", Prompt.ask("Path to LinkedIn profile PDF").strip().strip("'\"")],
        "build": lambda: ["build"] + (["--role", r] if (r := Prompt.ask("Target role", default="")) else []),
        "tailor": lambda: ["tailor"] + (["--url", u] if (u := Prompt.ask("Job URL (blank to paste JD)", default="")) else []),
        "score": lambda: ["score", Prompt.ask("Resume path (.pdf/.txt)").strip().strip("'\"")],
        "login": lambda: (["use-chrome"] if Prompt.ask("Copy logins from your Chrome?", choices=["y", "n"], default="y") == "y"
                          else ["login", Prompt.ask("Site", choices=["linkedin", "hirist", "naukri"], default="linkedin")]),
        "linkedin": lambda: ["apply", "linkedin"] + (["--dry-run"] if Prompt.ask("Dry run first?", choices=["y", "n"], default="y") == "y" else ["--live"]),
        "hirist": lambda: ["apply", "hirist"] + (["--dry-run"] if Prompt.ask("Dry run first?", choices=["y", "n"], default="y") == "y" else ["--live"]),
        "url": lambda: ["apply", "url", Prompt.ask("Job/application URL")],
        "manual": lambda: ["manual", "linkedin"],
        "history": lambda: ["stats"],
        "clean": lambda: ["clean"] + (["--history"] if Prompt.ask("Also delete application history?",
                                                                   choices=["y", "n"], default="n") == "y" else []),
    }[action]()
    main(argv)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="jb", description="LinkedIn profile -> tailored ATS resume -> auto apply")
    sub = ap.add_subparsers(dest="cmd")

    s = sub.add_parser("init", help="import LinkedIn profile PDF (+ optional old resume PDFs)")
    s.add_argument("pdf", nargs="+")
    s.set_defaults(fn=cmd_init)

    s = sub.add_parser("complete", help="fill in details missing from the LinkedIn PDF (CTC, projects...)")
    s.set_defaults(fn=cmd_complete)

    s = sub.add_parser("build", help="build a master resume or tailor one from a job URL")
    s.add_argument("--role", default="")
    s.add_argument("--url", help="job posting URL; tailor a resume to its description")
    s.add_argument("--jd", help="optional text file with the job description")
    s.add_argument("--jd-text", help=argparse.SUPPRESS)
    s.add_argument("--title", default="", help="job title (defaults to the extracted title)")
    s.add_argument("--company", default="", help="company name (defaults to the extracted company)")
    s.set_defaults(fn=cmd_build)

    s = sub.add_parser("tailor", help="tailor resume to one job (JD file, stdin, or URL)")
    s.add_argument("--jd", help="text file with the job description")
    s.add_argument("--url", help="job posting URL (read in the browser)")
    s.add_argument("--title", default="")
    s.add_argument("--company", default="")
    s.set_defaults(fn=cmd_tailor)

    s = sub.add_parser("score", help="ATS-score any resume (pdf/txt) against a JD")
    s.add_argument("resume")
    s.add_argument("--jd", help="text file with the job description (else paste)")
    s.set_defaults(fn=cmd_score)

    s = sub.add_parser("use-chrome", help="copy your real Chrome profile (with logins) into the bot")
    s.add_argument("--profile", help='Chrome profile folder, e.g. "Default" (your main profile)')
    s.set_defaults(fn=cmd_use_chrome)

    s = sub.add_parser("login", help="log in once to linkedin / hirist / naukri / <url>")
    s.add_argument("site")
    s.set_defaults(fn=cmd_login)

    s = sub.add_parser("apply", help="apply: linkedin | hirist | google | url <URL...>")
    s.add_argument("platform", choices=["linkedin", "hirist", "google", "url"])
    s.add_argument("urls", nargs="*", help="for `apply url`")
    s.add_argument("--url", default="", help="prepare from one job URL")
    s.add_argument("--jd", default="", help="optional job-description text file")
    s.add_argument("--title", default="", help="job title")
    s.add_argument("--company", default="", help="company name")
    s.add_argument("-k", "--keywords", nargs="+", help='e.g. -k "Python Developer" "Backend Engineer"')
    s.add_argument("-l", "--location")
    s.add_argument("-n", "--limit", type=int)
    s.add_argument("-t", "--posted", help="only jobs posted within: 30m, 1h, 6h, 24h, 3d, 1w (default: config)")
    run_mode = s.add_mutually_exclusive_group()
    run_mode.add_argument(
        "--dry-run",
        action="store_true",
        help="skip live submissions; for Google, list jobs without generating documents",
    )
    run_mode.add_argument("--live", action="store_true", help="allow live LinkedIn/Hirist applications")
    s.set_defaults(fn=cmd_apply)

    s = sub.add_parser("manual", help="prepare tailored resumes for LinkedIn company-site applications")
    s.add_argument("platform", choices=["linkedin"])
    s.add_argument("-k", "--keywords", nargs="+", help='e.g. -k "Java Developer" "Backend Engineer"')
    s.add_argument("-l", "--location")
    s.add_argument("-n", "--limit", type=int, help="maximum number of resumes to generate")
    s.add_argument("-t", "--posted", help="only jobs posted within: 30m, 1h, 6h, 24h, 3d, 1w (default: config)")
    s.set_defaults(fn=cmd_manual)

    s = sub.add_parser("prepare", help="generate a tailored resume and cover letter for a manual application")
    s.add_argument("--jd", help="optional text file with the job description (otherwise fetched from URL)")
    s.add_argument("--jd-text", help=argparse.SUPPRESS)
    s.add_argument("--url", default="", help="optional job posting URL")
    s.add_argument("--title", default="", help="job title (defaults to the tailored resume headline)")
    s.add_argument("--company", default="", help="company name (defaults to the URL hostname)")
    s.set_defaults(fn=cmd_prepare)

    s = sub.add_parser("batch-csv", help="prepare resumes and cover letters from data/Jobs.csv")
    s.add_argument("--csv", default=str(Path("data") / "Jobs.csv"), help="CSV file containing job links")
    s.set_defaults(fn=cmd_batch_csv)

    s = sub.add_parser("history", help="show applications log (with links)")
    s.add_argument("-n", type=int, default=50)
    s.add_argument("--status", help="e.g. applied, low_fit, error")
    s.add_argument("--refresh", action="store_true", help="backfill job IDs and refresh duplicate highlighting in Excel")
    s.set_defaults(fn=cmd_history)

    s = sub.add_parser("stats", help="how many applied, today, avg score, by status")
    s.set_defaults(fn=cmd_stats)

    s = sub.add_parser("clean", help="delete generated resumes, debug files, answer cache (history kept)")
    s.add_argument("--history", action="store_true", help="also delete application history/stats")
    s.add_argument("--logout", action="store_true", help="also delete the saved browser login")
    s.add_argument("--all", action="store_true", help="everything above + imported profile (fresh start)")
    s.add_argument("-y", "--yes", action="store_true", help="don't ask for confirmation")
    s.set_defaults(fn=cmd_clean)

    a = ap.parse_args(argv)
    if not a.cmd:
        return menu()
    try:
        a.fn(a)
    except KeyboardInterrupt:
        console.print("\n[yellow]Stopped.[/]")


if __name__ == "__main__":
    main()
