"""Command line: `vigila run`, `vigila check`, `vigila test-mailbox`, ..."""
from __future__ import annotations

import argparse
import logging
import logging.handlers
import os
import shutil
import sys
import threading
from pathlib import Path

from . import __version__


def default_config_path() -> Path:
    if os.environ.get("VIGILA_CONFIG"):
        return Path(os.environ["VIGILA_CONFIG"])
    if sys.platform == "win32":
        return Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Vigila Backup" / "config.yaml"
    return Path("config.yaml")


def resource(name: str) -> Path:
    """Files shipped next to the program (works with PyInstaller too)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / name


def setup_logging(config_path: Path, verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    log_dir = config_path.parent / "logs"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.handlers.RotatingFileHandler(
            log_dir / "vigila.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8"))
    except OSError:
        pass
    logging.basicConfig(level=level, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def _load(args):
    from .config import load_config
    from .db import Database
    from .engine import Engine
    cfg = load_config(args.config)
    return Engine(cfg, Database(cfg.database))


def cmd_run(args) -> int:
    import uvicorn

    from .web.app import create_app
    engine = _load(args)
    worker = threading.Thread(target=engine.loop, name="vigila-loop", daemon=True)
    worker.start()
    cfg = engine.config
    logging.getLogger("vigila").info("Vigila Backup %s on http://%s:%s", __version__, cfg.web.host, cfg.web.port)
    try:
        uvicorn.run(create_app(engine), host=cfg.web.host, port=cfg.web.port, log_level="warning")
    finally:
        engine.stop()
    return 0


def cmd_check(args) -> int:
    from .i18n import t
    engine = _load(args)
    errors = engine.poll_mailboxes()
    sent = engine.evaluate()
    lang = engine.config.language
    for v in sorted(engine.views(), key=lambda v: -v.status.severity):
        print(f"{t(lang, 'status.' + v.status.value):<16} {v.job.client} · {v.job.name}")
    for name, err in errors.items():
        print(f"! {name}: {err}", file=sys.stderr)
    print(f"-- {len(sent)} notifiche/notifications")
    return 1 if errors else 0


def cmd_test_mailbox(args) -> int:
    from .config import load_config
    from .mail.imap_reader import ImapError, test_connection
    cfg = load_config(args.config)
    rc = 0
    for mb in cfg.mailboxes:
        try:
            folders = test_connection(mb)
            print(f"OK   {mb.name} ({mb.username}) - {len(folders)} folders")
        except ImapError as exc:
            print(f"FAIL {mb.name}: {exc}")
            rc = 1
    return rc


def cmd_test_notify(args) -> int:
    engine = _load(args)
    errors = engine.test_notification()
    for e in errors:
        print("FAIL", e)
    if not errors:
        print("OK")
    return 1 if errors else 0


def cmd_parse(args) -> int:
    """Show what Vigila Backup understands from saved .eml files (no config needed)."""
    from .mail.message import parse_raw
    from .parsers import parse_message
    for f in args.files:
        msg = parse_raw(Path(f).read_bytes(), mailbox="file", uid=f)
        r = parse_message(msg)
        print(f"{f}\n  from: {msg.sender}\n  subject: {msg.subject}\n  software: {r.software}"
              f"\n  status: {r.status.value}\n  job: {r.job_name}\n  host: {r.host}\n  summary: {r.summary}\n")
    return 0


def cmd_init(args) -> int:
    target = Path(args.config)
    if target.exists():
        print(f"{target} already exists")
        return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(resource("config.example.yaml"), target)
    print(f"Created {target}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vigila", description="Vigila Backup - backup email monitor")
    p.add_argument("--config", "-c", default=str(default_config_path()), help="config.yaml path")
    p.add_argument("--verbose", "-v", action="store_true")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("run", help="start monitor + web dashboard (default)")
    sub.add_parser("check", help="read mailboxes once, print status, send due alerts")
    sub.add_parser("test-mailbox", help="try to log in to every mailbox")
    sub.add_parser("test-notify", help="send a test notification to every channel")
    sp = sub.add_parser("parse", help="parse .eml files and show the result")
    sp.add_argument("files", nargs="+")
    sub.add_parser("init", help="create a config.yaml from the example")
    args = p.parse_args(argv)
    cmd = args.cmd or "run"
    if cmd not in ("parse", "init"):
        setup_logging(Path(args.config), args.verbose)
    return {"run": cmd_run, "check": cmd_check, "test-mailbox": cmd_test_mailbox, "test-notify": cmd_test_notify,
            "parse": cmd_parse, "init": cmd_init}[cmd](args)


if __name__ == "__main__":
    sys.exit(main())
