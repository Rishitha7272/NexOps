# NexOps 🤖: AI DevOps Agent

**An AI agent that investigates failed CI builds and Kubernetes deployments, finds the root cause, and opens a *verified* pull request with the fix, but only after you approve it.**

When a GitHub Actions pipeline fails, NexOps wakes up automatically and investigates like an engineer would: it reads logs, source code, commit diffs, live pod logs and cluster state on Azure Kubernetes. It opens an issue with its diagnosis and an honest confidence level. Reply `/nexops fix` and it reproduces the failure, writes a fix, **tests it in a sandbox**, and opens a PR only if the fix works. It also remembers every incident, so it gets better over time.

![demo](docs/demo.gif)

---

## ✨ Highlights

- **Autonomous investigation:** the LLM decides which tools to call, in what order, and when it's done.
- **CI + Kubernetes:** diagnoses test, build, dependency and config failures, *and* crashing pods or stopped clusters on AKS.
- **Self-verifying fixes:** reproduces the failure, applies the fix in a sandbox, runs the tests, and revises up to 3 times. Only proven fixes are marked ✅ Verified.
- **Confidence you can trust:** evidence is grounding-checked against real tool outputs. Confidence drops automatically when claims can't be backed up, and NexOps asks for more information instead of guessing.
- **Learns from experience:** remembers past failures, fix attempts, and whether you merged or rejected them. Past cases are used as hints, never blind copies.
- **Human-in-the-loop:** fixes are proposed as pull requests and are never pushed to `main`.
- **MCP-based tools:** all GitHub and Kubernetes access goes through a Model Context Protocol server.
- **Plug into any repo:** two ~15-line workflow files, with the agent code maintained in one place (reusable workflows).
- **Provider-agnostic:** works with any OpenAI-compatible LLM API.

---

## 🏗️ How it works

```mermaid
flowchart TD
    A[Developer push] --> B[CI: test → build image → deploy to AKS]
    B -- failure --> C[NexOps Agent]
    M[(Incident memory)] -. similar past incidents .-> C
    C <--> E[MCP server<br/>GitHub + Kubernetes tools]
    C <--> F[LLM]
    C --> G[GitHub Issue<br/>diagnosis + calibrated confidence]
    G -- "user replies /nexops fix" --> H[NexOps Fix]
    H --> V{Sandbox: tests pass?}
    V -- no, revise --> H
    V -- yes --> I[Verified pull request]
    I --> J[Human merges → issue closes]
    J -. outcome .-> M
```

### 1. Investigate
A failed CI run triggers `nexops.yml`. NexOps first recalls **similar past incidents**, then loops: the LLM picks a tool, sees the result, and decides the next step.

| Tool | Purpose |
|---|---|
| `get_failed_logs` | Trimmed error logs from the failed run |
| `list_files` / `read_file` | Read source at the exact failing commit |
| `get_commit_changes` | What the commit changed |
| `aks_power_state` | Detect a stopped cluster or node pool |
| `k8s_get_pods` / `k8s_describe_pod` | Find unhealthy pods, exit codes, restarts |
| `k8s_pod_logs` | Logs from crashed containers |
| `k8s_events` | Cluster events |

### 2. Report
NexOps opens a GitHub Issue with the root cause, evidence, files checked, a suggested fix, and a **calibrated confidence** (with the reason if it was lowered). If the evidence is thin, it lists what information it needs instead.

### 3. Fix, verify, learn
Replying `/nexops fix` triggers `nexops-fix.yml`. NexOps generates the smallest possible change, **verifies it**, and opens a PR that closes the issue when merged. When the PR is merged or closed, `nexops-learn.yml` records the outcome in memory.

---

## 🧪 Reliability features

### Self-verification loop
```
clone → run tests (reproduce the failure) → generate fix → run tests again
  ✅ pass → PR marked "Verified: fails before, passes after"
  ❌ fail → new errors fed back → revise (max 3 rounds) → else no PR, honest report
```
Files that can't be tested locally (workflows, `k8s/`, Dockerfile) are marked **⚠️ Unverified**, and CI on the PR is the check.

### Confidence-aware diagnosis
- **Grounding check:** quoted evidence must appear verbatim in tool outputs. Unsupported claims drop confidence to low.
- **Coverage check:** blaming a file that was never opened caps confidence at medium.
- **More information needed:** when the evidence is insufficient, NexOps asks instead of guessing, and no fix is offered.

### Learning from past failures
- Every incident, fix attempt (verified / failed) and outcome (merged / rejected) is stored on a `nexops-memory` branch.
- New failures are matched to similar past ones and passed to the agent as **hints only**. It must still verify with tools, and it never repeats a rejected fix.
- On a repeat failure, NexOps needed **3 tool calls instead of 6**, going straight to the right files while still reading them to confirm.
- `NEXOPS_MEMORY=0` disables memory (used for ablation experiments).

### Cluster awareness
When a deploy fails with "no such host", NexOps checks the cluster's real power state instead of guessing "transient DNS issue". CI also skips deploy cleanly while the cluster is stopped, so there are no false alarms.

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

