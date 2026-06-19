"""Build a standalone searchable web/index.html from knowledge/knowledge.json."""

from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_FILE = ROOT / "knowledge" / "knowledge.json"
WEB_FILE = ROOT / "web" / "index.html"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def build_html(entries: list[dict]) -> str:
    data = json.dumps(entries, ensure_ascii=False)
    title = "AKAS v2 Knowledge Base"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f7f8fa;
      --panel: #ffffff;
      --text: #1f2937;
      --muted: #667085;
      --line: #d8dde6;
      --accent: #0f766e;
      --accent-weak: #d9f3ef;
      --danger: #9f1239;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: Arial, "Microsoft YaHei", sans-serif;
      line-height: 1.5;
    }}
    header {{
      border-bottom: 1px solid var(--line);
      background: var(--panel);
      padding: 16px 24px;
    }}
    h1 {{
      margin: 0;
      font-size: 22px;
      font-weight: 700;
    }}
    .layout {{
      display: grid;
      grid-template-columns: 260px 1fr;
      min-height: calc(100vh - 65px);
    }}
    aside {{
      border-right: 1px solid var(--line);
      background: var(--panel);
      padding: 18px;
    }}
    main {{
      padding: 18px;
    }}
    .search {{
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 10px 12px;
      font-size: 15px;
      margin-bottom: 16px;
      background: #fff;
    }}
    .category {{
      display: block;
      width: 100%;
      border: 1px solid transparent;
      border-radius: 6px;
      background: transparent;
      color: var(--text);
      cursor: pointer;
      font-size: 14px;
      margin-bottom: 6px;
      padding: 8px 10px;
      text-align: left;
    }}
    .category.active {{
      background: var(--accent-weak);
      border-color: #99d8ce;
      color: #0d5f59;
      font-weight: 700;
    }}
    .entry {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      margin-bottom: 12px;
      overflow: hidden;
    }}
    .entry button.summary {{
      background: transparent;
      border: 0;
      color: var(--text);
      cursor: pointer;
      display: block;
      padding: 14px 16px;
      text-align: left;
      width: 100%;
    }}
    .meta {{
      color: var(--muted);
      font-size: 13px;
      margin-top: 4px;
    }}
    .tags {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 10px;
    }}
    .tag, .relation {{
      border-radius: 999px;
      display: inline-flex;
      font-size: 12px;
      padding: 3px 8px;
    }}
    .tag {{
      background: #edf2f7;
      color: #344054;
    }}
    .details {{
      border-top: 1px solid var(--line);
      display: none;
      padding: 14px 16px 16px;
    }}
    .entry.open .details {{
      display: block;
    }}
    .relation {{
      border: 1px solid #b6d9d5;
      background: #f0fbf9;
      color: var(--accent);
      cursor: pointer;
      margin: 4px 6px 0 0;
    }}
    .empty {{
      color: var(--muted);
      padding: 32px 0;
      text-align: center;
    }}
    @media (max-width: 760px) {{
      .layout {{ grid-template-columns: 1fr; }}
      aside {{ border-bottom: 1px solid var(--line); border-right: 0; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>AKAS v2 Knowledge Base</h1>
  </header>
  <div class="layout">
    <aside>
      <input id="search" class="search" type="search" placeholder="搜索 id / title / tags / content">
      <div id="categories"></div>
    </aside>
    <main>
      <div id="entries"></div>
    </main>
  </div>
  <script>
    const knowledge = {data};
    const state = {{ query: "", category: "all" }};
    const searchInput = document.getElementById("search");
    const categoriesEl = document.getElementById("categories");
    const entriesEl = document.getElementById("entries");

    function searchableText(entry) {{
      return [
        entry.id,
        entry.title,
        entry.summary,
        entry.content,
        entry.category,
        ...(entry.tags || [])
      ].join(" ").toLowerCase();
    }}

    function categories() {{
      return ["all", ...Array.from(new Set(knowledge.map(item => item.category))).sort()];
    }}

    function renderCategories() {{
      categoriesEl.innerHTML = "";
      categories().forEach(category => {{
        const button = document.createElement("button");
        button.className = "category" + (state.category === category ? " active" : "");
        button.textContent = category === "all" ? "All categories" : category;
        button.onclick = () => {{
          state.category = category;
          render();
        }};
        categoriesEl.appendChild(button);
      }});
    }}

    function relationButton(relation) {{
      const button = document.createElement("button");
      button.className = "relation";
      button.textContent = `${{relation.source}} → ${{relation.target}} (${{relation.type}})`;
      button.onclick = event => {{
        event.stopPropagation();
        state.query = relation.target;
        searchInput.value = relation.target;
        render();
      }};
      return button;
    }}

    function renderEntries() {{
      const query = state.query.trim().toLowerCase();
      const filtered = knowledge.filter(entry => {{
        const categoryMatch = state.category === "all" || entry.category === state.category;
        const queryMatch = !query || searchableText(entry).includes(query);
        return categoryMatch && queryMatch;
      }});

      entriesEl.innerHTML = "";
      if (!filtered.length) {{
        const empty = document.createElement("div");
        empty.className = "empty";
        empty.textContent = "No matching knowledge entries.";
        entriesEl.appendChild(empty);
        return;
      }}

      filtered.forEach(entry => {{
        const article = document.createElement("article");
        article.className = "entry";

        const summaryButton = document.createElement("button");
        summaryButton.className = "summary";
        summaryButton.innerHTML = `
          <strong>${{entry.id}} · ${{entry.title}}</strong>
          <div class="meta">${{entry.category}} · evidence=${{entry.evidence_level}} · confidence=${{entry.confidence}} · updated=${{entry.updated}}</div>
          <div class="tags">${{(entry.tags || []).map(tag => `<span class="tag">${{tag}}</span>`).join("")}}</div>
        `;
        summaryButton.onclick = () => article.classList.toggle("open");

        const details = document.createElement("div");
        details.className = "details";
        const content = document.createElement("p");
        content.textContent = entry.content;
        details.appendChild(content);

        const relationWrap = document.createElement("div");
        (entry.relations || []).forEach(relation => relationWrap.appendChild(relationButton(relation)));
        details.appendChild(relationWrap);

        article.appendChild(summaryButton);
        article.appendChild(details);
        entriesEl.appendChild(article);
      }});
    }}

    function render() {{
      renderCategories();
      renderEntries();
    }}

    searchInput.addEventListener("input", event => {{
      state.query = event.target.value;
      renderEntries();
    }});
    render();
  </script>
</body>
</html>
"""


def main() -> int:
    entries = load_json(KNOWLEDGE_FILE)
    WEB_FILE.write_text(build_html(entries), encoding="utf-8")
    print(f"Wrote {WEB_FILE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
