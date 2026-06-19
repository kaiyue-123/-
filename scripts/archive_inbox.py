"""Archive processed inbox content and reset inbox/incoming.md."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INBOX_FILE = ROOT / "inbox" / "incoming.md"
QUEUE_FILE = ROOT / "task_queue.json"
ARCHIVE_DIR = ROOT / "archive" / "inbox"
PLACEHOLDER_TEXT = "在此处输入自然语言知识，系统将自动入库"


def read_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Missing inbox file: {path}")
    return path.read_text(encoding="utf-8").strip()


def load_queue_summary() -> dict:
    if not QUEUE_FILE.exists():
        return {"tasks": 0, "applied_candidates": 0, "review_required": 0}
    queue = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    tasks = queue.get("tasks", [])
    return {
        "tasks": len(tasks),
        "applied_candidates": sum(1 for task in tasks if not task.get("requires_review")),
        "review_required": sum(1 for task in tasks if task.get("requires_review")),
    }


def build_archive(text: str) -> tuple[Path, str]:
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive_path = ARCHIVE_DIR / f"{timestamp}-{digest}.md"
    summary = load_queue_summary()
    archive_text = (
        "---\n"
        f"archived_at: {timestamp}\n"
        f"source: inbox/incoming.md\n"
        f"sha1: {digest}\n"
        f"tasks: {summary['tasks']}\n"
        f"applied_candidates: {summary['applied_candidates']}\n"
        f"review_required: {summary['review_required']}\n"
        "---\n\n"
        f"{text}\n"
    )
    return archive_path, archive_text


def reset_queue() -> None:
    payload = {
        "schema_version": 1,
        "source": "inbox/incoming.md",
        "tasks": [],
    }
    QUEUE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep-inbox", action="store_true", help="Archive without resetting inbox/incoming.md")
    args = parser.parse_args()

    text = read_text(INBOX_FILE)
    if not text or text == PLACEHOLDER_TEXT:
        print("Inbox is empty; nothing to archive.")
        return 0

    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    archive_path, archive_text = build_archive(text)
    archive_path.write_text(archive_text, encoding="utf-8")

    if not args.keep_inbox:
        INBOX_FILE.write_text(PLACEHOLDER_TEXT + "\n", encoding="utf-8")
        reset_queue()

    print(f"Archived inbox to {archive_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
