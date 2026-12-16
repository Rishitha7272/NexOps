import os
import re
from agent import memory

branch = os.environ["PR_BRANCH"]
merged = os.environ.get("PR_MERGED") == "true"

m = re.match(r"nexops/fix-issue-(\d+)-\d+", branch)
if m:
    outcome = "merged" if merged else "rejected"
    memory.set_outcome(m.group(1), outcome)
    print(f"🧠 Learned: issue #{m.group(1)} → {outcome}")