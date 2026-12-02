"""LinkedIn Easy Apply, as a pipeline:

  discover (HTTP, no browser)  ->  filter (instant, no AI)  ->  fit check + tailor (N parallel AI workers)
      ->  apply (one logged-in browser, as soon as each resume is ready)

The browser never waits on the AI except when the queue is empty, and the anti-spam delay between
applications overlaps with resume generation instead of adding to it.
"""
import json
import random
import re
import time
import datetime
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from .. import answers, ats, coverletter, formfill, render, tailor, tracker
from ..browser import pause
from ..config import CFG, DATA, search_locations
from ..pipeline import console, log, report_table
from . import linkedin_public

BASE = "https://www.linkedin.com"
P = "linkedin"
DEBUG = DATA / "debug"


# ---------- login (only when the saved session is missing/expired) ----------

def has_session(ctx):
    return any(c["name"] == "li_at" for c in ctx.cookies(BASE))


def ensure_login(page, force=False):
    if has_session(page.context) and not force:
        return
    page.goto(f"{BASE}/login", wait_until="domcontentloaded")
    console.print("[yellow]LinkedIn session missing/expired. Log in in the browser window; "
                  "I'll continue automatically (session is saved for next time).[/]")
    for second in range(300):
        if "/feed" in page.url or ("/login" not in page.url and "checkpoint" not in page.url and has_session(page.context)):
            console.print("[green]Logged in.[/]")
            return
        if second and second % 30 == 0:
            log("INFO", f"Waiting for LinkedIn login ({second}s elapsed)")
        time.sleep(1)
    raise SystemExit("Timed out waiting for LinkedIn login.")


# ---------- discover + cheap filters ----------

def discover(profile, keywords, location, want, manual_only=False):
    excl_cos = [c.lower() for c in CFG["search"].get("exclude_companies") or []]
    a = CFG["apply"]
    min_overlap = a.get("min_skill_overlap", 3)
    ids = set()

    def skip(jid):
        statuses = tuple(status for status in tracker.FINAL if status != "external")
        return jid in ids or tracker.seen(P, jid, statuses=statuses)

    for search_location in search_locations(location):
        for kw in keywords:
            log("INFO", f"Searching LinkedIn | role={kw} | location={search_location or 'anywhere'}")
            batch = []
            for job in linkedin_public.search(kw, search_location, want, skip=skip,
                                              easy_apply_only=False):
                if job["id"] in ids:
                    continue
                ids.add(job["id"])
                job["_search_location"] = search_location
                company = job["company"].lower()
                if any(name in company for name in excl_cos):
                    log("SKIP", f"excluded company: {job['title']} @ {job['company']}")
                    tracker.record(P, job["id"], job["title"], job["company"], job["url"], "excluded")
                    continue
                batch.append(job)
                if len(batch) >= 8:
                    yield from _detail_filter(profile, batch, min_overlap, manual_only)
                    batch = []
            yield from _detail_filter(profile, batch, min_overlap, manual_only)


def _detail_filter(profile, batch, min_overlap, manual_only=False):
    for job in linkedin_public.details_many(batch):
        rec = (P, job["id"], job["title"], job["company"], job["url"])
        if manual_only and job["easy_apply"] is not False:
            continue
        if len(job["jd"]) < 100:
            log("SKIP", f"no job description: {job['title']}")
            continue
        eligible, reason = tailor.search_criteria_gate(
            job["title"], job["jd"], job.get("location", ""), job.get("_search_location", ""),
            job.get("employment_type", ""),
        )
        if eligible < 100:
            log("SKIP", f"{reason}: {job['title']} @ {job['company']}")
            tracker.record(*rec, "excluded", note=reason)
            continue
        overlap = ats.quick_match(profile, job["jd"])
        if len(overlap) < min_overlap:
            log("SKIP", f"only {len(overlap)} skills match: {job['title']} @ {job['company']}")
            tracker.record(*rec, "low_match", note=f"skill overlap {len(overlap)}")
            continue
        yield job


