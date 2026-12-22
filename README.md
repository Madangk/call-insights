# Call Insights

An AI pipeline that turns **sales call transcripts into structured deal intelligence**. Claude reads each call and records MEDDPICC scores with evidence, pains, objections, competitors, dated next steps, risks and buyer sentiment, all in a strict schema. The calls are then rolled up into deal health over time, and an **evaluation harness** measures how accurate the extraction is against hand-labelled answers.

Built by **Madan Gopal Koushik**, Senior Enterprise Account Executive, with AI coding tools.

![Call insights report on sample transcripts](docs/report.png)

*Fictional transcripts. Full report: [`examples/output/report.html`](examples/output/report.html) · evaluation: [`examples/output/eval.md`](examples/output/eval.md)*

---

## Why I built it

Call recorders capture everything, but deal reviews still run on the seller's memory. What a manager actually needs is: did we confirm the economic buyer, is there a dated next step, did a new competitor show up, and is this deal getting healthier or just getting older? This turns every call into those answers, the same way every time, and shows its evidence.

It also takes the AI part seriously. The output is schema-validated, retried if invalid, and **measured**: you can't improve an extraction prompt you can't score.

## Try it

You need [Python 3.9+](https://www.python.org/downloads/). The demo needs no packages and no API key.

```bash
git clone https://github.com/Madangk/call-insights
cd call-insights
python insights.py          # deal report from the example extractions
python insights.py eval     # score extractions against the hand labels
```

```
5 calls, 3 deals (example extractions (illustrative, not model output))
  Bluepeak Lending     Early or at risk  MEDDPICC 7 -> 9/24  | No access to the economic buyer after 2 calls (+4 more)
  Kestrel Commerce     Developing        MEDDPICC 13/24  | Paper process (security, legal, procurement) not mapped (+1 more)
  Northwind Payments   Strong            MEDDPICC 11 -> 21/24
```

**Run it live with Claude:**

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...            # your key
python insights.py --live --save-extractions my_extractions
python insights.py eval --extractions my_extractions   # measure the live model against the labels
```

Use `--transcripts your_folder` for your own calls. Each `.txt` needs `CALL:`, `DEAL:` and `DATE:` header lines (see [`examples/transcripts`](examples/transcripts)). The model defaults to `claude-sonnet-5-5`. Change it with `--model` or the `CALL_INSIGHTS_MODEL` variable.

> **About the demo data:** the example extractions in `examples/extractions` were written for this repo so the demo runs without an API key. They follow the exact schema the model returns, and include a few deliberate disagreements with the labels so the evaluation has something to show. The evaluation numbers above describe those examples, **not** the accuracy of any model. Run `--live` and then `eval` to measure a real model.

## How it works

```mermaid
flowchart LR
    A[Transcripts] --> B[Claude Messages API<br/>forced tool use + JSON schema]
    B --> C{Valid?}
    C -->|no| B
    C -->|yes| D[Call extractions]
    D --> E[Deal roll-up<br/>MEDDPICC over time + risk rules]
    E --> F[report.html]
    D --> G[Eval harness<br/>vs hand labels]
    G --> H[eval.md]
```

- **Structured output:** the extraction schema is passed to Claude as a tool's `input_schema`, and `tool_choice` forces that tool, so the reply is always JSON in that shape. Every field has a description, enums constrain categories, and MEDDPICC scores are integers 0 to 3 with a defined scale.
- **Validation and retry:** each extraction is validated (required fields, score ranges, enums) and retried once if it fails.
- **Grounding rules:** the system prompt tells the model to extract only what the transcript shows, to give evidence for each score, and to give a next step a date only if one was agreed.
- **Deal roll-up:** calls are grouped by deal and date. On top of the model's own risk notes, fixed rules flag the same problems every time: no economic buyer after two calls, no dated next step, an unmapped paper process, no champion, negative sentiment, a new competitor, or a falling score.
- **Evaluation:** per call, it measures MEDDPICC exact-match and within-1 accuracy, precision, recall and F1 for competitors and objection categories, whether a dated next step was detected, and sentiment. It lists every disagreement so you can see where the prompt needs work.

| Path | What it does |
|---|---|
| `call_insights/schema.py` | The extraction schema, validator and competitor normalisation |
| `call_insights/extract.py` | Transcript parsing, the exact API request, live (Claude) and saved extractors |
| `call_insights/rollup.py` | Deal health over time, risk rules, themes across deals |
| `call_insights/evals.py` | The evaluation harness and its markdown report |
| `call_insights/report.py` | The HTML report: MEDDPICC heatmap per deal with evidence on hover |
| `examples/` | 5 fictional transcripts across 3 deals, hand labels, example extractions |
| `tests/` | 14 tests. A fake client tests the request, parsing and retry logic, and a mocked-HTTP test runs the real Anthropic SDK end to end, with no key or network needed |

## Related

- [meddpicc-deal-kit](https://github.com/Madangk/meddpicc-deal-kit): the scoring scale and question bank used here
- [gtm-mcp-server](https://github.com/Madangk/gtm-mcp-server): MEDDPICC scoring as a tool Claude can call
- [pipeline-analytics](https://github.com/Madangk/pipeline-analytics) · [deal-desk](https://github.com/Madangk/deal-desk) · [territory-planner](https://github.com/Madangk/territory-planner) · [sales-capacity-model](https://github.com/Madangk/sales-capacity-model)

📫 [LinkedIn](https://www.linkedin.com/in/madankoushik/) · 🌐 [Portfolio](https://madangk.github.io/madankoushikportfolio/)
