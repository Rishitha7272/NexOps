# NexOps 🤖: AI DevOps Agent

**An AI agent that investigates failed CI builds and Kubernetes deployments, finds the root cause, and opens a pull request with the fix, but only after you approve it.**

When a GitHub Actions pipeline fails, NexOps wakes up automatically, investigates like an engineer would (reading logs, source code, commit diffs, and live pod logs on Azure Kubernetes), and opens an issue with its diagnosis. Reply `/nexops fix` and it opens a PR with the fix. CI tests it, and you merge it.

![demo](docs/demo.gif)

---

## ✨ Highlights
- **Plug into any repo:** two ~15-line workflow files, with the agent code maintained in one place (reusable GitHub workflows).
- **Autonomous investigation:** the LLM decides which tools to call, in what order, and when it's confident.
- **CI + Kubernetes:** diagnoses test, build, dependency and config failures, *and* crashing pods on AKS.
- **Human-in-the-loop auto-fix:** fixes are proposed as pull requests, never pushed to `main`.
- **MCP-based tools:** all GitHub and Kubernetes access goes through a Model Context Protocol server.
- **Safe by design:** read-only cluster access, confidence gating, attempt limits, owner-only triggers.
- **Evaluated:** **23/23** on a suite of real broken branches ([results](evals/final_results.md)).
- **Provider-agnostic:** runs on any OpenAI-compatible LLM API by changing 3 environment variables.

---

## 🏗️ How it works

```mermaid
flowchart TD
    A[Developer push] --> B[CI: test → build image → deploy to AKS]
    B -- failure --> C[NexOps Agent workflow]
    C --> D[Agent loop]
    D <--> E[MCP server<br/>GitHub + Kubernetes tools]
    D <--> F[LLM]
    D --> G[GitHub Issue with diagnosis]
    G -- "user replies /nexops fix" --> H[NexOps Fix workflow]
    H --> I[Pull request with fix]
    I --> J[CI tests the fix → human merges → issue closes]
```

### 1. Investigate
A failed CI run triggers `nexops.yml`. The agent connects to the MCP server and loops: the LLM picks a tool, sees the result, and decides the next step.

| Tool | Purpose |
|---|---|
| `get_failed_logs` | Trimmed error logs from the failed run |
| `list_files` / `read_file` | Read source at the exact failing commit |
| `get_commit_changes` | What the commit changed |
| `k8s_get_pods` / `k8s_describe_pod` | Find unhealthy pods, exit codes, restarts |
| `k8s_pod_logs` | Logs from crashed containers |
| `k8s_events` | Cluster events |

### 2. Report
NexOps opens a GitHub Issue with the root cause, evidence, files checked, suggested fix and a confidence level.

### 3. Fix (with permission)
Replying `/nexops fix` triggers `nexops-fix.yml`. NexOps generates the smallest possible change, validates it, pushes it to a `nexops/fix-*` branch, and opens a PR that closes the issue when merged.

---

## 📊 Evaluation

Each case is a **real broken branch** with a **real failed GitHub Actions run**. A case passes only if NexOps names the **correct file** *and* the **correct root cause**.

| Category | Cases | Result |
|---|---|---|
| Code bugs (logic, syntax, types, missing return…) | 11 | ✅ 11/11 |
| Test bugs (wrong assertion, wrong function, bad import…) | 5 | ✅ 5/5 |
| CI config (wrong path, bad Python version…) | 3 | ✅ 3/3 |
| Dependencies (typo, missing, bad version) | 4 | ✅ 4/4 |
| **Total** | **23** | **✅ 23/23** |

Plus a manual Kubernetes test: a missing `DATABASE_URL` caused `CrashLoopBackOff` on AKS, and NexOps traced it from the failed deploy to the pod logs to the exact source line.

> **Honest note:** LLM output varies between runs. In an earlier run, one case (`missing-dependency`) named the wrong file. Full details are in [`evals/final_results.md`](evals/final_results.md).

---

## 🛡️ Safety

- **Read-only Kubernetes:** only `get`, `describe` and `logs` are allowed.
- **No direct pushes to `main`:** every fix goes through a PR and CI.
- **Confidence gating:** low-confidence diagnoses get no auto-fix offer.
- **Attempt limit:** at most N fix attempts per issue.
- **Owner-only:** only the repo owner or collaborators can trigger `/nexops fix`.
- **Validation:** Python fixes must compile before a PR is opened.

