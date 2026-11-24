# UC repeat-booking discovery engine

Public-feedback discovery engine for the Urban Company PM case study.
Goal metric: share of customers who complete another core-category booking within 90 days of a completed
booking (InstaHelp excluded).

```
collect -> clean -> discover (BERTopic + LLM, human-reviewed codebook) -> label -> 3 views -> score -> validate -> dashboard
```

## Run
```bash
pip install -r requirements-pipeline.txt
export GROQ_API_KEY=...                 # default provider; or UC_LLM_PROVIDER=xai + XAI_API_KEY; never commit keys
python -m engine.collect --all          # data/raw/*.jsonl
python -m engine.clean                  # data/clean.parquet + clean_log.json
python -m engine.export                 # data/posts/<source>/posts.csv (committed, for anyone to audit)
python -m engine.discover               # data/codebook_draft.md  <- REVIEW, then save as data/codebook.json
python -m engine.label                  # data/labelled.parquet
python -m engine.score                  # data/scores.json
python -m engine.validate golden-make   # data/golden_set_to_label.csv -> hand-label -> golden_set_labelled.csv
python -m engine.validate golden-score
python -m engine.validate bertopic
streamlit run app.py
```

Corrections to AI output go in `data/corrections.csv` (id, stage, field, ai_value, corrected_value, why, corrected_by, date).

## Settings (.env, never committed)
| Variable | Default | What it does |
|---|---|---|
| `UC_LLM_PROVIDER` | `groq` | `groq`, `xai` or `anthropic` |
| `GROQ_API_KEY` / `XAI_API_KEY` / `ANTHROPIC_API_KEY` | | key for the chosen provider |
| `UC_MODEL` | `llama-3.1-8b-instant` (groq) | model used for labelling |
| `UC_MODEL_DISCOVERY` | `llama-3.3-70b-versatile` (groq) | model used for theme discovery |
| `UC_LABEL_MAX` | `0` (all) | label only a balanced subset, e.g. `1000` = ~1/3 per view |
| `UC_LABEL_BATCH` | `1` | posts per LLM request; `10` saves most tokens on free tiers |
| `UC_LLM_WORKERS` | `3` | parallel requests |
| `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` | | only if Reddit refuses anonymous requests |

Labels are saved to `data/llm_labels.jsonl` as they arrive; re-running `python -m engine.label` resumes.
