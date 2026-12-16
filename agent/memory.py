import base64
import json
import os
import re
import time
import requests
from agent.github_client import API, REPO, HEADERS

BRANCH = "nexops-memory"
PATH = "memory/incidents.json"
ENABLED = os.getenv("NEXOPS_MEMORY", "1") != "0"
STOP = {"the", "and", "for", "with", "error", "line", "file", "from", "process", "completed", "code", "exit"}


# ---------- similarity ----------

def _tokens(text):
    text = re.sub(r"0x[0-9a-f]+|\d+", " ", (text or "").lower())
    return {w for w in re.findall(r"[a-z_][a-z0-9_.]{2,}", text) if w not in STOP}


def similarity(a, b):
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


# ---------- storage (JSON file on the nexops-memory branch) ----------

def _ensure_branch():
    if requests.get(f"{API}/repos/{REPO}/git/ref/heads/{BRANCH}", headers=HEADERS).ok:
        return
    main = requests.get(f"{API}/repos/{REPO}", headers=HEADERS).json()["default_branch"]
    sha = requests.get(f"{API}/repos/{REPO}/git/ref/heads/{main}", headers=HEADERS).json()["object"]["sha"]
    requests.post(f"{API}/repos/{REPO}/git/refs", headers=HEADERS,
                  json={"ref": f"refs/heads/{BRANCH}", "sha": sha}).raise_for_status()


def load():
    r = requests.get(f"{API}/repos/{REPO}/contents/{PATH}", headers=HEADERS, params={"ref": BRANCH})
    if r.status_code == 404:
        return [], None
    r.raise_for_status()
    data = r.json()
    return json.loads(base64.b64decode(data["content"])), data["sha"]


def _save(records, sha, message):
    body = {
        "message": f"{message} [skip ci]",
        "content": base64.b64encode(json.dumps(records, indent=2).encode()).decode(),
        "branch": BRANCH,
    }
    if sha:
        body["sha"] = sha
    requests.put(f"{API}/repos/{REPO}/contents/{PATH}", headers=HEADERS, json=body).raise_for_status()


def _update(change, message):
    """Read-modify-write with retry. Memory errors never break the agent."""
    if not ENABLED:
        return
    try:
        _ensure_branch()
        for _ in range(3):
            records, sha = load()
            change(records)
            try:
                _save(records, sha, message)
                return
            except requests.HTTPError as e:
                if e.response.status_code != 409:
                    raise
                time.sleep(2)
    except Exception as e:
        print(f"⚠️ memory update failed: {e}")


# ---------- public API ----------

def add_incident(issue, signature, report):
    def change(records):
        records.append({
            "issue": int(issue),
            "created": time.strftime("%Y-%m-%d"),
            "signature": signature[:1500],
            "root_cause": report.get("root_cause"),
            "file": report.get("file"),
            "confidence": report.get("confidence"),
            "attempts": [],
            "outcome": "open",
        })
    _update(change, f"memory: incident #{issue}")


def record_attempt(issue, summary, result):
    def change(records):
        for r in records:
            if r["issue"] == int(issue):
                r["attempts"].append({"summary": summary, "result": result})
    _update(change, f"memory: attempt on #{issue} ({result})")


def set_outcome(issue, outcome):
    def change(records):
        for r in records:
            if r["issue"] == int(issue):
                r["outcome"] = outcome
    _update(change, f"memory: #{issue} {outcome}")


def search(signature, k=3, min_sim=0.3):
    if not ENABLED:
        return []
    try:
        records, _ = load()
    except Exception:
        return []
    learned = [r for r in records if r.get("outcome") != "open" or r.get("attempts")]
    scored = sorted(((similarity(signature, r["signature"]), r) for r in learned),
                    key=lambda x: x[0], reverse=True)
    return [(s, r) for s, r in scored[:k] if s >= min_sim]


def format_hints(matches):
    if not matches:
        return ""
    lines = ["Similar past incidents in this repo. They may NOT apply: verify with tools before reusing anything."]
    for s, r in matches:
        lines.append(f"- similarity {s:.0%} | root cause: {r['root_cause']} | file: {r['file']} | final outcome: {r['outcome']}")
        for a in r.get("attempts", []):
            lines.append(f"    · fix tried: {a['summary']} → {a['result']}")
    return "\n".join(lines)