import re

TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d+Z ?")
NOISE = (
    "[command]", "##[group]", "##[endgroup]", "Post job cleanup",
    "Cleaning up orphan", "safe.directory", "Temporarily overriding HOME",
    "git version", "extraheader",
)
ERROR_WORDS = re.compile(
    r"(error|failed|traceback|exception|assert|exit code|not found|denied|cannot|unable)",
    re.IGNORECASE,
)


def clean(raw):
    lines = []
    for line in raw.splitlines():
        line = TIMESTAMP.sub("", line).rstrip()
        if line and not any(n in line for n in NOISE):
            lines.append(line)
    return lines


def extract_errors(raw, context=15, max_chars=4000):
    lines = clean(raw)
    keep = set()
    for i, line in enumerate(lines):
        if ERROR_WORDS.search(line):
            keep.update(range(max(0, i - context), min(len(lines), i + 3)))

    if not keep:
        return "\n".join(lines[-50:])[-max_chars:]

    out, prev = [], -2
    for i in sorted(keep):
        if i != prev + 1:
            out.append("...")
        out.append(lines[i])
        prev = i
    return "\n".join(out)[-max_chars:]