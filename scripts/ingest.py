"""Convert inbox/incoming.md into task_queue.json.

Supported inputs:
- Plain natural language notes, which are queued for review only.
- ChatGPT generated JSON patches in either of these forms:
  {"add_or_update": [{...}]}
  {"decision": "NEW|UPDATE", "data": {...}}
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INBOX_FILE = ROOT / "inbox" / "incoming.md"
KNOWLEDGE_FILE = ROOT / "knowledge" / "knowledge.json"
QUEUE_FILE = ROOT / "task_queue.json"
PLACEHOLDER_TEXT = "在此处输入自然语言知识，系统将自动入库"
CATEGORY_TYPE = {
    "CHEM": "concept",
    "MAT": "material",
    "IF": "interface",
    "FAIL": "failure_mode",
    "ENG": "engineering",
    "PROB": "problem",
}


def read_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Missing inbox file: {path}")
    return path.read_text(encoding="utf-8").strip()


def load_existing_ids() -> set[str]:
    if not KNOWLEDGE_FILE.exists():
        return set()
    entries = json.loads(KNOWLEDGE_FILE.read_text(encoding="utf-8"))
    return {entry["id"] for entry in entries if isinstance(entry, dict) and "id" in entry}


def parse_key_value_lines(text: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower().replace(" ", "_")
        value = value.strip()
        if key and value:
            parsed[key] = value
    return parsed


def parse_relations(raw: str | None) -> list[dict[str, str]]:
    if not raw:
        return []
    relations: list[dict[str, str]] = []
    for item in re.split(r"[;\n]+", raw):
        item = item.strip()
        if not item:
            continue
        match = re.match(r"(?P<source>[^-:]+)->(?P<target>[^:]+):(?P<type>.+)", item)
        if not match:
            continue
        relations.append(
            {
                "source": match.group("source").strip(),
                "target": match.group("target").strip(),
                "type": match.group("type").strip(),
            }
        )
    return relations


def extract_json_payload(text: str):
    stripped = text.strip()
    if stripped.startswith("FILE:") or stripped.startswith("PATCH"):
        first_brace = stripped.find("{")
        first_bracket = stripped.find("[")
        candidates = [idx for idx in (first_brace, first_bracket) if idx >= 0]
        if candidates:
            stripped = stripped[min(candidates) :]

    for start_char, end_char in (("{", "}"), ("[", "]")):
        start = stripped.find(start_char)
        end = stripped.rfind(end_char)
        if start >= 0 and end > start:
            candidate = stripped[start : end + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue
    return None


def infer_tags(text: str) -> list[str]:
    known_terms = ["PEO", "LiTFSI", "H2O", "S2-", "P-O", "SEBS", "Ka"]
    tags = [term for term in known_terms if term.lower() in text.lower()]
    if tags:
        return tags

    words = re.findall(r"[A-Za-z][A-Za-z0-9+-]{1,}", text)
    unique: list[str] = []
    for word in words:
        normalized = word.strip()
        if normalized.lower() not in {item.lower() for item in unique}:
            unique.append(normalized)
        if len(unique) >= 5:
            break
    return unique or ["inbox"]


def stable_inbox_id(text: str) -> str:
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:8].upper()
    return f"INBOX-{digest}"


def normalize_relations(entry_id: str, raw_relations) -> list[dict[str, str]]:
    if not isinstance(raw_relations, list):
        return []

    relations: list[dict[str, str]] = []
    for relation in raw_relations:
        if isinstance(relation, dict):
            source = relation.get("source")
            target = relation.get("target")
            relation_type = relation.get("type")
            if source and target and relation_type:
                relations.append(
                    {
                        "source": str(source),
                        "target": str(target),
                        "type": str(relation_type),
                    }
                )
            continue

        if isinstance(relation, str) and relation.strip():
            relations.append(
                {
                    "source": entry_id,
                    "target": relation.strip(),
                    "type": "related_to",
                }
            )
    return relations


def normalize_entry(raw_entry: dict) -> dict:
    entry = dict(raw_entry)
    entry_id = str(entry.get("id") or stable_inbox_id(json.dumps(raw_entry, ensure_ascii=False)))
    category = str(entry.get("category", "inbox"))
    category_key = category.upper()

    tags = entry.get("tags") or []
    if isinstance(tags, str):
        tags = [tag.strip() for tag in tags.split(",") if tag.strip()]

    searchable_text = " ".join(str(entry.get(key, "")) for key in ("title", "summary", "content"))
    return {
        "id": entry_id,
        "type": entry.get("type") or CATEGORY_TYPE.get(category_key, "knowledge"),
        "title": entry.get("title") or entry_id,
        "category": category,
        "tags": tags or infer_tags(searchable_text),
        "summary": entry.get("summary") or entry.get("title") or entry_id,
        "content": entry.get("content") or entry.get("summary") or entry.get("title") or "",
        "relations": normalize_relations(entry_id, entry.get("relations")),
        "evidence_level": entry.get("evidence_level", "needs_review"),
        "confidence": float(entry.get("confidence", 0)),
        "updated": entry.get("updated", date.today().isoformat()),
    }


def task_for_entry(entry: dict, existing_ids: set[str], source: str, operation_hint: str | None = None) -> dict:
    operation = operation_hint or ("update" if entry["id"] in existing_ids else "add")
    if operation not in {"add", "update"}:
        operation = "update" if entry["id"] in existing_ids else "add"
    return {
        "operation": operation,
        "source": source,
        "requires_review": not bool(entry["relations"]) or entry["evidence_level"] == "needs_review",
        "entry": entry,
    }


def tasks_from_json_payload(payload) -> list[dict]:
    existing_ids = load_existing_ids()
    source = str(INBOX_FILE.relative_to(ROOT))

    if isinstance(payload, dict) and isinstance(payload.get("add_or_update"), list):
        tasks = []
        for raw_entry in payload["add_or_update"]:
            if isinstance(raw_entry, dict):
                tasks.append(task_for_entry(normalize_entry(raw_entry), existing_ids, source))
        return tasks

    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        entry = normalize_entry(payload["data"])
        decision = str(payload.get("decision", "")).lower()
        operation_hint = {"new": "add", "add": "add", "update": "update"}.get(decision)
        task = task_for_entry(entry, existing_ids, source, operation_hint=operation_hint)
        task["reasoning"] = payload.get("reasoning", {})
        return [task]

    if isinstance(payload, list):
        return tasks_from_json_payload({"add_or_update": payload})

    return []


def build_review_task(text: str) -> dict:
    parsed = parse_key_value_lines(text)
    operation = parsed.get("operation", parsed.get("op", "review")).lower()
    if operation not in {"add", "update"}:
        operation = "review"

    relations = parse_relations(parsed.get("relations"))
    entry_id = parsed.get("id") or stable_inbox_id(text)
    title = parsed.get("title") or text.splitlines()[0][:80]
    summary = parsed.get("summary") or title
    content = parsed.get("content") or text
    tags = [tag.strip() for tag in parsed.get("tags", "").split(",") if tag.strip()]

    entry = {
        "id": entry_id,
        "type": parsed.get("type", "inbox_note"),
        "title": title,
        "category": parsed.get("category", "inbox"),
        "tags": tags or infer_tags(text),
        "summary": summary,
        "content": content,
        "relations": relations,
        "evidence_level": parsed.get("evidence_level", "needs_review"),
        "confidence": float(parsed.get("confidence", "0")),
        "updated": parsed.get("updated", date.today().isoformat()),
    }

    return {
        "operation": operation,
        "source": str(INBOX_FILE.relative_to(ROOT)),
        "requires_review": True,
        "entry": entry,
    }


def main() -> int:
    text = read_text(INBOX_FILE)
    if not text or text == PLACEHOLDER_TEXT:
        tasks = []
    else:
        payload = extract_json_payload(text)
        tasks = tasks_from_json_payload(payload) if payload is not None else [build_review_task(text)]

    payload = {
        "schema_version": 1,
        "source": str(INBOX_FILE.relative_to(ROOT)),
        "tasks": tasks,
    }
    QUEUE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(tasks)} task(s) to {QUEUE_FILE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