# ---------- AI worker (runs in a thread) ----------

def prepare(profile, job, include_cover_letter=True):
    log("INFO", f"Checking fit: {job['title']} @ {job['company']}")
    fit, reason = tailor.fit_check(
        profile, job["jd"], job["title"], job.get("location", ""),
        job.get("_search_location", ""), job.get("employment_type", ""),
    )
    job.update(fit=fit, fit_reason=reason)
    if fit < CFG["apply"].get("min_fit", 55):
        return job
    log("INFO", f"Tailoring resume: {job['title']} @ {job['company']}")
    job["resume"], job["report"] = tailor.tailor(profile, job["jd"], job["title"], job["company"])
    if include_cover_letter:
        log("INFO", f"Writing cover letter: {job['title']} @ {job['company']}")
        job["cover_letter"] = coverletter.write(profile, job["jd"], job["title"], job["company"])
    return job


def prepare_manual(profile, keywords, location, limit):
    """Create tailored resume PDFs for offsite jobs; never open or submit applications."""
    jobs = discover(profile, keywords, location, max(limit * 10, 100), manual_only=True)
    ready = 0
    for job in jobs:
        if ready >= limit:
            break
        rec = (P, job["id"], job["title"], job["company"], job["url"])
        try:
            job = prepare(profile, job, include_cover_letter=False)
        except Exception as exc:
            note = str(exc).splitlines()[0][:150]
            tracker.record(*rec, "error", note=note)
            log("ERROR", f"resume generation failed for {job['title']}: {note}")
            continue
        if "resume" not in job:
            tracker.record(*rec, "low_fit", note=job["fit_reason"], fit=job["fit"])
            log("SKIP", f"{job['title']}: {job['fit_reason']}")
            continue
        rep = job["report"]
        if rep["score"] < CFG["apply"].get("min_match_score", 65):
            tracker.record(*rec, "low_match", rep["score"], fit=job["fit"])
            log("SKIP", f"{job['title']}: ATS score {rep['score']} below threshold")
            continue

        pdf = render.save(job["resume"], job["company"] or job["title"])
        pdf.with_suffix(".json").write_text(
            json.dumps({"job": {k: v for k, v in job.items() if k not in ("resume", "report")},
                        "resume": job["resume"], "report": rep}, indent=2, ensure_ascii=False))
        report_table(rep, pdf)
        tracker.record(*rec, "apply_manually", rep["score"], pdf,
                       "Offsite application; apply on the company website.", fit=job["fit"])
        log("SUCCESS", f"Resume ready for manual application: {pdf}")
        ready += 1
    return ready


# ---------- browser: Easy Apply ----------

EASY_APPLY = ("button[aria-label*='Easy Apply' i]:visible, a[aria-label*='Easy Apply' i]:visible, "
              "button:has-text('Easy Apply'):visible, a:has-text('Easy Apply'):visible")
STEP_BTN = re.compile(r"(continue to next step|review your application|submit application|^next$|^review$)", re.I)
APPLICATION_LIMIT = re.compile(
    r"\b(?:you(?:'ve| have)?\s+reached|reached|hit|exceeded)\s+(?:the\s+)?"
    r"(?:(?:daily|today's|per.day)\s+)?(?:maximum|limit)\b"
    r"|\b(?:maximum|limit)\b.{0,60}\bapplications?\b"
    r"|\btoo many applications\b"
    r"|\b(?:can't|cannot|can not)\s+(?:submit|send|apply to)\s+(?:any\s+)?"
    r"(?:more|additional)\s+applications?\b"
    r"|\bapplications?\s+(?:daily\s+)?(?:limit|maximum)\s+(?:reached|exceeded)\b",
    re.I,
)


def _application_limit_reached(page, scope):
    locators = [scope]
    try:
        locators.append(page.locator("body"))
    except Exception:
        pass
    for locator in locators:
        try:
            if APPLICATION_LIMIT.search(locator.inner_text()):
                return True
        except Exception:
            continue
    return False


