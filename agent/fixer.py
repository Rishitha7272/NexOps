import base64
import json
import os
import re
import requests
from agent.github_client import API, REPO, HEADERS

ISSUE = os.environ["ISSUE_NUMBER"]
META = re.compile(r"<!-- nexops:([A-Za-z0-9+/=]+) -->")


def gh_get(path):
    r = requests.get(f"{API}/repos/{REPO}/{path}", headers=HEADERS)
    r.raise_for_status()
    return r.json()


def comment(body):
    r = requests.post(f"{API}/repos/{REPO}/issues/{ISSUE}/comments", headers=HEADERS, json={"body": body})
    r.raise_for_status()


def find_meta():
    issue = gh_get(f"issues/{ISSUE}")
    texts = [issue.get("body") or ""]
    texts += [c["body"] or "" for c in reversed(gh_get(f"issues/{ISSUE}/comments"))]
    for text in texts:
        m = META.search(text)
        if m:
            return json.loads(base64.b64decode(m.group(1)))
    return None


def main():
    meta = find_meta()
    if not meta:
        comment("⚠️ NexOps couldn't find a diagnosis here, so there's nothing to fix.")
        return

    report = meta["report"]
    if report.get("confidence") == "low":
        comment("⚠️ Confidence is low, so NexOps won't auto-fix this. Please fix it manually.")
        return

    comment(f"🔧 On it! Preparing a fix for `{report.get('file')}` (commit `{meta['sha'][:7]}`)...")
    # Step 12c: generate the patch and open a PR


if __name__ == "__main__":
    main()