Plus Kubernetes tests:
- Missing `DATABASE_URL` → `CrashLoopBackOff`: traced from the failed deploy to the pod logs to the exact source line.
- Stopped AKS cluster: correctly identified via `aks_power_state`.

**Coming next:** confidence calibration per case, verified-fix rate, and accuracy **with vs without memory**.

> **Honest note:** LLM output varies between runs. In an earlier run, one case (`missing-dependency`) named the wrong file. Details are in [`evals/final_results.md`](evals/final_results.md).

---

## 🛡️ Safety

- **Read-only Kubernetes:** only `get`, `describe`, `logs` and power-state checks.
- **No direct pushes to `main`:** every fix goes through a PR and CI.
- **Verification before PR:** fixes that fail tests are never proposed.
- **Confidence gating:** low-confidence diagnoses get no auto-fix offer.
- **Attempt limit:** at most 5 fix attempts per issue.
- **Owner-only:** only the repo owner or collaborators can trigger `/nexops fix`.
- **Token hygiene:** credentials are never written into comments or logs.

---

## 🧰 Tech stack

**Python** · **GitHub Actions** · **MCP (Model Context Protocol)** · **Docker** · **GHCR** · **Kubernetes (Azure AKS)** · **FastAPI** · **LLM:** `gpt-oss-120b` via an OpenAI-compatible API

---

## 📁 Project structure

```
NexOps/
├── agent/                      # The AI agent
│   ├── main.py                 # Recall memory → investigate → report → remember
│   ├── agent_loop.py           # LLM ⇄ MCP tool loop
│   ├── mcp_server.py           # MCP tools (GitHub + Kubernetes + AKS state)
│   ├── confidence.py           # Evidence grounding + confidence calibration
│   ├── memory.py               # Incident memory (search, attempts, outcomes)
│   ├── fixer.py                # /nexops fix → verify in sandbox → PR
│   ├── learn.py                # Records merged/rejected fixes
│   ├── github_client.py        # GitHub API helpers
│   ├── k8s_client.py           # Read-only kubectl wrapper
│   ├── log_parser.py           # Log noise removal
│   ├── analyzer.py             # LLM client (retries, timeouts)
│   └── formatter.py            # Markdown report
├── app/                        # Demo FastAPI app (the "patient")
├── tests/                      # Demo app tests
├── k8s/deployment.yaml         # Kubernetes Deployment + Service
├── evals/                      # Evaluation suite + results
├── Dockerfile
└── .github/workflows/
    ├── ci.yml                  # test → build → deploy (skips if cluster stopped)
    ├── nexops.yml              # Investigate failures (or any run, manually)
    ├── nexops-fix.yml          # /nexops fix → verified PR
    ├── nexops-learn.yml        # Learn from merged/closed fix PRs
    ├── nexops-reusable.yml     # Reusable: investigate (for other repos)
    └── nexops-fix-reusable.yml # Reusable: fix (for other repos)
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
    # with:
    #   test_command: "npm ci && npm test"   # default: pip install + pytest
```

**Then, in your repo settings:**
1. Add the secret `LLM_API_KEY` (any OpenAI-compatible API).
2. Optional: `NEXOPS_PAT` (so CI runs on fix PRs) and `AZURE_CREDENTIALS` (for AKS).
3. Settings → Actions → General → ✅ *Allow GitHub Actions to create and approve pull requests*.

Optional inputs: `llm_base_url`, `llm_model`, `aks_resource_group`, `aks_cluster_name`, `test_command`.

**Investigate any past run manually** (in this repo): Actions → NexOps Agent → *Run workflow* → paste a CI run ID.

### Run locally
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r agent/requirements.txt
DRY_RUN=1 python -m agent.main         # investigate the latest failure, print only
python -m evals.run_eval --extra        # run the evaluation suite
```

---

## 🧠 Engineering lessons

- **LLMs guess without evidence:** tools that read real files turned guesses into verified diagnoses.
- **Self-reported confidence isn't confidence:** grounding checks against tool outputs keep the agent honest.
- **A fix isn't a fix until it's tested:** sandbox verification catches wrong fixes before a human sees them.
- **"Works in CI, breaks in production":** Kubernetes tools were needed to see *why* deployments fail.
- **Generic AI misreads infrastructure:** a stopped cluster looks like "DNS failure" unless you check its real state.
- **Rate limits are real:** retries with a budget, token trimming (~50% fewer tokens per investigation), and skipping the bot on eval branches.

---

## 🗺️ Roadmap

- [x] Reusable workflow for any repo
- [x] Self-verification loop
- [x] Confidence-aware diagnosis
- [x] Learning from past failures
- [ ] Calibration + memory ablation results
- [ ] Larger benchmark from real open-source CI failures
- [ ] Embedding-based incident similarity
- [ ] Web dashboard (incident history, stats, eval scores)
- [ ] Support for EKS/GKE clusters
- [ ] Multi-file fixes

---

## 👩‍💻 Author

**Rishitha Tedlapalli**, B.Tech AI & Data Science, Kalasalingam University
GitHub: [@Rishitha7272](https://github.com/Rishitha7272)