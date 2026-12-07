CONF = {"high": "🟢", "medium": "🟡", "low": "🔴"}


def to_markdown(report, run, job_name):
    conf = report.get("confidence", "low")
    files = ", ".join(f"`{f}`" for f in report.get("files_checked", [])) or "none"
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
<sub>Suggestion only. Review before applying.</sub>
"""