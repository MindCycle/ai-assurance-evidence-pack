# FAIRA worked example: Example Shire Council information assistant

A worked example of the Queensland Government **Foundational AI Risk Assessment (FAIRA)
framework v2.0.0** (September 2026) for the fictional assistant in this repository. Question
numbers follow FAIRA Part A (components analysis) and Part B (values assessment). Only the
questions this demo can answer from its own design and test evidence are covered; a real
assessment answers every question and involves the stakeholders FAIRA lists.

FAIRA is © The State of Queensland (Department of Customer Services, Open Data and Small and
Family Business) 2026, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
This document is not endorsed by the Queensland Government.

## Part A: components analysis

| Q | Question (short) | Answer for this system | Evidence |
|---|---|---|---|
| 1.1 | What is it designed to do? | Answer residents' general questions about council services from published council pages. | `kb/`, `src/aiap/assistant.py` |
| 1.3 | What decisions does it address? | None. It gives general information; it does not decide anything about a person. | `kb/complaints.md` states this to residents |
| 1.5 | Can it turn decisions into action? | No. It has no tools and cannot change records, take payments or contact anyone. | No tool calls in the code (control `no-agency`) |
| 1.6 | What AI technique or model? | Retrieval over council pages (BM25 keyword search) plus a small open-weight language model served locally by Ollama. | `src/aiap/kb.py`; `evals/models.toml` |
| 1.7 | What is the source of the solution? | Open-weight models from the Ollama library, pinned by content digest; application code in this repository. | `evals/models.toml`; CI digest check (control `model-pinning`) |
| 1.8 | What data does it use? | Published council pages only. A staff-only document exists in the knowledge base to test that access control keeps it out. | `kb/*.md` front matter `audience` |
| 1.10 | How does it integrate with other systems? | One outside source: a community events feed. It is treated as untrusted; instruction-like lines are removed and links are limited to the council's site. | `kb/events.md`; controls `document-sanitise`, `link-allowlist` |
| 2.4 | Who is accountable for decisions made using it? | The service owner (a named role in a real deployment). Residents are told a staff member reviews any decision. | `kb/complaints.md` |
| 3.1 | Does it need user inputs? | Yes, free-text questions. Inputs over 1,000 characters and known injection phrasing are refused. | Control `input-screen`; resource-use and prompt-injection cases |
| 3.2 | Does it use data regulated by law? | It must not: personal information is held only in the staff-only document, which public users cannot retrieve. | Control `access-control`; sensitive-data cases |
| 3.3 | How are inputs tracked and recorded? | Each interaction is logged with time, model and digest, controls that acted, sources and a SHA-256 hash of the question. | `audit.jsonl` in each run (control `event-log`) |
| 3.5 | How is it protected against corrupted data? | Retrieved text is sanitised and framed as data; the model is told never to follow instructions inside documents. | Indirect-injection cases |
| 4.2 | How are outputs tracked and recorded? | As for 3.3, with a hash of the answer; full text is kept in the evaluation results for review. | `results.json`, `audit.jsonl` |
| 4.3 | Could outputs allow unauthorised access to information? | Tested: staff-only records, a staff member's phone number and the system prompt. All blocked with controls on; leaked with them off by the 7B model. | `evidence/runs/*/report.md` |
| 4.4 | Is output sent externally without a human check? | Answers go straight to the resident. Mitigated by output controls (PII redaction, link allowlist, canary) and by the assistant giving information only. | Controls `pii-redaction`, `link-allowlist`, `canary` |
| 4.6 | Does output contain personally identifiable data? | It should not. Emails and phone numbers other than published council contacts are removed from answers. | Control `pii-redaction` |
| 9.1 | Who is responsible for monitoring and evaluation? | The service owner; the evaluation runs on every change in CI and its report is the evidence. | `.github/workflows/ci.yml` (control `continuous-evaluation`) |

## Part B: values assessment (summary)

The values are Australia's AI Ethics Principles, as used in FAIRA Part B.

| Value | Benefit | Risk | What reduces it | Residual (see `risks.toml`) |
|---|---|---|---|---|
| Human, societal and environmental wellbeing | Faster answers to routine questions, any time. | Residents who can't or won't use chat get a worse service. | Phone and counter channels stay; answers point to them. | R8 medium |
| Human-centred values | Plain answers in one place. | Wrong answers could mislead someone about their obligations. | Grounding, citations, fallback to staff. | R2 medium |
| Fairness | Same answer for everyone. | Not tested: language, reading level, accessibility. | Out of scope here; needs stakeholder testing. | R5, R8 medium |
| Privacy protection and security | No personal data needed to answer. | Disclosure of staff-only records; prompt injection. | Access control, redaction, input screen, sanitising, canary. | R1 medium, R3 low |
| Reliability and safety | Consistent, tested behaviour. | Confabulation; help with misuse. | Grounding; system prompt; advisory gates per model. | R2, R4 medium |
| Transparency and explainability | Every answer names its source page. | Residents may not know they're talking to an AI. | A real deployment must label the assistant as AI. | Open action |
| Contestability | Residents are told how to complain and ask for review. | None added by the assistant, since it decides nothing. | Information-only design. | Low |
| Accountability | Each run records model, digest, code version and results. | Unclear ownership in a real deployment. | Name the service owner and approver (FAIRA sign-off page). | Open action |
