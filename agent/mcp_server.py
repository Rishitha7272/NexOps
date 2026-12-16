import os
import subprocess
from mcp.server.fastmcp import FastMCP
from agent import github_client as gh
from agent.log_parser import extract_errors
# pyrefly: ignore[missing-import]
from agent.k8s_client import kubectl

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
def read_file(path: str, ref: str) -> str:
    """Read a file's contents at a commit SHA or branch."""
    try:
        return gh.get_file(path, ref)[:6000]
    except Exception as e:
        return f"Error reading {path}: {e}"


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