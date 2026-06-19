# AKAS v2 ChatGPT / Codex / GitHub Workflow

## Objective

Use ChatGPT as the material-analysis interface, GitHub as the shared source of record, and Codex or GitHub Actions as the executor that updates `knowledge/knowledge.json`, graph files, the offline web index, and the inbox archive.

## Operating Model

1. ChatGPT analyzes a material question and outputs a strict AKAS patch.
2. The patch is pasted into `inbox/incoming.md`.
3. Codex or GitHub Actions runs the pipeline.
4. The pipeline parses the inbox, checks duplicate risk, applies valid add/update tasks, rebuilds graph and web artifacts, validates data, archives the original inbox, and commits generated changes.

`knowledge/knowledge.json` remains the only source of truth. `inbox/incoming.md` is only a transfer buffer.

## Local Commands

Run the full local pipeline:

```powershell
python scripts/ingest.py
python scripts/dedup.py
python scripts/updater.py
python scripts/graph_builder.py
python scripts/validator.py
python scripts/build_web.py
python scripts/archive_inbox.py
```

Commit after review:

```powershell
git add knowledge graph web task_queue.json archive inbox
git commit -m "chore: ingest AKAS knowledge update"
```

## GitHub Setup

This local repository currently needs a remote before it can push to GitHub:

```powershell
git remote add origin https://github.com/<owner>/<repo>.git
git branch -M main
git push -u origin main
```

GitHub Actions needs repository write permission:

1. Open repository settings.
2. Go to Actions > General.
3. Set Workflow permissions to `Read and write permissions`.
4. Save.

After that, pushing changes under `inbox/` or `knowledge/` will run `.github/workflows/pipeline.yml`. You can also run it manually from the Actions tab because `workflow_dispatch` is enabled.

## Recommended ChatGPT Command

Paste the prompt from `prompts/chatgpt_one_click_ingest.md` into ChatGPT, then provide the material question and the current `knowledge/knowledge.json` if you want stronger duplicate detection.

The output must be pasted into `inbox/incoming.md` exactly as returned. Do not paste free-form explanations if you want automatic ingestion.

## Failure Behavior

- Plain natural language in `inbox/incoming.md` becomes a review-only task and will not update `knowledge.json`.
- Patch entries with `evidence_level: needs_review` are not applied automatically.
- Patch entries without relations are not applied automatically.
- Validation failure stops the pipeline before archive and commit.

