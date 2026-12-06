from agent.log_parser import extract_errors
from agent.analyzer import analyze
from agent.formatter import to_markdown
import os
from agent.github_client import get_latest_failed_run, get_failed_job_logs, post_comment, get_run


def run():
    run = get_latest_failed_run()
    if not run:
        print("No failed runs.")
        return

    print(f"Investigating run #{run['run_number']} ({run['head_sha'][:7]})...")
    for job_name, raw in get_failed_job_logs(run["id"]).items():
        report = analyze(extract_errors(raw))
        body = to_markdown(report, run, job_name)
        url = post_comment(run, body)
        print(f"✅ Comment posted: {url}")


if __name__ == "__main__":
    run_id = os.getenv("RUN_ID")
    run = get_run(run_id) if run_id else get_latest_failed_run()