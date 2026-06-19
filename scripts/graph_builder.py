"""Build graph/edges.json from knowledge relations."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_FILE = ROOT / "knowledge" / "knowledge.json"
NODES_FILE = ROOT / "graph" / "nodes.json"
EDGES_FILE = ROOT / "graph" / "edges.json"


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def relation_to_edge(relation: dict) -> dict:
    source = relation.get("source")
    target = relation.get("target")
    relation_type = relation.get("type")
    if not source or not target or not relation_type:
        raise ValueError(f"Invalid relation: {relation}")
    return {
        "source": str(source),
        "target": str(target),
        "type": str(relation_type),
    }


def main() -> int:
    entries = load_json(KNOWLEDGE_FILE, [])
    nodes = load_json(NODES_FILE, [])
    node_by_id = {node["id"]: node for node in nodes if "id" in node}
    edge_by_key: dict[tuple[str, str, str], dict] = {}

    for entry in entries:
        for relation in entry.get("relations", []):
            edge = relation_to_edge(relation)
            key = (edge["source"], edge["target"], edge["type"])
            edge_by_key[key] = edge
            for node_id in (edge["source"], edge["target"]):
                node_by_id.setdefault(
                    node_id,
                    {
                        "id": node_id,
                        "label": node_id,
                        "type": "unknown",
                    },
                )

    edges = [edge_by_key[key] for key in sorted(edge_by_key)]
    merged_nodes = [node_by_id[key] for key in sorted(node_by_id)]
    save_json(EDGES_FILE, edges)
    save_json(NODES_FILE, merged_nodes)
    print(f"Wrote {len(edges)} edge(s) and {len(merged_nodes)} node(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
