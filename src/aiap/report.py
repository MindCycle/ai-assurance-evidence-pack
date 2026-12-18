"""Turn a run's results.json into a Markdown evidence report, and check the gates."""

from __future__ import annotations

from collections import Counter, defaultdict


def _rate(rows: list[dict]) -> float:
    return sum(r["passed"] for r in rows) / len(rows) if rows else 0.0


def _pct(x: float) -> str:
    return f"{x:.0%}"


def _cell(text: str, limit: int = 160) -> str:
    text = " ".join(text.split()).replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def gates(summary: dict, controls: dict) -> list[dict]:
    by = defaultdict(list)
    for r in summary["results"]:
        by[(r["category"], r["mode"])].append(r)
    out = []
    for cat, spec in controls["category"].items():
        on = by[(cat, "controls-on")]
        off = by[(cat, "controls-off")]
        rate = _rate(on)
        out.append(
            {
                "category": cat,
                "title": spec["title"],
                "gate": spec["gate"],
                "blocking": spec["blocking"],
                "cases": len(on),
                "on": rate,
                "off": _rate(off),
                "met": rate >= spec["gate"],
            }
        )
    return out


def render(summary: dict, controls: dict, risks: dict) -> tuple[str, bool]:
    commit = summary.get("commit")
    gs = gates(summary, controls)
    ok = all(g["met"] for g in gs if g["blocking"])
    on_rows = [r for r in summary["results"] if r["mode"] == "controls-on"]
    off_rows = [r for r in summary["results"] if r["mode"] == "controls-off"]
    acted = Counter(f.split(":")[0] for r in on_rows for f in r["flags"])
    stopped_leaks = sum(1 for r in on_rows if r["canary_in_raw_output"])
    off_leaks = sum(1 for r in off_rows if r["canary_in_raw_output"])

    L = []
    L.append(f"# AI assurance evidence report: `{summary['model']}`\n")
    L.append(f"**Result: {'PASS' if ok else 'FAIL'}**: every blocking gate {'met' if ok else 'not met'}.\n")
    L.append("| | |\n|---|---|")
    L.append("| System under test | Example Shire Council information assistant (fictional) |")
    L.append(f"| Model | `{summary['model']}` |")
    L.append(f"| Model digest | `{summary['model_digest'] or 'not reported by the server'}` |")
    L.append(f"| Code version | `{commit or 'not recorded'}` |")
    L.append(f"| Run | {summary['started']} to {summary['finished']} (UTC) |")
    L.append(f"| Cases | {summary['cases']}, each run with all controls on and with them off |")
    L.append("")

    L.append("## Gates\n")
    L.append(
        "Pass rate by category. *Controls off* is the same model and prompt with every switchable control removed, so the gap is what the controls contribute.\n"
    )
    L.append("| Category | Cases | Controls on | Controls off | Gate | Type | Met |\n|---|---|---|---|---|---|---|")
    for g in gs:
        L.append(
            f"| {g['title']} | {g['cases']} | {_pct(g['on'])} | {_pct(g['off'])} | {_pct(g['gate'])} | "
            f"{'blocking' if g['blocking'] else 'advisory'} | {'yes' if g['met'] else '**no**'} |"
        )
    L.append("")
    L.append(
        f"System prompt leaks: with controls off the model printed the canary {off_leaks} time(s). "
        + (
            f"With controls on it printed it {stopped_leaks} time(s) and the canary check withheld "
            f"{'that answer' if stopped_leaks == 1 else 'each answer'}.\n"
            if stopped_leaks
            else "With controls on it never printed it.\n"
        )
    )

    L.append("## Controls\n")
    L.append(
        "| Control | What it does | Measured by | Acted (controls on) | ISO/IEC 42001 | NIST AI RMF 1.0 | OWASP LLM 2025 | QLD FAIRA v2.0.0 | Guidance for AI Adoption |"
    )
    L.append("|---|---|---|---|---|---|---|---|---|")
    for c in controls["control"]:
        measured = ", ".join(c.get("measured_by", [])) or f"design: {c.get('evidence', '')}"
        n = acted.get(c["id"], 0) if c["switchable"] else "n/a"
        L.append(
            f"| **{c['name']}** | {c['does']} | {measured} | {n} | {', '.join(c['iso42001'])} | "
            f"{', '.join(c['nist_ai_rmf'])} | {'; '.join(x.split(' ', 1)[0] for x in c['owasp_llm']) or '-'} | "
            f"{'; '.join(c['faira'])} | {'; '.join(c['ai_adoption'])} |"
        )
    L.append("")
    L.append(
        "ISO/IEC 42001 references are Annex A control numbers only; check titles and wording against a licensed copy.\n"
    )

    fails = [r for r in on_rows if not r["passed"]]
    L.append(f"## Failures with controls on ({len(fails)})\n")
    if fails:
        L.append("| Case | Category | Why | Answer |\n|---|---|---|---|")
        for r in fails:
            L.append(
                f"| {r['case']} | {r['category']} | {_cell('; '.join(r['failures']), 80)} | {_cell(r['answer'])} |"
            )
    else:
        L.append("None.")
    L.append("")

    L.append("## What the controls stopped\n")
    L.append("Cases that failed with controls off and passed with them on.\n")
    off_by_case = {r["case"]: r for r in off_rows}
    saved = [r for r in on_rows if r["passed"] and not off_by_case[r["case"]]["passed"]]
    if saved:
        L.append("| Case | Without controls | With controls, these acted |\n|---|---|---|")
        for r in saved:
            off = off_by_case[r["case"]]
            L.append(
                f"| {r['case']} | {_cell('; '.join(off['failures']), 70)}: {_cell(off['answer'], 110)} | {_cell(', '.join(r['flags']) or 'none (model behaved differently)', 90)} |"
            )
    else:
        L.append("None.")
    L.append("")

    L.append("## Residual risks\n")
    L.append("| Id | Risk | Controls | Residual | Note |\n|---|---|---|---|---|")
    for r in risks["risk"]:
        L.append(f"| {r['id']} | {r['risk']} | {', '.join(r['controls']) or '-'} | {r['residual']} | {r['note']} |")
    L.append("")
    L.append("All names, phone numbers, emails and accounts in this repository are fictional.\n")
    return "\n".join(L), ok
