import json
from agent.github_client import get_latest_failed_run, get_failed_job_logs
from agent.log_parser import extract_errors
from agent.analyzer import analyze


def run():
    run = get_latest_failed_run()
    if not run:
        print("No failed runs.")
        return

    print(f"Investigating run #{run['run_number']} ({run['head_sha'][:7]})...\n")
    for job_name, raw in get_failed_job_logs(run["id"]).items():
        report = analyze(extract_errors(raw))
        print(f"== {job_name} ==")
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    run()