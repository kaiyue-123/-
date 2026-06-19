"""Validate AKAS v2 knowledge and graph data."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_FILE = ROOT / "knowledge" / "knowledge.json"
NODES_FILE = ROOT / "graph" / "nodes.json"
EDGES_FILE = ROOT / "graph" / "edges.json"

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


def load_json(path: Path):
    if not path.exists():
        raise FileNotFoundError(f"Missing required file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_knowledge(entries: list[dict]) -> list[str]:
    errors: list[str] = []
    seen_ids: set[str] = set()

    for index, entry in enumerate(entries):
        entry_id = entry.get("id", f"<entry {index}>")
        missing = sorted(REQUIRED_FIELDS - set(entry))
        if missing:
            errors.append(f"{entry_id}: missing fields: {', '.join(missing)}")

        if entry.get("id") in seen_ids:
            errors.append(f"{entry_id}: duplicate id")
        seen_ids.add(entry.get("id"))

        if not isinstance(entry.get("tags"), list) or not entry.get("tags"):
            errors.append(f"{entry_id}: tags must be a non-empty list")

        relations = entry.get("relations")
        if not isinstance(relations, list) or not relations:
            errors.append(f"{entry_id}: relations must be a non-empty list")
        else:
            for relation in relations:
                if not all(relation.get(key) for key in ("source", "target", "type")):
                    errors.append(f"{entry_id}: relation must include source, target, and type")

        try:
            confidence = float(entry.get("confidence"))
        except (TypeError, ValueError):
            errors.append(f"{entry_id}: confidence must be numeric")
        else:
            if confidence > 1:
                errors.append(f"{entry_id}: confidence must be <= 1")
            if confidence < 0:
                errors.append(f"{entry_id}: confidence must be >= 0")

        is_failure = entry.get("type") == "failure_mode" or str(entry_id).startswith("FAIL-")
        if is_failure and not entry.get("evidence_level"):
            errors.append(f"{entry_id}: failure mechanisms must include evidence_level")

    return errors


def validate_graph(nodes: list[dict], edges: list[dict]) -> list[str]:
    errors: list[str] = []
    node_ids = {node.get("id") for node in nodes}
    if len(node_ids) != len(nodes):
        errors.append("graph/nodes.json contains duplicate node ids")

    for edge in edges:
        for endpoint in ("source", "target"):
            if not edge.get(endpoint):
                errors.append(f"graph edge missing {endpoint}: {edge}")
            elif edge.get(endpoint) not in node_ids:
                errors.append(f"graph edge endpoint missing node: {edge.get(endpoint)}")
        if not edge.get("type"):
            errors.append(f"graph edge missing type: {edge}")
    return errors


def main() -> int:
    entries = load_json(KNOWLEDGE_FILE)
    nodes = load_json(NODES_FILE)
    edges = load_json(EDGES_FILE)

    errors = validate_knowledge(entries) + validate_graph(nodes, edges)
    if errors:
        print("Validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print("Validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