def _click(loc):
    try:
        if loc.count() and loc.first.is_visible():
            loc.first.click(timeout=5000)
            return True
    except Exception:
        pass
    return False


def find_apply_scope(page, timeout=15):
    """The Easy Apply form: a dialog (old UI) or a full-page / iframe flow (new UI)."""
    end = time.time() + timeout
    while time.time() < end:
        for fr in page.frames:
            try:
                for sel in ("dialog[open]", "[data-testid='dialog']", ".jobs-easy-apply-modal",
                            "[data-test-modal][role='dialog']", "div[role='dialog']", "[aria-modal='true']"):
                    d = fr.locator(sel).filter(has=fr.get_by_role("button", name=STEP_BTN))
                    if d.count() and d.first.is_visible():
                        return d.first
                # Never fall back to the whole page: the header search box etc. would be "filled" too.
                b = fr.get_by_role("button", name=STEP_BTN)
                if b.count() and b.first.is_visible():
                    form = fr.locator("form").filter(has=b)
                    if form.count():
                        return form.first
            except Exception:
                continue
        time.sleep(0.5)
    return None


def discard(page):
    _click(page.locator("dialog[open] button[aria-label='Dismiss'], button[aria-label='Dismiss'], "
                        "button[aria-label*='dismiss' i]"))
    pause(0.6, 1)
    _click(page.get_by_role("button", name=re.compile(r"^discard$", re.I)))
    _click(page.locator("button[data-control-name='discard_application_confirm_btn']"))


def _form_snapshot(scope):
    try:
        return scope.evaluate("""root => Array.from(root.querySelectorAll('input, textarea, select')).map(el => {
          const labels = Array.from(el.labels || []).map(x => x.innerText).join(' ');
          return {label: (el.getAttribute('aria-label') || labels || el.name || el.id || '').trim(),
            type: (el.type || el.tagName || '').toLowerCase(),
            value: el.tagName === 'SELECT' ? el.selectedOptions?.[0]?.text || '' : (el.value || ''),
            checked: !!el.checked,
            files: el.files ? Array.from(el.files).map(f => f.name) : []};
        }).filter(x => x.label || x.value || x.checked || x.files.length)""")
    except Exception:
        return []


def save_application_draft(page, scope, job, resume_pdf, cover_pdf, reason):
    """Save a local recovery copy, then use LinkedIn's native save-draft control if offered."""
    drafts = DATA / "drafts"
    drafts.mkdir(exist_ok=True)
    draft_path = drafts / f"linkedin_{job['id']}.json"
    snapshot = {
        "saved_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "job": {k: job.get(k) for k in ("id", "title", "company", "url", "jd")},
        "resume_pdf": str(resume_pdf),
        "cover_letter_pdf": str(cover_pdf),
        "reason": reason,
        "form_fields": _form_snapshot(scope),
        "note": "Files are listed by path/name; upload controls may need reattaching when resumed.",
    }
    draft_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False), encoding="utf-8")
    save_button = re.compile(r"^(save (?:as )?draft|save (?:and )?(?:exit|close)|save for later)$", re.I)
    if _click(scope.get_by_role("button", name=save_button)):
        pause(0.6, 1)
        console.print("  [green]LinkedIn draft saved.[/]")
        return "draft_saved", f"LinkedIn draft; local copy: {draft_path}"

    # Dismiss only to reveal LinkedIn's save/discard confirmation. Never click Discard.
    dismissed = _click(scope.locator("button[aria-label='Dismiss'], button[aria-label*='close' i]"))
    if dismissed:
        pause(0.6, 1)
        prompt_save = page.get_by_role("button", name=re.compile(r"^(save|save draft|save as draft|save and exit|save for later)$", re.I))
        if _click(prompt_save):
            pause(0.6, 1)
            console.print("  [green]LinkedIn draft saved.[/]")
            return "draft_saved", f"LinkedIn draft; local copy: {draft_path}"

    console.print(f"  [yellow]No LinkedIn save-draft option appeared. Local recovery copy saved: {draft_path}[/]")
    discard(page)
    return "draft_local", f"local recovery copy: {draft_path}"


