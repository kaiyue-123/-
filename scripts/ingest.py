"""Convert inbox/incoming.md into task_queue.json."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INBOX_FILE = ROOT / "inbox" / "incoming.md"
QUEUE_FILE = ROOT / "task_queue.json"
PLACEHOLDER_TEXT = "在此处输入自然语言知识，系统将自动入库"


def read_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Missing inbox file: {path}")
    return path.read_text(encoding="utf-8").strip()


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


def build_task(text: str) -> dict:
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
        "requires_review": operation == "review" or not relations,
        "entry": entry,
    }


def main() -> int:
    text = read_text(INBOX_FILE)
    tasks = [] if not text or text == PLACEHOLDER_TEXT else [build_task(text)]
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
