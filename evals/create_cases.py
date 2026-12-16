import importlib
import subprocess
import sys


def load_cases():
    name = "cases_extra" if "--extra" in sys.argv else "cases"
    for a in sys.argv[1:]:
        if a.startswith("--cases="):
            name = f"cases_{a.split('=', 1)[1]}"
    return importlib.import_module(f"evals.{name}").CASES


def sh(*args):
    subprocess.run(args, check=True)


def default_branch():
    r = subprocess.run(["git", "rev-parse", "--abbrev-ref", "origin/HEAD"], capture_output=True, text=True)
    return r.stdout.strip().split("/", 1)[1] if r.returncode == 0 else "main"


base = default_branch()
for c in load_cases():
    branch = f"eval/{c['id']}"
    sh("git", "checkout", base)
    sh("git", "checkout", "-B", branch)

    with open(c["file"]) as f:
        text = f.read()
    assert c["find"] in text, f"{c['id']}: pattern not found in {c['file']}"
    with open(c["file"], "w") as f:
        f.write(text.replace(c["find"], c["replace"], 1))

    sh("git", "commit", "-am", f"update {c['file']}")
    sh("git", "push", "-f", "origin", branch)
    print(f"✅ pushed {branch}")

sh("git", "checkout", base)