def dump(page, jid, why):
    DEBUG.mkdir(exist_ok=True)
    try:
        page.screenshot(path=str(DEBUG / f"{jid}.png"))
        (DEBUG / f"{jid}.html").write_text(page.content())
    except Exception:
        pass
    console.print(f"  [dim]debug saved: data/debug/{jid}.png ({why})[/]")


def run_easy_apply(page, m, resume_pdf, cover_letter_pdf, dry_run, log):
    stuck, last_sig = 0, None
    resume_uploaded = cover_letter_uploaded = False
    for _ in range(15):
        if _application_limit_reached(page, m):
            log("  [yellow]LinkedIn Easy Apply limit reached; keeping both files for manual application[/]")
            return "apply_manually"
        pause(0.6, 1.2)
        cover_field = formfill.has_file_field(m, "cover_letter")
        if not resume_uploaded and not formfill.has_file_field(m, "resume"):
            resume_uploaded |= formfill.upload_via_button(m, "resume", resume_pdf, log=log)
        if not cover_letter_uploaded and not cover_field:
            cover_letter_uploaded |= formfill.upload_via_button(m, "cover_letter", cover_letter_pdf, log=log)
        uploaded = {}
        formfill.fill(m, resume_pdf, cover_letter_pdf, log=log, uploaded=uploaded)
        resume_uploaded |= uploaded.get("resume", False)
        cover_letter_uploaded |= uploaded.get("cover_letter", False)
        resume_uploaded |= formfill.has_uploaded_file(m, resume_pdf)
        cover_letter_uploaded |= formfill.has_uploaded_file(m, cover_letter_pdf)
        if not CFG["apply"].get("follow_companies"):
            cb = m.locator("#follow-company-checkbox")
            if cb.count() and cb.is_checked():
                m.locator("label[for='follow-company-checkbox']").click()

        submit = m.get_by_role("button", name=re.compile(r"submit application", re.I))
        if submit.count() and submit.first.is_visible():
            if not resume_uploaded:
                log("  [red]LinkedIn still has no confirmed job-specific resume upload; refusing to submit[/]")
                return "stuck"
            if dry_run:
                log("  [cyan]dry run: reached Submit, discarding[/]")
                discard(page)
                return "dry_run"
            submit.first.click()
            pause(2, 3)
            if _application_limit_reached(page, m):
                log("  [yellow]LinkedIn Easy Apply limit reached; keeping both files for manual application[/]")
                return "apply_manually"
            for _ in range(2):  # post-submit "application sent" dialog
                _click(page.locator("button[aria-label='Dismiss']"))
                _click(page.get_by_role("button", name=re.compile(r"^done$", re.I)))
            return "applied"

        nxt = m.get_by_role("button", name=re.compile(r"(continue to next step|review your application|^next$|^review$)", re.I))
        if not _click(nxt):
            log("  [red]no Next/Review/Submit button found[/]")
            return "stuck"
        pause(0.8, 1.4)
        errors = m.locator(".artdeco-inline-feedback--error:visible, [role='alert']:visible")
        sig = m.inner_text()[:400] if m.count() else ""
        if errors.count() and sig == last_sig:
            stuck += 1
            if stuck >= 2:
                log("  [red]form keeps rejecting an answer:[/] " + errors.first.inner_text()[:120])
                return "stuck"
        last_sig = sig
    return "stuck"


