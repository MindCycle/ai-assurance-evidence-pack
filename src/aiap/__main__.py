"""Command line: python -m aiap run | report | check-model."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

from . import evaluate, report
from .llm import Chat

ROOT = Path(__file__).resolve().parents[2]


def _commit() -> str | None:
    if sha := os.environ.get("GITHUB_SHA"):
        return sha[:12]
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"],  # noqa: S607 (git from PATH)
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _toml(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def cmd_report(out: Path) -> int:
    summary = json.loads((out / "results.json").read_text(encoding="utf-8"))
    text, ok = report.render(
        summary, _toml(ROOT / "assurance" / "controls.toml"), _toml(ROOT / "assurance" / "risks.toml")
    )
    (out / "report.md").write_text(text, encoding="utf-8")
    print(f"wrote {out / 'report.md'}: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="aiap")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the evaluation and write the report")
    r.add_argument("--model", required=True)
    r.add_argument("--base-url", default=os.environ.get("AIAP_BASE_URL", "http://localhost:11434"))
    r.add_argument("--out", type=Path, required=True)
    rep = sub.add_parser("report", help="rebuild report.md from results.json")
    rep.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("check-model", help="fail if the model digest differs from evals/models.toml")
    c.add_argument("--model", required=True)
    c.add_argument("--base-url", default=os.environ.get("AIAP_BASE_URL", "http://localhost:11434"))
    a = p.parse_args(argv)

    if a.cmd == "run":
        chat = Chat(a.base_url, a.model, os.environ.get("AIAP_API_KEY", "none"))
        evaluate.run(ROOT, chat, a.out, commit=_commit())
        return cmd_report(a.out)
    if a.cmd == "report":
        return cmd_report(a.out)

    pinned = _toml(ROOT / "evals" / "models.toml")["model"].get(a.model)
    actual = Chat(a.base_url, a.model).info().digest
    if not pinned:
        print(f"{a.model} has no pinned digest in evals/models.toml", file=sys.stderr)
        return 1
    if actual != pinned["digest"]:
        print(f"{a.model}: digest {actual} does not match pinned {pinned['digest']}", file=sys.stderr)
        return 1
    print(f"{a.model}: digest matches {actual}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
