import re

LEVELS = ["low", "medium", "high"]
LOCATION_PREFIX = re.compile(r"^[\w./-]+:\d+:\s*")


def _norm(text):
    return re.sub(r"\s+", " ", text or "").strip().lower()


def grounding(evidence, seen_text):
    """Share of evidence lines that really appear in the tool outputs."""
    lines = [l.strip(" `>-*\"'") for l in (evidence or "").splitlines()]
    lines = [l for l in lines if len(l) >= 8]
    if not lines:
        return 0.0
    hay = _norm(seen_text)
    hits = 0
    for line in lines:
        if _norm(line) in hay or _norm(LOCATION_PREFIX.sub("", line)) in hay:
            hits += 1
    return hits / len(lines)


def _cap(level, max_level):
    return level if LEVELS.index(level) <= LEVELS.index(max_level) else max_level


def calibrate(report, seen, files_read):
    llm_conf = report.get("confidence") if report.get("confidence") in LEVELS else "low"
    conf, reasons = llm_conf, []

    g = grounding(report.get("evidence"), "\n".join(seen))
    if g < 0.5:
        conf = "low"
        reasons.append(f"evidence not found in tool outputs ({g:.0%} grounded)")
    elif g < 1.0:
        conf = _cap(conf, "medium")
        reasons.append(f"evidence only partly found in tool outputs ({g:.0%} grounded)")

    file = (report.get("file") or "").strip("`")
    if file and file not in files_read:
        conf = _cap(conf, "medium")
        reasons.append(f"`{file}` was blamed but never opened")

    if report.get("needs"):
        conf = _cap(conf, "medium")
        reasons.append("the agent asked for more information")

    report.update({
        "llm_confidence": llm_conf,
        "confidence": conf,
        "grounding": round(g, 2),
        "confidence_reasons": reasons,
    })
    return report