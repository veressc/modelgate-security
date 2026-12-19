![ModelGate pipeline](docs/pipeline.svg)

# ModelGate

Can a ticket router refuse an uncertain prediction and keep customer text out of audit logs? This local inference gateway trains a small text classifier and checks access, tenant boundaries and the model release before returning a queue.

[![CI](https://github.com/veressc/modelgate-security/actions/workflows/ci.yml/badge.svg)](https://github.com/veressc/modelgate-security/actions/workflows/ci.yml)
**Python 3.12–3.14** · CPU · Synthetic data · [Разбор проекта на русском](docs/LEARN_RU.md) · [Первый урок Python и Git](practice/START_RU.md)

## Results

The classifier learns from **36 synthetic English tickets** in three classes. An evaluation through the gateway separates safe routing from coverage.

| Check | Observed |
| --- | ---: |
| In-scope tickets routed automatically | 11 / 18 |
| Correct among routed tickets | 11 / 11 |
| In-scope tickets sent to review | 7 / 18 |
| Ambiguous or unrelated tickets sent to review | 6 / 6 |
| Demo policy checks passed | 8 / 8 |

The system covered **61.1%** of the in-scope set. The small curated sample cannot establish accuracy on real traffic.

[Reference run](docs/reference.json) · [Tests](tests) · [Source](modelgate)

## Run it locally

From the repository root in Windows PowerShell, with Python 3.12–3.14 installed

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m modelgate demo
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
~~~

<details>
<summary>Linux and macOS</summary>

~~~bash
python3 -m venv .venv
.venv/bin/python -m modelgate demo
.venv/bin/python -m unittest discover -s tests -v
~~~

</details>

### Route a sample ticket

~~~powershell
'{"tenant":"atlas","text":"Please send my payment receipt"}' | .\.venv\Scripts\python.exe -m modelgate route --as-user atlas-agent
~~~

~~~json
{"status": "routed", "queue": "atlas/billing"}
~~~

Try `"hello"` as the text. Too little evidence sends the ticket to review. The command writes minimal events to `artifacts/audit.jsonl`. The demo rebuilds the model and writes `artifacts/metrics.json`.

## Design decisions

- **Trust the approved release.** [The loader](modelgate/release.py) caps the model size, checks its SHA-256 digest against the trusted code release and parses those same bytes. [The classifier](modelgate/model.py) validates a data-only JSON schema.
- **Check the caller.** [The gateway](modelgate/gateway.py) checks a simulated identity, role, per-instance quota, input schema and tenant. A client cannot supply a destination queue.
- **Share preprocessing.** [The feature extractor](modelgate/features.py) filters contact-like fragments and limits supported text in training and serving. Multinomial Naive Bayes uses Laplace smoothing.
- **Abstain on weak evidence.** Routing requires two distinct known words and a model score of at least 0.80. Audit events contain time, status and a fixed reason code. Failure to record a decision stops its release.

## Where the demo ends

The CLI identity flag simulates an upstream login. The quota resets with each gateway instance. The digest assumes trusted source code. Contact filtering is heuristic, and the score is uncalibrated. See the [threat model and practice tasks](docs/LEARN_RU.md) before changing any policy.

## Explore the collection

[01 · OrderStream](https://github.com/veressc/orderstream-ml) · [02 · ModelGate](https://github.com/veressc/modelgate-security) · [03 · TinyLM Ops](https://github.com/veressc/tinylm-ops)
