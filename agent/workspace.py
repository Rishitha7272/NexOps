import os
import subprocess

_CACHE = {}


def checkout(ref):
    """Shallow checkout of the repo at a commit SHA or branch, cached per ref."""
    if ref in _CACHE:
        return _CACHE[ref]
    path = f"/tmp/nexops-src-{ref.replace('/', '_')[:40]}"
    if not os.path.isdir(os.path.join(path, ".git")):
        token = os.environ.get("GITHUB_TOKEN", "")
        url = f"https://x-access-token:{token}@github.com/{os.environ['GITHUB_REPO']}.git"
        for cmd in (["git", "init", "-q", path],
                    ["git", "-C", path, "fetch", "-q", "--depth", "1", url, ref],
                    ["git", "-C", path, "checkout", "-q", "FETCH_HEAD"]):
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if r.returncode != 0:
                raise RuntimeError("git checkout failed")  # never leak the URL (contains the token)
    _CACHE[ref] = path
    return path