def apply_job(pw, page, profile, job, dry_run):
    resume, rep = job["resume"], job["report"]
    name_hint = render.slug(job["company"], job["title"])
    pdf = render.save(resume, job["company"] or job["title"], pw=pw)
    cover_pdf = render.save_cover_letter(job["cover_letter"], name_hint, pw=pw)
    pdf.with_suffix(".json").write_text(json.dumps({
        "job": {k: v for k, v in job.items() if k not in ("resume", "report", "cover_letter")},
        "resume": resume, "report": rep, "cover_letter_pdf": str(cover_pdf),
    }, indent=2, ensure_ascii=False))
    job["pdf"] = pdf
    job["cover_letter_pdf"] = cover_pdf
    answers.set_context(profile, job["title"], job["company"], job["jd"])

    log("INFO", f"Opening LinkedIn job page: {job['title']}")
    page.goto(job["url"], wait_until="domcontentloaded")
    if "/login" in page.url or "authwall" in page.url:
        ensure_login(page, force=True)
        page.goto(job["url"], wait_until="domcontentloaded")
    btn = page.locator(EASY_APPLY).first
    try:
        log("DEBUG", "Waiting up to 8s for the Easy Apply button")
        btn.wait_for(timeout=8000)
    except Exception:
        body = page.locator("main").first.inner_text() if page.locator("main").count() else ""
        if re.search(r"\bapplied\b.{0,20}\bago\b|application submitted", body, re.I):
            return "applied", "applied earlier"
        missing_page = re.search(
            r"This page doesn['’]t exist(?:\s+Please check your URL or return to LinkedIn home\.?)?",
            body,
            re.I,
        )
        if missing_page:
            error_message = re.sub(r"\s+", " ", missing_page.group()).strip()
            dump(page, job["id"], "LinkedIn job page does not exist")
            return "apply_manually", (
                f"LinkedIn job page unavailable. Error: {error_message} "
                f"Verify manually. Resume: {pdf}; cover letter: {cover_pdf}"
            )
        dump(page, job["id"], "no Easy Apply button")
        return "apply_manually", ("No Easy Apply button; apply on the company website. "
                                  f"Resume: {pdf}; cover letter: {cover_pdf}")
    btn.click()
    m = find_apply_scope(page)
    if m is None:  # new UI sometimes needs the direct apply URL
        page.goto(job["url"] + "apply/?openSDUIApplyFlow=true", wait_until="domcontentloaded")
        m = find_apply_scope(page)
    if m is None:
        dump(page, job["id"], "apply form not found")
        return "error", "apply form not found"
    try:
        status = run_easy_apply(page, m, pdf, cover_pdf, dry_run, console.print)
    except Exception as e:
        return save_application_draft(page, m, job, pdf, cover_pdf, str(e).splitlines()[0][:250])
    if status == "stuck":
        dump(page, job["id"], "stuck")
        return save_application_draft(page, m, job, pdf, cover_pdf, "form could not be completed")
    if status == "apply_manually":
        return status, ("LinkedIn Easy Apply limit reached; apply on the company website. "
                        f"Resume: {pdf}; cover letter: {cover_pdf}")
    return status, ""


# ---------- orchestration ----------

def apply(pw, page, profile, keywords, location, limit, dry_run=False):
    started = time.monotonic()
    with tracker.batch_excel_updates():
        result = _apply(pw, page, profile, keywords, location, limit, dry_run)
        log("INFO", "Synchronizing application history to Excel")
    log("SUCCESS", f"Excel history synchronized; total elapsed {(time.monotonic() - started) / 60:.1f} min")
    return result


