import os
import subprocess
from mcp.server.fastmcp import FastMCP
from agent import github_client as gh
from agent.log_parser import extract_errors
# pyrefly: ignore[missing-import]
from agent.k8s_client import kubectl
from agent import workspace

mcp = FastMCP("nexops", log_level="WARNING")

@mcp.tool()
def get_failed_logs(run_id: int) -> str:
    """Get trimmed error logs for every failed job in a GitHub Actions run."""
    logs = gh.get_failed_job_logs(run_id)
    if not logs:
        return "No failed jobs."
    return "\n\n".join(f"== {name} ==\n{extract_errors(text)}" for name, text in logs.items())


@mcp.tool()
def list_files(ref: str) -> str:
    """List all file paths in the repo at a commit SHA or branch."""
    return "\n".join(gh.list_files(ref))


@mcp.tool()
def read_file(path: str, ref: str, start_line: int = 1, end_line: int = 0) -> str:
    """Read a file at a commit SHA or branch, WITH line numbers, in chunks of up to 150 lines.
    For long files, use search_code first, then read around the matching line numbers."""
    try:
        lines = gh.get_file(path, ref).splitlines()
    except Exception as e:
        return f"Error reading {path}: {e}"
    total = len(lines)
    start = max(1, start_line)
    end = min(end_line or start + 99, start + 149, total)
    body = "\n".join(f"{i}: {lines[i - 1]}" for i in range(start, end + 1))
    note = f"[{path}: lines {start}-{end} of {total}]"
    if end < total:
        note += f" (more below: call again with start_line={end + 1})"
    return f"{note}\n{body}"

@mcp.tool()
def search_code(pattern: str, ref: str, file_glob: str = "") -> str:
    """Search the whole repo at a commit for a regex pattern (like grep -rn).
    Use it to find where a function, variable, or error message is defined.
    file_glob optionally limits files, e.g. "*.py"."""
    try:
        root = workspace.checkout(ref)
    except Exception as e:
        return f"Search unavailable: {e}"
    cmd = ["grep", "-rnIE", "--exclude-dir=.git", pattern, "."]
    if file_glob:
        cmd[2:2] = ["--include", file_glob]
    r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=60)
    if r.returncode == 2:
        return f"Invalid pattern: {r.stderr[:200]}"
    hits = [line[:200] for line in r.stdout.splitlines()]
    if not hits:
        return "No matches."
    more = f"\n... {len(hits) - 60} more matches" if len(hits) > 60 else ""
    return "\n".join(hits[:60]) + more


@mcp.tool()
def get_commit_changes(sha: str) -> str:
    """Show which files changed in a commit, with their diffs."""
    changes = gh.get_commit_changes(sha)
    return "\n\n".join(f"--- {name}\n{patch[:2000]}" for name, patch in changes)

@mcp.tool()
def k8s_get_pods(namespace: str = "default") -> str:
    """List pods with status and restart counts. Use when a deploy job failed."""
    return kubectl("get", "pods", "-n", namespace, "-o", "wide")


@mcp.tool()
def k8s_describe_pod(name: str, namespace: str = "default") -> str:
    """Describe a pod: container state, exit codes, events (ImagePullBackOff, OOMKilled, probe failures)."""
    return kubectl("describe", "pod", name, "-n", namespace)


@mcp.tool()
def k8s_pod_logs(name: str, namespace: str = "default", previous: bool = True) -> str:
    """Container logs. previous=True shows logs from the last crashed container."""
    args = ["logs", name, "-n", namespace, "--tail=100"]
    if previous:
        out = kubectl(*args, "--previous")
        if "not found" not in out:
            return out
    return kubectl(*args)


@mcp.tool()
def k8s_events(namespace: str = "default") -> str:
    """Recent cluster events, oldest first."""
    return kubectl("get", "events", "-n", namespace, "--sort-by=.lastTimestamp")


@mcp.tool()
def aks_power_state() -> str:
    """Check whether the AKS cluster and its node pools are Running or Stopped.
    Call this FIRST when a deploy fails with 'no such host', timeouts, or cluster connection errors."""
    rg, name = os.getenv("AKS_RESOURCE_GROUP"), os.getenv("AKS_CLUSTER_NAME")
    if not rg or not name:
        return "No AKS cluster is configured."
    query = "{cluster: powerState.code, provisioning: provisioningState, nodePools: agentPoolProfiles[].{name: name, power: powerState.code}}"
    try:
        r = subprocess.run(["az", "aks", "show", "-g", rg, "-n", name, "--query", query, "-o", "json"],
                           capture_output=True, text=True, timeout=60)
        return (r.stdout or r.stderr)[-2000:]
    except FileNotFoundError:
        return "Azure CLI is not available."
    except subprocess.TimeoutExpired:
        return "az command timed out."


if __name__ == "__main__":
    mcp.run()