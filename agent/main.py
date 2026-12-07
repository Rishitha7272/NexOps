import asyncio
import os
from agent.github_client import get_latest_failed_run, post_comment, get_run, create_issue
from agent.agent_loop import investigate
from agent.formatter import to_markdown


def run():
    run_id = os.getenv("RUN_ID")
    run = get_run(run_id) if run_id else get_latest_failed_run()
    if not run:
        print("No failed runs.")
        return

    print(f"Investigating run #{run['run_number']} ({run['head_sha'][:7]})...")
    report = asyncio.run(investigate(run))
    body = to_markdown(report, run, run["name"])

    if os.getenv("DRY_RUN"):
        print(body)
        return

    if run.get("pull_requests"):
        url = post_comment(run, body)
    else:
        title = f"🤖 NexOps: CI failed on {run['head_branch']} ({run['head_sha'][:7]})"
        url = create_issue(title, body)
    print(f"✅ Report posted: {url}")


if __name__ == "__main__":
    run()