import os
import requests
# pyrefly: ignore[missing-import]
from dotenv import load_dotenv
from agent.log_parser import extract_errors

load_dotenv()

TOKEN = os.environ["GITHUB_TOKEN"]
REPO = os.environ["GITHUB_REPO"]
API = "https://api.github.com"
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
}


def get_latest_failed_run():
    r = requests.get(
        f"{API}/repos/{REPO}/actions/runs",
        headers=HEADERS,
        params={"status": "failure", "per_page": 1},
    )
    r.raise_for_status()
    runs = r.json()["workflow_runs"]
    return runs[0] if runs else None


def get_failed_job_logs(run_id):
    r = requests.get(f"{API}/repos/{REPO}/actions/runs/{run_id}/jobs", headers=HEADERS)
    r.raise_for_status()
    logs = {}
    for job in r.json()["jobs"]:
        if job["conclusion"] == "failure":
            lr = requests.get(f"{API}/repos/{REPO}/actions/jobs/{job['id']}/logs", headers=HEADERS)
            lr.raise_for_status()
            logs[job["name"]] = lr.text
    return logs

def post_comment(run, body):
    prs = run.get("pull_requests") or []
    if prs:
        url = f"{API}/repos/{REPO}/issues/{prs[0]['number']}/comments"
    else:
        url = f"{API}/repos/{REPO}/commits/{run['head_sha']}/comments"
    r = requests.post(url, headers=HEADERS, json={"body": body})
    r.raise_for_status()
    return r.json()["html_url"]

def get_run(run_id):
    r = requests.get(f"{API}/repos/{REPO}/actions/runs/{run_id}", headers=HEADERS)
    r.raise_for_status()
    return r.json()

def list_files(ref):
    r = requests.get(f"{API}/repos/{REPO}/git/trees/{ref}", headers=HEADERS, params={"recursive": "1"})
    r.raise_for_status()
    return [i["path"] for i in r.json()["tree"] if i["type"] == "blob"]


def get_file(path, ref):
    r = requests.get(
        f"{API}/repos/{REPO}/contents/{path}",
        headers={**HEADERS, "Accept": "application/vnd.github.raw+json"},
        params={"ref": ref},
    )
    r.raise_for_status()
    return r.text


def get_commit_changes(sha):
    r = requests.get(f"{API}/repos/{REPO}/commits/{sha}", headers=HEADERS)
    r.raise_for_status()
    return [(f["filename"], f.get("patch", "")) for f in r.json()["files"]]

def create_issue(title, body):
    r = requests.post(
        f"{API}/repos/{REPO}/issues",
        headers=HEADERS,
        json={"title": title, "body": body, "labels": ["nexops"]},
    )
    r.raise_for_status()
    return r.json()["html_url"]

if __name__ == "__main__":
    run = get_latest_failed_run()
    if not run:
        print("No failed runs found.")
    else:
        print(f"Run #{run['run_number']} | {run['name']} | commit {run['head_sha'][:7]}")
        for name, text in get_failed_job_logs(run["id"]).items():
            print(f"\n===== {name} =====\n{extract_errors(text)}")
