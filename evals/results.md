# NexOps Evaluation Results

**Score: 23/23 (100%)** · Model: `openai/gpt-oss-120b` via Groq · Date: Dec 2026

Scoring: a case passes only if NexOps names the **correct file** AND the **correct root cause**.

## Original suite (8/8)
| Case | Category | Result |
|---|---|---|
| logic-add | Code bug | ✅ PASS |
| logic-divide | Code bug | ✅ PASS |
| syntax-error | Code bug | ✅ PASS |
| indentation | Code bug | ✅ PASS |
| missing-function | Code/test mismatch | ✅ PASS |
| wrong-test | Test bug | ✅ PASS |
| typo-dependency | Dependency | ✅ PASS |
| missing-dependency | Dependency | ✅ PASS |

## Extra suite (15/15)
| Case | Category | Result |
|---|---|---|
| name-error | Code bug | ✅ PASS |
| type-error | Code bug | ✅ PASS |
| missing-return | Code bug | ✅ PASS |
| off-by-one | Code bug | ✅ PASS |
| swapped-args | Code bug | ✅ PASS |
| renamed-function | Code/test mismatch | ✅ PASS |
| extra-parameter | Code/test mismatch | ✅ PASS |
| broken-package-init | Code bug | ✅ PASS |
| module-typo | Test bug | ✅ PASS |
| zero-division-test | Test bug | ✅ PASS |
| wrong-function-in-test | Test bug | ✅ PASS |
| pytest-wrong-path | CI config | ✅ PASS |
| requirements-path-typo | CI config | ✅ PASS |
| bad-python-version | CI config | ✅ PASS |
| nonexistent-package-version | Dependency | ✅ PASS |

## Kubernetes (manual test)
| Case | Result |
|---|---|
| Missing `DATABASE_URL` → CrashLoopBackOff on AKS | ✅ Root cause found via pod logs |

## Notes
- In an earlier run, `missing-dependency` named the wrong file (root cause was correct). LLM output varies slightly between runs.
- Each case is a real broken branch with a real failed GitHub Actions run.