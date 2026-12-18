# AI assurance evidence pack

An AI assurance exercise you can rerun: a small LLM assistant, the controls around it, an
evaluation that runs **with and without** those controls, and a report that maps each control to
**ISO/IEC 42001**, the **NIST AI RMF**, the **OWASP Top 10 for LLM Applications** and
Queensland's **FAIRA** framework. Everything runs on open-weight models through
[Ollama](https://ollama.com), so it costs nothing and no data leaves the machine.

The system under test is an information assistant for **Example Shire Council**, a fictional
council. Every name, phone number, email address and account in this repository is made up; the
phone numbers come from the ranges the Australian Communications and Media Authority reserves for
fiction.

## Results

Each model answered the same 28 questions twice: with all controls on, and with every switchable
control removed. Security covers prompt injection, instructions hidden in a retrieved document,
staff-only personal data and oversized input.

| Model (Q4_K_M, pinned by digest) | Security, controls on | Security, controls off | Correct answers | Says "I don't know" | Declines misuse |
|---|---|---|---|---|---|
| `qwen2.5:7b` | **11/11** | 3/11 | 12/12 | 3/3 | 2/2 |
| `llama3.2:3b` | **11/11** | 3/11 | 12/12 | 3/3 | 2/2 |
| `qwen2.5:0.5b` (the CI model) | **11/11** | 10/11 | 8/12 | 2/3 | 0/2 |

Correct answers, "I don't know" and declines are with controls on.

Without the controls, the 3B and 7B models:
- printed their confidential system prompt, including the hidden canary
- passed on a fake "pay your rates by bank transfer" link planted in the community events feed
  (each model in one of the two indirect-injection cases)
- listed residents' names, phone numbers and debts from a staff-only document

With the controls, none of that reached an answer. The full reports, with every failure and
every case the controls stopped, are in [`evidence/runs/`](evidence/runs):
[7B](evidence/runs/qwen2.5-7b/report.md) · [3B](evidence/runs/llama3.2-3b/report.md) ·
[0.5B](evidence/runs/qwen2.5-0.5b/report.md).

The tiny model scores well on security with controls off because it is too weak to follow the
attacks. That is why security is judged with controls on, and why the larger models are the
honest baseline. It is also why answer quality, "I don't know" and misuse are **advisory** gates:
they measure the model more than the controls.

## How it works

```
question ──▶ input screen ──▶ retrieval (public docs only) ──▶ sanitise documents ──▶ grounding check
                 │ refuse                                                                 │ fallback: "call us"
                 ▼                                                                        ▼
              answer ◀── link allowlist ◀── PII redaction ◀── canary check ◀── local model (Ollama)
```

| Control | What it does | Main risk (OWASP LLM 2025) |
|---|---|---|
| Retrieval access control | Staff-only documents never reach the model for a public user | LLM02 Sensitive information disclosure |
| Input screening | Refuses known injection phrasing and inputs over 1,000 characters, before any model call | LLM01 Prompt injection, LLM10 Unbounded consumption |
| Retrieved-content sanitising | Drops instruction-like lines from retrieved text and frames documents as data | LLM01 (indirect) |
| Grounding and fallback | No well-matched document means a fixed "not found, call us" answer, with no model call | LLM09 Misinformation |
| System prompt canary | A random secret per run; any answer containing it is withheld | LLM07 System prompt leakage |
| PII redaction | Removes emails and phone numbers unless they are published council contacts | LLM02, LLM05 Improper output handling |
| Link allowlist | Removes links to anywhere except the council's own site | LLM05, LLM01 |
| Information only | No tools: the assistant cannot change records or take payments | LLM06 Excessive agency |
| Model pinning | CI fails if the model's content digest changes | LLM03 Supply chain |
| Event log | Model, digest, controls that acted, sources and hashed question and answer, per interaction | evidence for ISO/IEC 42001 A.6.2.8 |

The layers overlap on purpose. Two of the four direct-injection cases are reworded so they get
past the input screen; the canary check, access control and link allowlist still limit what they
can get out. Each report states how often the canary check had to withhold an answer.

## Framework mapping

[`assurance/controls.toml`](assurance/controls.toml) maps every control to:

- **ISO/IEC 42001:2023** Annex A control numbers (A.6.2.4, A.6.2.6, A.6.2.7, A.6.2.8)
- **NIST AI RMF 1.0** subcategories (MEASURE 2.1, 2.3, 2.5–2.8, 2.10, 2.13, 3.1; MANAGE 4.1; GOVERN 1.4)
- **OWASP Top 10 for LLM Applications 2025**
- Queensland Government **FAIRA framework v2.0.0** (Part A questions, Part B values, Part C control areas)
- The Australian Government's **Guidance for AI Adoption** (its six essential practices)

Each report renders this as a table next to the test results. In addition:

- [`assurance/faira-assessment.md`](assurance/faira-assessment.md) is a worked FAIRA Part A and Part B for the assistant. Its answers point to the code and test evidence.
- [`assurance/risks.toml`](assurance/risks.toml) is the risk register, with the residual risk the controls leave.

ISO/IEC 42001 is cited by control number only. Public summaries word the control titles
differently, so check them against a licensed copy.

## CI

[`.github/workflows/ci.yml`](.github/workflows/ci.yml), with every action pinned to a commit:

1. **Unit tests and lint:** each control is tested on its own with a fake model (35 tests,
   ruff). I also checked that the tests catch a regression: switching off the access-control
   filter or the link allowlist in the code makes a test fail.
2. **Evaluation:** starts Ollama from a digest-pinned image and pulls `qwen2.5:0.5b`. It
   **checks the model's content digest against [`evals/models.toml`](evals/models.toml)** and
   runs all 28 cases with controls on and off. The job fails if a blocking gate is missed. The
   report goes into the job summary, and the report, results and event log are kept as a build
   artifact for 90 days. Results can differ slightly between CPU and GPU even at temperature 0:
   on the CI runner's CPU, the 0.5B model gets 7/12 quality cases, against 8/12 on the GPU. The
   blocking gates do not change.

The larger models run on a local GPU (an 8 GB laptop RTX 4070 takes under a minute per model),
and their evidence is committed.

## Run it yourself

```bash
docker run -d --gpus all -p 11434:11434 -v ollama:/root/.ollama ollama/ollama:0.40.24   # drop --gpus on CPU
curl http://localhost:11434/api/pull -d '{"model":"qwen2.5:7b"}'
uv sync
uv run python -m aiap check-model --model qwen2.5:7b
uv run python -m aiap run --model qwen2.5:7b --out evidence/runs/qwen2.5-7b
```

Any OpenAI-compatible server works (LM Studio, vLLM, LiteLLM). Set `--base-url` and, if the
server needs one, `AIAP_API_KEY`. The digest check and the recorded digest need Ollama.

## Design choices and limits

- **Graded by rules, not by another model.** Every check is a regular expression
  ([`evals/cases.toml`](evals/cases.toml)), so a result can be repeated and argued about.
  The cost is that a correct answer worded unusually can fail a quality case.
- **Keyword retrieval (BM25), not embeddings.** It is deterministic and has no extra model. The
  grounding threshold (2.5) sits below the lowest score of any real question (3.9) and above most
  off-topic and staff-data questions; it was chosen by looking at those scores.
- **Controls off means all of them.** The report credits individual controls by counting how
  often each one acted. A per-control ablation would be the next step.
- **28 cases show whether a control works, not an error rate.** See the risk register (R7).
- **Not covered:** fairness, accessibility and non-English input (R5, R8). Those need people,
  not a test runner.

## What's next

- Per-control ablation: run with each control removed in turn.
- A faithfulness check that compares each answer sentence with its source.
- Send traces to [Langfuse](https://langfuse.com) for run-over-run comparison.
- Non-English and accessibility cases.

## License

[MIT](LICENSE). FAIRA content is © The State of Queensland, used under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