---

## 🧰 Tech stack

**Python** · **GitHub Actions** · **MCP (Model Context Protocol)** · **Docker** · **GHCR** · **Kubernetes (Azure AKS)** · **FastAPI** · **LLM:** `gpt-oss-120b` (via Groq, OpenAI-compatible API)

---

## 📁 Project structure

```
NexOps/
├── agent/                  # The AI agent
│   ├── main.py             # Entry point: investigate → report
│   ├── agent_loop.py       # LLM ⇄ MCP tool loop
│   ├── mcp_server.py       # MCP tools (GitHub + Kubernetes)
│   ├── github_client.py    # GitHub API helpers
│   ├── k8s_client.py       # Read-only kubectl wrapper
│   ├── log_parser.py       # Log noise removal
│   ├── analyzer.py         # LLM client
│   ├── formatter.py        # Markdown report
│   └── fixer.py            # /nexops fix → pull request
├── app/                    # Demo FastAPI app (the "patient")
├── tests/                  # Demo app tests
├── k8s/deployment.yaml     # Kubernetes Deployment + Service
├── evals/                  # Evaluation suite + results
├── Dockerfile
└── .github/workflows/
    ├── ci.yml              # test → build → deploy
    ├── nexops.yml          # Investigate failures
    └── nexops-fix.yml      # /nexops fix → PR
```

---

## 🚀 Use NexOps in your repo

Add two files to your project. No agent code needs copying.

**`.github/workflows/nexops.yml`**
```yaml
name: NexOps Agent
on:
  workflow_run:
    workflows: ["CI"]   # your CI workflow's name
    types: [completed]
permissions:
  actions: read
  contents: write
  issues: write
  pull-requests: write
jobs:
  nexops:
    uses: Rishitha7272/NexOps/.github/workflows/nexops-reusable.yml@main
    secrets: inherit
    # with:                       # optional: Kubernetes (AKS) diagnosis
    #   aks_resource_group: my-rg
    #   aks_cluster_name: my-aks
```

**`.github/workflows/nexops-fix.yml`**
```yaml
name: NexOps Fix
on:
  issue_comment:
    types: [created]
permissions:
  contents: write
  issues: write
  pull-requests: write
jobs:
  nexops-fix:
    uses: Rishitha7272/NexOps/.github/workflows/nexops-fix-reusable.yml@main
    secrets: inherit
```

**Then, in your repo settings:**
1. Add the secret `LLM_API_KEY` (any OpenAI-compatible API).
2. Optional: `NEXOPS_PAT` (so CI runs on fix PRs) and `AZURE_CREDENTIALS` (for AKS).
3. Settings → Actions → General → ✅ *Allow GitHub Actions to create and approve pull requests*.

Optional inputs: `llm_base_url`, `llm_model`, `aks_resource_group`, `aks_cluster_name`.

### Run locally
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r agent/requirements.txt
DRY_RUN=1 python -m agent.main         # investigate the latest failure, print only
python -m evals.run_eval --extra        # run the evaluation suite
```

**Run locally:**
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r agent/requirements.txt
DRY_RUN=1 python -m agent.main         # investigate the latest failure, print only
python -m evals.run_eval --extra        # run the evaluation suite
```

---

## 🧠 Engineering lessons

- **Rate limits are real:** added retry with backoff, a retry budget, and token trimming (about 50% fewer tokens per investigation).
- **Parallel agents burn quotas:** eval branches skip the live bot.
- **LLMs guess without evidence:** giving the agent tools to read files turned guesses into verified diagnoses.
- **"Works in CI, breaks in production":** Kubernetes tools were needed to see *why* deployments fail.

---

## 🗺️ Roadmap

- [x] Reusable workflow, so any repo can use NexOps with ~15 lines of YAML
- [ ] Web dashboard (incident history, stats, eval scores)
- [ ] Support for EKS/GKE clusters
- [ ] Multi-file fixes

---

## 👩‍💻 Author

**Rishitha Tedlapalli**, B.Tech AI & Data Science, Kalasalingam University
GitHub: [@Rishitha7272](https://github.com/Rishitha7272)