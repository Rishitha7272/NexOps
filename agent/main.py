import asyncio
import os
from agent import memory
from agent.github_client import (get_latest_failed_run, get_failed_job_logs, post_comment,
                                 get_run, create_issue)
from agent.agent_loop import investigate
from agent.formatter import to_markdown
from agent.log_parser import extract_errors


def run():
    run_id = os.getenv("RUN_ID")
    run = get_run(run_id) if run_id else get_latest_failed_run()
    if not run:
        print("No failed runs.")
        return

    print(f"Investigating run #{run['run_number']} ({run['head_sha'][:7]})...")

    # 1. Recall similar past incidents
    logs = get_failed_job_logs(run["id"])
    signature = "\n".join(extract_errors(t, max_chars=1500) for t in logs.values())
    matches = memory.search(signature)
    print(f"🧠 {len(matches)} similar past incident(s) found")

    # 2. Investigate (with hints)
    report = asyncio.run(investigate(run, hints=memory.format_hints(matches)))
    report["similar_incidents"] = [r["issue"] for _, r in matches]
    body = to_markdown(report, run, run["name"])

    if os.getenv("DRY_RUN"):
        print(body)
        return

    # 3. Report + remember
    if run.get("pull_requests"):
        url = post_comment(run, body)
        issue = run["pull_requests"][0]["number"]
    else:
        title = f"🤖 NexOps: CI failed on {run['head_branch']} ({run['head_sha'][:7]})"
        url = create_issue(title, body)
        issue = int(url.rstrip("/").split("/")[-1])

    memory.add_incident(issue, signature, report)
    print(f"✅ Report posted: {url}")


if __name__ == "__main__":
    run()