"""Unit tests for NexOps's pure helper logic (no network, no LLM)."""
from agent.confidence import calibrate, grounding
from agent.log_parser import clean, extract_errors

SEEN = [
    "E       assert -1 == 5\nE        +  where -1 = add(2, 3)",
    "1: def add(a, b):\n2:     return a - b",
]


def report(**overrides):
    base = {
        "root_cause": "add() subtracts instead of adding",
        "evidence": "assert -1 == 5",
        "file": "app/calculator.py",
        "confidence": "high",
        "needs": [],
    }
    base.update(overrides)
    return base


# ---------- grounding ----------

def test_grounding_full_when_evidence_is_verbatim():
    assert grounding("assert -1 == 5", "\n".join(SEEN)) == 1.0


def test_grounding_ignores_whitespace_differences():
    assert grounding("assert   -1   ==   5", "\n".join(SEEN)) == 1.0


def test_grounding_accepts_path_line_prefix():
    assert grounding("app/calculator.py:2: return a - b", "\n".join(SEEN)) == 1.0


def test_grounding_zero_for_invented_evidence():
    assert grounding("ZeroDivisionError: division by zero", "\n".join(SEEN)) == 0.0


def test_grounding_zero_for_empty_evidence():
    assert grounding("", "\n".join(SEEN)) == 0.0


# ---------- calibrate ----------

def test_calibrate_keeps_high_when_grounded_and_file_read():
    r = calibrate(report(), SEEN, {"app/calculator.py"})
    assert r["confidence"] == "high"
    assert r["confidence_reasons"] == []


def test_calibrate_drops_to_low_for_invented_evidence():
    r = calibrate(report(evidence="KeyError: 'missing'"), SEEN, {"app/calculator.py"})
    assert r["confidence"] == "low"
    assert r["llm_confidence"] == "high"


def test_calibrate_caps_medium_when_file_never_opened():
    r = calibrate(report(), SEEN, set())
    assert r["confidence"] == "medium"
    assert any("never opened" in reason for reason in r["confidence_reasons"])


def test_calibrate_caps_medium_when_agent_needs_more_info():
    r = calibrate(report(needs=["verbose logs"]), SEEN, {"app/calculator.py"})
    assert r["confidence"] == "medium"


def test_calibrate_treats_unknown_confidence_as_low():
    r = calibrate(report(confidence="very sure"), SEEN, {"app/calculator.py"})
    assert r["confidence"] == "low"


# ---------- log parser ----------

RAW_LOG = """2026-12-06T18:39:46.4099819Z ##[group]Run python -m pytest
2026-12-06T18:39:46.4100230Z     def test_add():
2026-12-06T18:39:46.4100778Z E       assert -1 == 5
2026-12-06T18:39:46.5279102Z [command]/usr/bin/git version
2026-12-06T18:39:46.6431439Z Cleaning up orphan processes"""


def test_clean_strips_timestamps_and_noise():
    lines = clean(RAW_LOG)
    assert "E       assert -1 == 5" in lines
    assert not any(line.startswith("2026-") for line in lines)
    assert not any("[command]" in line or "orphan" in line for line in lines)


def test_extract_errors_keeps_the_failure():
    assert "assert -1 == 5" in extract_errors(RAW_LOG)


def test_extract_errors_respects_max_chars():
    long_log = "\n".join(f"error number {i}" for i in range(1000))
    assert len(extract_errors(long_log, max_chars=500)) <= 500


def test_extract_errors_falls_back_to_tail_without_errors():
    quiet = "\n".join(f"step {i} ok" for i in range(100))
    out = extract_errors(quiet)
    assert "step 99 ok" in out and "step 10 ok" not in out