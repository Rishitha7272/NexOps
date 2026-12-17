import json
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openai import BadRequestError
from agent.analyzer import client, MODEL
from agent.confidence import calibrate

MAX_STEPS = 6

SYSTEM_PROMPT = """You are NexOps, a senior DevOps engineer investigating a failed GitHub Actions run.
You have tools to read logs, list files, read files, see commit changes, and inspect Kubernetes.

Process:
1. Start with get_failed_logs.
2. Read the files involved in the error to confirm the cause. Use the commit SHA as ref.
3. Use get_commit_changes if the latest change may have caused it.
4. If the failed job is "deploy": FIRST call aks_power_state. If the cluster or a node pool
   is Stopped, that is the root cause (file: null; fix: start the cluster). Otherwise use
   k8s_get_pods, then k8s_describe_pod and k8s_pod_logs on unhealthy pods, and k8s_events.
5. Stop as soon as you are confident.

Then STOP calling tools and reply with a normal message containing ONLY this JSON (there is no tool named JSON):
{
  "root_cause": "one or two sentences",
  "evidence": "exact log line(s) or code, copied verbatim from tool outputs",
  "file": "full path from repo root, or null",
  "suggested_fix": "markdown, code inside ``` blocks",
  "confidence": "high | medium | low",
  "files_checked": ["paths you actually read"],
  "needs": ["extra information that would confirm the cause; empty list if none"]
}
Rules:
- Never guess file contents; read them first.
- Copy evidence EXACTLY from tool outputs. Never paraphrase it.
- If the outputs do not clearly show the cause (truncated logs, timeouts, flaky or infrastructure
  errors), say so honestly: set confidence to "low" and list what you need in "needs".
- For missing config (env vars, secrets), prefer fixing the deployment config
  (e.g. k8s/deployment.yaml) over weakening the code.
- You may receive similar past incidents. Treat them as hints only: confirm with tools,
  and never repeat a fix whose outcome was "rejected" or "verify_failed"."""


def to_openai_tools(mcp_tools):
    return [
        {"type": "function",
         "function": {"name": t.name, "description": t.description or "", "parameters": t.inputSchema}}
        for t in mcp_tools
    ]


def parse_json(text):
    try:
        text = text or ""
        return json.loads(text[text.find("{"): text.rfind("}") + 1])
    except Exception:
        return {"root_cause": "Agent could not produce a valid report.", "evidence": "",
                "file": None, "suggested_fix": "", "confidence": "low",
                "files_checked": [], "needs": ["a valid report from the agent"]}


async def investigate(run, hints=""):
    params = StdioServerParameters(command=sys.executable, args=["-m", "agent.mcp_server"], env=dict(os.environ))
    seen, files_read = [], set()

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = to_openai_tools((await session.list_tools()).tools)

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Investigate failed run_id={run['id']} at commit sha={run['head_sha']}.\n\n{hints}".strip()},
            ]

            for _ in range(MAX_STEPS):
                try:
                    resp = client.chat.completions.create(model=MODEL, temperature=0, messages=messages, tools=tools)
                except BadRequestError:
                    break
                msg = resp.choices[0].message

                if not msg.tool_calls:
                    return calibrate(parse_json(msg.content), seen, files_read)

                messages.append({
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {"id": tc.id, "type": "function",
                         "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                        for tc in msg.tool_calls
                    ],
                })

                for tc in msg.tool_calls:
                    args = json.loads(tc.function.arguments or "{}")
                    print(f"  🔧 {tc.function.name}({args})")
                    if tc.function.name == "read_file" and args.get("path"):
                        files_read.add(args["path"])
                    result = await session.call_tool(tc.function.name, args)
                    text = "\n".join(c.text for c in result.content if hasattr(c, "text"))[:2500]
                    seen.append(text)
                    messages.append({"role": "tool", "tool_call_id": tc.id, "content": text})

            messages.append({"role": "user", "content": "Stop. Do NOT call any tools. Reply now with ONLY the final JSON."})
            for _ in range(2):
                try:
                    resp = client.chat.completions.create(model=MODEL, temperature=0, messages=messages)
                    return calibrate(parse_json(resp.choices[0].message.content), seen, files_read)
                except BadRequestError:
                    continue
            return calibrate(parse_json(""), seen, files_read)