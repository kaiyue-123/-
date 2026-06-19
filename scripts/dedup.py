"""Keyword duplicate and similarity checks for knowledge/knowledge.json."""

from __future__ import annotations

import json
import re
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_FILE = ROOT / "knowledge" / "knowledge.json"
QUEUE_FILE = ROOT / "task_queue.json"


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def tokens_for(entry: dict) -> set[str]:
    fields = [
        str(entry.get("id", "")),
        str(entry.get("title", "")),
        str(entry.get("category", "")),
        str(entry.get("summary", "")),
        str(entry.get("content", "")),
        " ".join(entry.get("tags", [])),
    ]
    text = " ".join(fields).lower()
    tokens = set(re.findall(r"[a-z0-9][a-z0-9+_.-]{1,}", text))
    tokens.update(tag.lower() for tag in entry.get("tags", []) if isinstance(tag, str))
    return tokens


def similarity(left: dict, right: dict) -> float:
    left_tokens = tokens_for(left)
    right_tokens = tokens_for(right)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / min(len(left_tokens), len(right_tokens))


def report_internal_matches(entries: list[dict]) -> tuple[list[str], list[str]]:
    duplicates: list[str] = []
    similar: list[str] = []
    seen_ids: set[str] = set()
    seen_titles: dict[str, str] = {}

    for entry in entries:
        entry_id = entry.get("id")
        title_key = str(entry.get("title", "")).strip().lower()
        if entry_id in seen_ids:
            duplicates.append(f"Duplicate id: {entry_id}")
        seen_ids.add(entry_id)
        if title_key in seen_titles:
            duplicates.append(f"Duplicate title: {entry.get('title')} ({seen_titles[title_key]}, {entry_id})")
        seen_titles[title_key] = str(entry_id)

    for left, right in combinations(entries, 2):
        score = similarity(left, right)
        if score >= 0.65:
            similar.append(f"{left.get('id')} ~ {right.get('id')} keyword_similarity={score:.2f}")

    return duplicates, similar


def report_task_matches(entries: list[dict]) -> list[str]:
    queue = load_json(QUEUE_FILE, {"tasks": []})
    messages: list[str] = []
    for task in queue.get("tasks", []):
        entry = task.get("entry", {})
        if not entry:
            continue
        for existing in entries:
            if entry.get("id") == existing.get("id"):
                messages.append(f"Queued task duplicates existing id: {entry.get('id')}")
                continue
            score = similarity(entry, existing)
            if score >= 0.65:
                messages.append(f"Queued {entry.get('id')} similar to {existing.get('id')} keyword_similarity={score:.2f}")
    return messages


def main() -> int:
    entries = load_json(KNOWLEDGE_FILE, [])
    duplicates, similar = report_internal_matches(entries)
    task_matches = report_task_matches(entries)

    if duplicates:
        print("Duplicate knowledge entries detected:")
        for message in duplicates:
            print(f"- {message}")
        return 1

    if similar or task_matches:
        print("Similar knowledge entries detected:")
        for message in similar + task_matches:
            print(f"- {message}")
    else:
        print("No duplicate or similar knowledge entries detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
