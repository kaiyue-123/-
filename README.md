# AKAS v2

Autonomous Knowledge Agent System for a material knowledge base.

## Fast Workflow

1. Use `prompts/chatgpt_one_click_ingest.md` in ChatGPT.
2. Paste ChatGPT's `FILE: knowledge.json PATCH` output into `inbox/incoming.md`.
3. Run the local pipeline or push to GitHub.
4. Review generated changes and commit.

Local pipeline:

```powershell
python scripts/ingest.py
python scripts/dedup.py
python scripts/updater.py
python scripts/graph_builder.py
python scripts/validator.py
python scripts/build_web.py
python scripts/archive_inbox.py
```

GitHub setup and operating details are in `docs/CHATGPT_CODEX_GITHUB_WORKFLOW.md`.

## Data Rules

- `knowledge/knowledge.json` is the only source of truth.
- `inbox/incoming.md` is a temporary transfer buffer.
- `archive/inbox/` preserves processed inbox content.
- Generated web index is `web/index.html`.
