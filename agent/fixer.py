import base64
import json
import os
import re
import shutil
import subprocess
import requests
from agent.github_client import API, REPO, HEADERS, get_file
from agent.analyzer import client, MODEL
from agent.log_parser import extract_errors
from agent import memory

ISSUE = os.environ["ISSUE_NUMBER"]
META = re.compile(r"<!-- nexops:([A-Za-z0-9+/=]+) -->")
MAX_ATTEMPTS = 5
VERIFY_ROUNDS = 3
PAT = os.getenv("NEXOPS_PAT")
TOKEN = PAT or os.environ["GITHUB_TOKEN"]
WRITE = {**HEADERS, "Authorization": f"Bearer {TOKEN}"}
TEST_COMMAND = os.getenv("TEST_COMMAND") or "pip install -q -r requirements.txt && python -m pytest -q"
WORKDIR = "/tmp/nexops-ws"
UNTESTABLE = (".github/", "k8s/", "Dockerfile")

FIX_PROMPT = """You are NexOps, fixing a failed CI run.
You get the diagnosis and the current content of the file to fix.
Make the SMALLEST change that fixes the root cause. Do not change anything else.
Keep the original formatting and style.
If you are told a previous attempt failed, study the new test output and correct your fix.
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


# ---------- verification sandbox ----------

def clone(branch):
    shutil.rmtree(WORKDIR, ignore_errors=True)
    url = f"https://x-access-token:{TOKEN}@github.com/{REPO}.git"
    r = subprocess.run(["git", "clone", "--depth", "1", "--branch", branch, url, WORKDIR],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("git clone failed")  # never include the URL: it contains the token


def run_tests():
    try:
        r = subprocess.run(TEST_COMMAND, shell=True, cwd=WORKDIR,
                           capture_output=True, text=True, timeout=600)
        return r.returncode == 0, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return False, "Tests timed out after 10 minutes."


def apply_and_test(path, content):
    with open(os.path.join(WORKDIR, path), "w") as f:
        f.write(content)
    return run_tests()


# ---------- fix generation ----------

def generate_fix(report, path, original, feedback=None):
    user = f"Diagnosis:\n{json.dumps(report, indent=2)}\n\nFile `{path}`:\n```\n{original}\n```"
    if feedback:
        user += f"\n\n{feedback}"
    resp = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": FIX_PROMPT}, {"role": "user", "content": user}],
    )
    return json.loads(resp.choices[0].message.content)


def validate(path, original, new):
    if not new or new.strip() == original.strip():
        return "The fix made no change."
    if path.endswith(".py"):
        try:
            compile(new, path, "exec")
        except SyntaxError as e:
            return f"The fix has a syntax error ({e})."
    return None


def open_pr(meta, path, new, summary, attempt, status):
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
            f"**Verification:** {status}\n\n"
            "_Review the diff before merging._"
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

    comment(f"🔧 On it! Attempt {attempt}/{MAX_ATTEMPTS}: preparing and verifying a fix for `{path}`...")

    base = meta["branch"]
    original = get_file(path, base)
    if len(original) > 8000:
        comment("⚠️ That file is too large for an auto-fix. Please fix it manually.")
        return

    # 1. Can we reproduce the failure locally?
    testable, reason = True, ""
    if path.startswith(UNTESTABLE):
        testable, reason = False, "this file can't be tested locally"
    else:
        clone(base)
        base_ok, _ = run_tests()
        if base_ok:
            testable, reason = False, "the failure doesn't reproduce with the local test command"

    # 2. Generate → verify → revise
    feedback, last_error, fix, status = None, "", None, None
    for rnd in range(1, VERIFY_ROUNDS + 1):
        fix = generate_fix(report, path, original, feedback)
        new = fix.get("content", "")

        problem = validate(path, original, new)
        if problem:
            last_error = problem
            feedback = f"Your previous attempt was rejected: {problem}"
            continue

        if not testable:
            status = f"⚠️ Unverified: {reason}. CI on this PR will check it."
            memory.record_attempt(ISSUE, fix.get("summary", ""), "unverified")
            break

        ok, out = apply_and_test(path, new)
        if ok:
            status = f"✅ Verified: tests fail before the fix and pass after it (round {rnd}/{VERIFY_ROUNDS})."
            memory.record_attempt(ISSUE, fix.get("summary", ""), "verified")
            break

        memory.record_attempt(ISSUE, fix.get("summary", ""), "verify_failed")
        last_error = extract_errors(out, max_chars=2500)
        feedback = (
            "Your previous fix FAILED verification.\n"
            f"Test output:\n{last_error}\n\n"
            f"Your previous file:\n```\n{new}\n```"
        )
        print(f"Round {rnd} failed verification, revising...")

    if not status:
        comment(
            f"❌ NexOps couldn't produce a fix that passes the tests after {VERIFY_ROUNDS} rounds, "
            f"so no PR was opened.\n\n**Last error:**\n```\n{last_error[:1500]}\n```\nPlease fix it manually."
        )
        return

    url = open_pr(meta, path, fix["content"], fix.get("summary", "apply fix"), attempt, status)
    comment(f"✅ Opened a pull request: {url}\n\n**Verification:** {status}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        comment(f"❌ NexOps hit an error while fixing: `{e}`")
        raise