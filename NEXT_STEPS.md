# Where we are / what to run next

Last updated: 24 Nov 2026. If work stops (Claude or Groq limits), pick up from the first unticked step.
Run everything from `C:\Users\aritr\PycharmProjects\uc-discovery-engine` with the `.venv` active.

## Done
- [x] 1 Collect: 7,661 raw posts (Play 2,800 · App Store 1,000 · Reddit 2,351 via Arctic Shift · YouTube 1,510)
- [x] 2 Clean: 6,428 posts kept, 129 with contact details masked
- [x] 3 Discover: 14 draft themes (`data/codebook_draft.md`)
- [x] 4 Human check: Aritra reviewed; final codebook = 12 themes (`data/codebook.json`), corrections in `data/corrections.csv`

## Next
- [x] 5–6 Tag posts (done on Colab, 26 Nov: 1,000 tagged, 432 relevant): `python -m engine.label`
  - Uses `UC_LABEL_MAX=1000`, `UC_LABEL_BATCH=10` from `.env`.
  - Safe to stop and re-run at any time: finished labels are cached in `data/llm_labels.jsonl`;
    tone / who-do-I-call results are reused from `data/labelled_partial.parquet`.
  - Who-do-I-call runs on Reddit only (`UC_WDIC_SOURCES=reddit` in `.env`): store and YouTube reviews rate a
    past service and don't ask for providers (Aritra's choice, 25 Nov).
  - If Groq's daily limit is hit, it stops by itself and prints when to run it again.
- [x] 7 Rank (26 Nov; repeat link changed to lift, see corrections.csv): `python -m engine.score`, then `python -m engine.export`
- [x] Commit and push: run_log.json, labelled.parquet, scores.json, scored.parquet, data/posts (never .env, data/raw, llm_labels.jsonl)
- [ ] 8 Check the AI: golden set made (20 posts). Aritra tags them in the Golden Set Tagging page
      (https://claude.ai/artifact/GyNcu3c7z42Z7zZ2xvQpMa); Claude then writes `data/golden_set_labelled.csv` → `python -m engine.validate golden-score` → `python -m engine.validate bertopic`
- [ ] Publish the dashboard on Streamlit Community Cloud (needs Aritra's account and GROQ_API_KEY in app secrets)

## Later
- Top up Reddit for bangalore, mumbai, pune, gurgaon (no UC-mention posts yet). Merge into the existing file; don't overwrite it.
