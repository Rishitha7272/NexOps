import base64
import json

CONF = {"high": "🟢", "medium": "🟡", "low": "🔴"}


def encode_meta(report, run):
    meta = {"run_id": run["id"], "sha": run["head_sha"], "branch": run["head_branch"], "report": report}
    return base64.b64encode(json.dumps(meta).encode()).decode()


def to_markdown(report, run, job_name):
    conf = report.get("confidence", "low")
    files = ", ".join(f"`{f}`" for f in report.get("files_checked", [])) or "none"

    if conf == "low":
        action = "_Confidence is low, so NexOps won't auto-fix this one. Please review manually._"
    else:
        action = "💬 **Reply `/nexops fix` to let NexOps open a pull request with this fix.**"

    return f"""## 🤖 NexOps: Failure Analysis
**Run:** [#{run['run_number']}]({run['html_url']}) · **Job:** `{job_name}` · **Confidence:** {CONF.get(conf, '⚪')} {conf}

### 🔍 Root cause
{report.get('root_cause', 'Unknown')}

### 📄 Evidence
```
{report.get('evidence', '')}
```

### 🛠️ Suggested fix
**File:** `{report.get('file') or 'unknown'}`
**Files checked:** {files}

{report.get('suggested_fix', '')}

---
{action}

<!-- nexops:{encode_meta(report, run)} -->
"""