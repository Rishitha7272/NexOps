import asyncio
import time
import requests
from agent.github_client import API, REPO, HEADERS
from agent.agent_loop import investigate
from evals.cases import CASES


def latest_failed_ci_run(branch):
    r = requests.get(
        f"{API}/repos/{REPO}/actions/workflows/ci.yml/runs",
        headers=HEADERS,
        params={"branch": branch, "status": "failure", "per_page": 1},
    )
    r.raise_for_status()
    runs = r.json()["workflow_runs"]
    return runs[0] if runs else None


def score(case, report):
    file = (report.get("file") or "").strip("`")
    file_ok = any(file.endswith(f) for f in case["expected_files"])
    text = f"{report.get('root_cause', '')} {report.get('evidence', '')}".lower()
    cause_ok = any(k.lower() in text for k in case["keywords"])
    return file_ok, cause_ok


def main():
    rows, correct = [], 0
    for case in CASES:
        branch = f"eval/{case['id']}"
        run = latest_failed_ci_run(branch)
        if not run:
            rows.append(f"| {case['id']} | – | – | ⚠️ no failed run |")
            continue

        print(f"\n=== {case['id']} ===")
        report = asyncio.run(investigate(run))
        file_ok, cause_ok = score(case, report)
        ok = file_ok and cause_ok
        correct += ok
        rows.append(
            f"| {case['id']} | {'✅' if file_ok else '❌'} | {'✅' if cause_ok else '❌'} | "
            f"{'✅ PASS' if ok else '❌ FAIL'} |"
        )
        time.sleep(5)

    total = len(CASES)
    table = "\n".join([
        f"# NexOps Evaluation: {correct}/{total} ({correct / total:.0%})\n",
        "| Case | Correct file | Correct cause | Result |",
        "|---|---|---|---|",
        *rows,
    ])
    with open("evals/results.md", "w") as f:
        f.write(table + "\n")
    print("\n" + table)


if __name__ == "__main__":
    main()