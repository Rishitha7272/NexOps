import base64
import json
import os
import re
import requests
from agent.github_client import API, REPO, HEADERS, get_file
from agent.analyzer import client, MODEL

ISSUE = os.environ["ISSUE_NUMBER"]
META = re.compile(r"<!-- nexops:([A-Za-z0-9+/=]+) -->")
MAX_ATTEMPTS = 3
PAT = os.getenv("NEXOPS_PAT")
WRITE = {**HEADERS, "Authorization": f"Bearer {PAT}"} if PAT else HEADERS

FIX_PROMPT = """You are NexOps, fixing a failed CI run.
You get the diagnosis and the current content of the file to fix.
Make the SMALLEST change that fixes the root cause. Do not change anything else.
Keep the original formatting and style.
Reply ONLY with JSON:
{"content": "<the full corrected file content>", "summary": "<one short sentence>"}"""


def gh(method, path, headers=HEADERS, **kw):
    r = requests.request(method, f"{API}/repos/{REPO}/{path}", headers=headers, **kw)
    if not r.ok:
        raise RuntimeError(f"{r.status_code} on {path}: {r.text[:300]}")
    return r.json() if r.content else {}


def comment(body):
    gh("POST", f"issues/{ISSUE}/comments", json={"body": body})


def find_meta():
    texts = [gh("GET", f"issues/{ISSUE}").get("body") or ""]
    texts += [c["body"] or "" for c in reversed(gh("GET", f"issues/{ISSUE}/comments"))]
    for text in texts:
        m = META.search(text)
        if m:
            return json.loads(base64.b64decode(m.group(1)))
    return None


def attempts_so_far():
    comments = gh("GET", f"issues/{ISSUE}/comments", params={"per_page": 100})
    return sum(1 for c in comments if (c["body"] or "").startswith("🔧 On it!"))


def generate_fix(report, path, original):
    resp = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": FIX_PROMPT},
            {"role": "user", "content": f"Diagnosis:\n{json.dumps(report, indent=2)}\n\nFile `{path}`:\n```\n{original}\n```"},
        ],
    )
    return json.loads(resp.choices[0].message.content)


def validate(path, original, new):
    if not new or new.strip() == original.strip():
        return "The fix made no change."
    if path.endswith(".py"):
        try:
            compile(new, path, "exec")
        except SyntaxError as e:
            return f"The generated fix has a syntax error ({e})."
    return None


def open_pr(meta, path, new, summary, attempt):
    base = meta["branch"]
    branch = f"nexops/fix-issue-{ISSUE}-{attempt}"
    base_sha = gh("GET", f"git/ref/heads/{base}")["object"]["sha"]
    gh("POST", "git/refs", WRITE, json={"ref": f"refs/heads/{branch}", "sha": base_sha})

    file_sha = gh("GET", f"contents/{path}", params={"ref": branch})["sha"]
    gh("PUT", f"contents/{path}", WRITE, json={
        "message": f"NexOps: {summary}",
        "content": base64.b64encode(new.encode()).decode(),
        "sha": file_sha,
        "branch": branch,
    })

    pr = gh("POST", "pulls", WRITE, json={
        "title": f"🤖 NexOps fix: {summary}",
        "head": branch,
        "base": base,
        "body": (
            f"Closes #{ISSUE}\n\n"
            f"**Root cause:** {meta['report'].get('root_cause')}\n\n"
            f"**Change:** {summary}\n\n"
            "_CI will run on this PR. Review the diff before merging._"
        ),
    })
    return pr["html_url"]


def main():
    print("Using personal token:", bool(PAT))
    meta = find_meta()
    if not meta:
        comment("⚠️ NexOps couldn't find a diagnosis here, so there's nothing to fix.")
        return

    report = meta["report"]
    if report.get("confidence") == "low":
        comment("⚠️ Confidence is low, so NexOps won't auto-fix this. Please fix it manually.")
        return

    attempt = attempts_so_far() + 1
    if attempt > MAX_ATTEMPTS:
        comment(f"⛔ NexOps already tried {MAX_ATTEMPTS} fixes here. Please take over manually.")
        return

    path = (report.get("file") or "").strip("`")
    if not path:
        comment("⚠️ The diagnosis doesn't name a file to fix.")
        return

    comment(f"🔧 On it! Attempt {attempt}/{MAX_ATTEMPTS}: preparing a fix for `{path}`...")

    original = get_file(path, meta["branch"])
    if len(original) > 8000:
        comment("⚠️ That file is too large for an auto-fix. Please fix it manually.")
        return

    fix = generate_fix(report, path, original)
    problem = validate(path, original, fix.get("content", ""))
    if problem:
        comment(f"⚠️ {problem} NexOps won't open a PR.")
        return

    url = open_pr(meta, path, fix["content"], fix.get("summary", "apply fix"), attempt)
    comment(f"✅ Opened a pull request: {url}\n\nCI is now testing the fix. Merge it if it looks good.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        comment(f"❌ NexOps hit an error while fixing: `{e}`")
        raise