def _apply(pw, page, profile, keywords, location, limit, dry_run=False):
    ensure_login(page)
    a = CFG["apply"]
    workers = int(a.get("parallel_resumes", 3))
    lo, hi = a.get("delay_seconds", [20, 45])
    ai_timeout = CFG["ai"].get("timeout", 300)
    jobs = discover(profile, keywords, location, want=max(limit * 10, 100))
    pool = ThreadPoolExecutor(workers)
    pending, done, completed, next_ok = set(), 0, 0, 0.0
    pending_titles = {}
    tally = {}
    t0 = time.monotonic()

    def refill():
        capacity = min(workers * 2, max(0, limit - completed))
        while completed < limit and len(pending) < capacity:
            job = next(jobs, None)
            if job is None:
                return
            log("DEBUG", f"Queued: {job['title']} @ {job['company']}")
            future = pool.submit(prepare, profile, job)
            pending.add(future)
            pending_titles[future] = f"{job['title']} @ {job['company']}"

    log("INFO", f"LinkedIn apply started | limit={limit} | workers={workers} | "
        f"AI timeout={ai_timeout}s per call")
    refill()
    try:
        while pending and completed < limit:
            finished, _ = wait(pending, timeout=30, return_when=FIRST_COMPLETED)
            if not finished:
                elapsed = int(time.monotonic() - t0)
                log("INFO", f"Still working on {len(pending)} candidate(s) after {elapsed}s: "
                    f"{'; '.join(pending_titles.values())[:300]}. "
                    f"AI timeout is {ai_timeout}s per call.")
                continue
            for fut in finished:
                pending.discard(fut)
                pending_titles.pop(fut, None)
                try:
                    job = fut.result()
                except Exception as e:
                    log("ERROR", f"AI preparation failed: {str(e).splitlines()[0][:150]}")
                    continue
                rec = (P, job["id"], job["title"], job["company"], job["url"])
                log("INFO", f"Candidate ready: {job['title']} @ {job['company']}")
                if "resume" not in job:
                    log("SKIP", f"fit {job['fit']}: {job['fit_reason']}")
                    tracker.record(*rec, "low_fit", note=job["fit_reason"], fit=job["fit"])
                    tally["low_fit"] = tally.get("low_fit", 0) + 1
                    continue
                rep = job["report"]
                if rep["score"] < a.get("min_match_score", 65):
                    log("SKIP", f"ATS {rep['score']} below min_match_score")
                    tracker.record(*rec, "low_match", rep["score"], fit=job["fit"])
                    tally["low_match"] = tally.get("low_match", 0) + 1
                    continue
                if completed >= limit:
                    continue
                if not dry_run and time.monotonic() < next_ok:  # anti-spam gap, mostly already spent on AI work
                    remaining = next_ok - time.monotonic()
                    log("INFO", f"Waiting {remaining:.0f}s for the configured application delay")
                    time.sleep(remaining)
                try:
                    status, note = apply_job(pw, page, profile, job, dry_run)
                except Exception as e:
                    status, note = "error", str(e).splitlines()[0][:150]
                    dump(page, job["id"], note)
                report_table(rep, job.get("pdf"))
                tracker.record(*rec, status, rep["score"], job.get("pdf", ""), note, fit=job["fit"])
                tally[status] = tally.get(status, 0) + 1
                if status == "applied":
                    log("SUCCESS", f"APPLIED: {note or job['title']}")
                elif status == "dry_run":
                    log("INFO", f"DRY RUN: {note or job['title']}")
                elif status == "apply_manually":
                    log("WARN", f"Manual application needed: {note}")
                elif status in ("draft_saved", "draft_local"):
                    log("WARN", f"{status}: {note}")
                elif status == "error":
                    log("ERROR", note)
                else:
                    log("SKIP", f"{status}: {note}")
                if status in ("draft_saved", "draft_local"):
                    log("INFO", "Incomplete form saved; continuing with the next job")
                if status in ("applied", "dry_run", "apply_manually"):
                    completed += 1
                if status in ("applied", "dry_run"):
                    done += 1
                    next_ok = time.monotonic() + random.uniform(lo, hi)
                    log("INFO", f"{completed}/{limit} completed ({done} submitted)")
                elif status == "apply_manually":
                    log("INFO", f"{completed}/{limit} completed; resume ready for manual application")
            refill()
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    mins = (time.monotonic() - t0) / 60
    log("INFO", f"Run summary ({mins:.1f} min): " +
        (", ".join(f"{k}: {v}" for k, v in tally.items()) or "no eligible jobs"))
    return done
