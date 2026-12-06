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


if __name__ == "__main__":
    run = get_latest_failed_run()
    if not run:
        print("No failed runs found.")
    else:
        print(f"Run #{run['run_number']} | {run['name']} | commit {run['head_sha'][:7]}")
        for name, text in get_failed_job_logs(run["id"]).items():
            print(f"\n===== {name} =====\n{extract_errors(text)}")