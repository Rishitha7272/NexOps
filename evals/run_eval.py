import asyncio
import importlib
import sys
import time
import requests
from agent.github_client import API, REPO, HEADERS
from agent.agent_loop import investigate


def load_cases():
    name = "cases_extra" if "--extra" in sys.argv else "cases"
    for a in sys.argv[1:]:
        if a.startswith("--cases="):
            name = f"cases_{a.split('=', 1)[1]}"
    return importlib.import_module(f"evals.{name}").CASES, name


CASES, SET_NAME = load_cases()
ONLY = [a for a in sys.argv[1:] if not a.startswith("--")]


def latest_failed_ci_run(branch):
    r = requests.get(f"{API}/repos/{REPO}/actions/runs", headers=HEADERS,
                     params={"branch": branch, "per_page": 20})
    r.raise_for_status()
    for run in r.json()["workflow_runs"]:
        if run["name"] == "CI" and run["conclusion"] == "failure":
            return run
    return None


def score(case, report):
    file = (report.get("file") or "").strip("`")
    file_ok = any(file.endswith(f) for f in case["expected_files"])
    text = f"{report.get('root_cause', '')} {report.get('evidence', '')}".lower()
    cause_ok = any(k.lower() in text for k in case["keywords"])
    return file_ok, cause_ok


def main():
    cases = [c for c in CASES if not ONLY or c["id"] in ONLY]
    rows, correct = [], 0

    for case in cases:
        run = latest_failed_ci_run(f"eval/{case['id']}")
        if not run:
            rows.append(f"| {case['id']} | – | – | – | ⚠️ no failed run |")
            continue

        print(f"\n=== {case['id']} ===")
        try:
            report = asyncio.run(investigate(run))
        except Exception as e:
            print(f"  ⚠️ stopped: {str(e)[:150]}")
            rows.append(f"| {case['id']} | – | – | – | ⚠️ error (rate limit?) |")
            break
        print(f"  → file: {report.get('file')}\n  → cause: {report.get('root_cause')}\n  → tool calls: {report.get('tool_calls')}")
        file_ok, cause_ok = score(case, report)
        ok = file_ok and cause_ok
        correct += ok
        rows.append(
            f"| {case['id']} | {'✅' if file_ok else '❌'} | {'✅' if cause_ok else '❌'} | "
            f"{report.get('confidence')} ({report.get('grounding', 0):.0%}) | "
            f"{'✅ PASS' if ok else '❌ FAIL'} |"
        )
        time.sleep(5)

    total = len(cases)
    table = "\n".join([
        f"# NexOps Evaluation ({SET_NAME}): {correct}/{total} ({correct / total:.0%})\n",
        "| Case | Correct file | Correct cause | Confidence (grounding) | Result |",
        "|---|---|---|---|---|",
        *rows,
    ])
    with open(f"evals/results_{SET_NAME}.md", "w") as f:
        f.write(table + "\n")
    print("\n" + table)


if __name__ == "__main__":
    main()