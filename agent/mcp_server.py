from mcp.server.fastmcp import FastMCP
from agent import github_client as gh
from agent.log_parser import extract_errors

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


if __name__ == "__main__":
    mcp.run()