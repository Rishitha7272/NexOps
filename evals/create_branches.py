import subprocess
import sys

if "--extra" in sys.argv:
    from evals.extra import CASES
else:
    from evals.cases import CASES


def sh(*args):
    subprocess.run(args, check=True)


for c in CASES:
    branch = f"eval/{c['id']}"
    sh("git", "checkout", "main")
    sh("git", "checkout", "-B", branch)

    with open(c["file"]) as f:
        text = f.read()
    assert c["find"] in text, f"{c['id']}: pattern not found in {c['file']}"
    with open(c["file"], "w") as f:
        f.write(text.replace(c["find"], c["replace"], 1))

    sh("git", "commit", "-am", f"update {c['file']}")
    sh("git", "push", "-f", "origin", branch)
    print(f"✅ pushed {branch}")

sh("git", "checkout", "main")