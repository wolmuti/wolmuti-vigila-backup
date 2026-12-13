"""Web dashboard (FastAPI + Jinja2)."""
from __future__ import annotations

import base64
import secrets
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ..config import DAY_NAMES, Job
from ..db import from_iso
from ..engine import Engine, JobView
from ..i18n import LANGUAGES, fmt_when, t
from ..models import Status

HERE = Path(__file__).parent


def create_app(engine: Engine) -> FastAPI:
    cfg = engine.config
    app = FastAPI(title="Vigila Backup", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")

    # -- optional basic auth (when the dashboard is reachable from the network)
    if cfg.web.username and cfg.web.password:
        expected = f"{cfg.web.username}:{cfg.web.password}"

        @app.middleware("http")
        async def basic_auth(request: Request, call_next):
            header = request.headers.get("authorization", "")
            ok = False
            if header.lower().startswith("basic "):
                try:
                    ok = secrets.compare_digest(base64.b64decode(header[6:]).decode(), expected)
                except Exception:  # noqa: BLE001
                    ok = False
            if not ok:
                return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="Vigila Backup"'})
            return await call_next(request)

    def lang_of(request: Request) -> str:
        lang = request.cookies.get("lang", cfg.language)
        return lang if lang in LANGUAGES else cfg.language

    def when(lang: str, dt: datetime | None) -> str:
        return fmt_when(lang, dt, cfg.timezone, engine.clock())

    def detail(lang: str, v: JobView) -> str:
        rep = v.last_report
        if v.status == Status.MISSING:
            return t(lang, "today.expected_by", when=when(lang, v.expected_by))
        if not rep:
            return t(lang, "today.no_report")
        return rep.get("summary") or rep.get("subject") or ""

    def decorate(lang: str, v: JobView) -> JobView:
        rep = v.last_report
        v.when = when(lang, from_iso(rep["received_at"])) if rep else t(lang, "today.never")
        v.detail = detail(lang, v)
        v.next = when(lang, v.next_expected) if v.next_expected else ""
        now = engine.clock()
        v.muted = t(lang, "today.muted", when=when(lang, v.muted_until)) if v.muted_until and v.muted_until > now else ""
        return v

    def render(request: Request, name: str, page: str, **ctx) -> HTMLResponse:
        lang = lang_of(request)
        return templates.TemplateResponse(request, name, {
            "lang": lang, "page": page, "_": lambda key, **kw: t(lang, key, **kw),
            "mailbox_errors": engine.db.get_meta("mailbox_errors", {}) or {},
            "unmatched_count": len(engine.db.unmatched(500)),
            **ctx,
        })

    def job_or_404(key: str) -> Job:
        job = cfg.job(key)
        if not job:
            raise HTTPException(404)
        return job

    @app.get("/", response_class=HTMLResponse)
    def today(request: Request):
        lang = lang_of(request)
        views = [decorate(lang, v) for v in engine.views()]
        problems = sorted([v for v in views if v.status.is_problem], key=lambda v: -v.status.severity)
        fine = [v for v in views if not v.status.is_problem]
        counts = {s.value: sum(1 for v in views if v.status == s) for s in Status}
        last = engine.db.get_meta("last_check")
        return render(request, "today.html", "today", problems=problems, fine=fine, counts=counts, refresh=True,
                      last_check=when(lang, from_iso(last)) if last else t(lang, "today.never"),
                      mailbox_count=len(cfg.mailboxes))

    @app.get("/jobs", response_class=HTMLResponse)
    def jobs(request: Request):
        lang = lang_of(request)
        groups: dict[str, list[JobView]] = {}
        for v in engine.views():
            groups.setdefault(v.job.client, []).append(decorate(lang, v))
        return render(request, "jobs.html", "jobs", groups=sorted(groups.items()))

    def schedule_text(lang: str, job: Job) -> str:
        s = job.schedule
        if not s:
            return t(lang, "job.no_schedule")
        if s.every_hours:
            return t(lang, "sched.every", hours=s.every_hours)
        if s.days == DAY_NAMES:
            days = t(lang, "sched.daily")
        elif s.days == DAY_NAMES[:5]:
            days = t(lang, "sched.weekdays")
        else:
            days = ", ".join(t(lang, f"days.{d}") for d in s.days)
        return f"{days} {t(lang, 'sched.by', time=s.deadline.strftime('%H:%M'), tol=s.tolerance_minutes)}"

    def match_text(job: Job) -> str:
        m = job.match
        parts = []
        if m.senders:
            parts.append(" / ".join(m.senders))
        if m.subject_contains:
            parts.append("«" + "» / «".join(m.subject_contains) + "»")
        if m.body_contains:
            parts.append("«" + "» / «".join(m.body_contains) + "»")
        if m.job_name:
            parts.append(f"job: {m.job_name}")
        if m.host:
            parts.append(f"host: {m.host}")
        if m.mailboxes:
            parts.append(", ".join(m.mailboxes))
        return " + ".join(parts)

    @app.get("/jobs/{client}/{name}", response_class=HTMLResponse)
    def job_detail(request: Request, client: str, name: str):
        lang = lang_of(request)
        job = job_or_404(f"{client}/{name}")
        v = decorate(lang, engine.view(job))
        history = [{"when": when(lang, from_iso(r["received_at"])), "status": r["status"],
                    "summary": r["summary"], "subject": r["subject"]} for r in engine.db.reports_for(job.key, 30)]
        events = [{"when": when(lang, from_iso(e["ts"])), "message": e["message"]}
                  for e in engine.db.events(20, job.key)]
        return render(request, "job.html", "jobs", v=v, last=v.last_report, history=history, events=events,
                      schedule_text=schedule_text(lang, job), match_text=match_text(job))

    @app.post("/jobs/{client}/{name}/ack")
    def ack(client: str, name: str):
        job = job_or_404(f"{client}/{name}")
        engine.ack(job.key)
        return RedirectResponse(f"/jobs/{job.key}", status_code=303)

    @app.post("/jobs/{client}/{name}/mute")
    def mute(client: str, name: str):
        job = job_or_404(f"{client}/{name}")
        engine.mute(job.key, 24)
        return RedirectResponse(f"/jobs/{job.key}", status_code=303)

    @app.post("/jobs/{client}/{name}/unmute")
    def unmute(client: str, name: str):
        job = job_or_404(f"{client}/{name}")
        engine.mute(job.key, None)
        return RedirectResponse(f"/jobs/{job.key}", status_code=303)

    @app.get("/unmatched", response_class=HTMLResponse)
    def unmatched(request: Request):
        lang = lang_of(request)
        rows = [{**dict(r), "when": when(lang, from_iso(r["received_at"]))} for r in engine.db.unmatched(200)]
        return render(request, "unmatched.html", "unmatched", rows=rows)

    @app.get("/settings", response_class=HTMLResponse)
    def settings(request: Request, message: str | None = None, ok: int = 0):
        return render(request, "settings.html", "settings", cfg=cfg, message=message, ok=bool(ok),
                      config_path=str(cfg.source or ""))

    @app.post("/settings/test")
    def settings_test(request: Request):
        lang = lang_of(request)
        errors = engine.test_notification()
        if errors:
            msg = t(lang, "settings.test_failed", error="; ".join(errors))
            return RedirectResponse(f"/settings?message={quote(msg)}", status_code=303)
        return RedirectResponse(f"/settings?ok=1&message={quote(t(lang, 'settings.test_sent'))}", status_code=303)

    @app.post("/check")
    def check():
        engine.check_now()
        return RedirectResponse("/", status_code=303)

    @app.get("/lang/{code}")
    def set_lang(code: str, next: str = "/"):
        if code not in LANGUAGES:
            raise HTTPException(404)
        target = next if next.startswith("/") and not next.startswith("//") else "/"
        resp = RedirectResponse(target, status_code=303)
        resp.set_cookie("lang", code, max_age=60 * 60 * 24 * 365, samesite="lax")
        return resp

    @app.get("/health")
    def health():
        return {"status": "ok", "last_check": engine.db.get_meta("last_check")}

    return app
