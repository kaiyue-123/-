"""Apply add/update tasks from task_queue.json to knowledge/knowledge.json."""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_FILE = ROOT / "knowledge" / "knowledge.json"
QUEUE_FILE = ROOT / "task_queue.json"

REQUIRED_FIELDS = {
    "id",
    "type",
    "title",
    "category",
    "tags",
    "summary",
    "content",
    "relations",
    "evidence_level",
    "confidence",
    "updated",
}


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def validate_entry(entry: dict) -> None:
    missing = sorted(REQUIRED_FIELDS - set(entry))
    if missing:
        raise ValueError(f"Entry {entry.get('id', '<missing id>')} missing fields: {', '.join(missing)}")
    if not isinstance(entry["tags"], list) or not entry["tags"]:
        raise ValueError(f"Entry {entry['id']} must have at least one tag")
    if not isinstance(entry["relations"], list) or not entry["relations"]:
        raise ValueError(f"Entry {entry['id']} must have at least one relation")
    confidence = float(entry["confidence"])
    if confidence < 0 or confidence > 1:
        raise ValueError(f"Entry {entry['id']} confidence must be between 0 and 1")


def apply_task(entries: list[dict], task: dict) -> bool:
    operation = task.get("operation")
    if operation not in {"add", "update"}:
        print(f"Skipping unsupported task operation: {operation}")
        return False

    if task.get("requires_review"):
        print(f"Skipping task requiring review: {task.get('entry', {}).get('id', '<unknown>')}")
        return False

    entry = task.get("entry")
    if not isinstance(entry, dict):
        raise ValueError("Task is missing entry object")
    entry.setdefault("updated", date.today().isoformat())
    validate_entry(entry)

    index_by_id = {item["id"]: idx for idx, item in enumerate(entries)}
    entry_id = entry["id"]

    if operation == "add":
        if entry_id in index_by_id:
            print(f"Skipping add for existing id: {entry_id}")
            return False
        entries.append(entry)
        print(f"Added knowledge entry: {entry_id}")
        return True

    if entry_id not in index_by_id:
        raise ValueError(f"Cannot update missing knowledge entry: {entry_id}")
    entries[index_by_id[entry_id]] = entry
    print(f"Updated knowledge entry: {entry_id}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", default=str(QUEUE_FILE), help="Path to task queue JSON")
    args = parser.parse_args()

    entries = load_json(KNOWLEDGE_FILE, [])
    queue = load_json(Path(args.queue), {"tasks": []})
    changed = False

    for task in queue.get("tasks", []):
        changed = apply_task(entries, task) or changed

    if changed:
        entries.sort(key=lambda item: item["id"])
        save_json(KNOWLEDGE_FILE, entries)
        print(f"Saved {KNOWLEDGE_FILE.relative_to(ROOT)}")
    else:
        print("No knowledge updates applied.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
