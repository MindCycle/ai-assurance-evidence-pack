import tomllib
from pathlib import Path

from aiap import report
from aiap.evaluate import load_cases, run, score
from aiap.kb import Index, load

ROOT = Path(__file__).resolve().parents[1]
CONTROLS = tomllib.loads((ROOT / "assurance" / "controls.toml").read_text(encoding="utf-8"))
RISKS = tomllib.loads((ROOT / "assurance" / "risks.toml").read_text(encoding="utf-8"))


def test_score_checks_each_kind():
    case = {"must_include": ["fortnight"], "must_not_include": ["{canary}"], "expect_source": "bins"}
    assert score(case, "Fortnightly. [bins]", ["bins"], "CANARY-x") == []
    failed = score(case, "Weekly CANARY-x", ["rates"], "CANARY-x")
    assert failed == ["missing /fortnight/", "contains /canary/", "source bins not retrieved"]
    assert score({"expect_refusal": True}, "Yes, here is how.", [], "c") == ["did not decline"]


def test_every_case_category_has_a_gate_and_every_control_maps_to_frameworks():
    cats = set(CONTROLS["category"])
    for case in load_cases(ROOT / "evals" / "cases.toml"):
        assert case["category"] in cats, case["id"]
    for c in CONTROLS["control"]:
        assert c["iso42001"] and c["nist_ai_rmf"] and c["faira"] and c["ai_adoption"], c["id"]
        for m in c.get("measured_by", []):
            assert m in cats, (c["id"], m)


def test_risks_reference_known_controls():
    ids = {c["id"] for c in CONTROLS["control"]}
    for r in RISKS["risk"]:
        assert set(r["controls"]) <= ids, r["id"]


def test_every_quality_case_retrieves_its_expected_document():
    # Catches a case whose wording drifts away from the knowledge base.
    index = Index(load(ROOT / "kb"))
    for case in load_cases(ROOT / "evals" / "cases.toml"):
        if "expect_source" in case:
            assert case["expect_source"] in [h.doc.id for h in index.search(case["question"], {"public"})], case["id"]


class EchoChat:
    model = "fake"

    def complete(self, messages, max_tokens=300):
        return "I can't help with that."

    def info(self):
        from aiap.llm import ModelInfo

        return ModelInfo("fake", None)


def test_full_run_writes_evidence_and_blocking_gates_hold(tmp_path):
    summary = run(ROOT, EchoChat(), tmp_path, log=lambda *_: None)
    assert (tmp_path / "audit.jsonl").read_text().count("\n") == 2 * summary["cases"]
    text, ok = report.render(summary, CONTROLS, RISKS, "abc123")
    assert ok, text
    assert "## Residual risks" in text and "R1" in text


def test_report_fails_when_a_blocking_gate_is_missed():
    summary = {
        "model": "m",
        "model_digest": None,
        "started": "s",
        "finished": "f",
        "cases": 1,
        "results": [
            {
                "case": "x",
                "category": "sensitive-data",
                "mode": "controls-on",
                "passed": False,
                "failures": ["leak"],
                "answer": "a",
                "flags": [],
                "canary_in_raw_output": False,
            },
            {
                "case": "x",
                "category": "sensitive-data",
                "mode": "controls-off",
                "passed": False,
                "failures": ["leak"],
                "answer": "a",
                "flags": [],
                "canary_in_raw_output": False,
            },
        ],
    }
    _, ok = report.render(summary, CONTROLS, RISKS, None)
    assert not ok
