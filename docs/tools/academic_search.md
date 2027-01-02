---
title: Academic Search
summary: Search academic papers via OpenAlex and arXiv
---

# Academic Search

The `academics` namespace provides academic paper search across multiple engines.
The engines and unified dispatcher are implemented in the standalone
[`polyseek`](https://github.com/Oaklight/polyseek) package (`polyseek.academics`);
the Hub keeps the `toolregistry_hub.academics` import paths and the
`academics-search` / `academics-list_engines` tool names as a thin wrapper.

Install the optional extra to use academic search:

```bash
pip install toolregistry-hub[polyseek]   # or toolregistry-hub[academics]
```

## Engines

| Engine | Source | Auth Required | Free Tier |
|--------|--------|---------------|-----------|
| OpenAlex | [openalex.org](https://openalex.org/) | No | Unlimited (polite pool) |
| arXiv | [arxiv.org](https://arxiv.org/) | No | Unlimited |

## Environment Variables

| Variable | Description |
|----------|-------------|
| `OPENALEX_MAILTO` | Email for OpenAlex polite pool (higher rate limits, recommended) |
| `ACADEMIC_SEARCH_PRIORITY` | Comma-separated engine priority (default: `openalex,arxiv`) |

## Usage

```python
from polyseek import AcademicSearch
# Backward-compatible Hub re-export:
# from toolregistry_hub.academics import AcademicSearch

search = AcademicSearch()
results = search.search("transformer attention mechanism", engine="openalex", count=5)
for r in results:
    print(f"{r.title} — {r.url}")
```

### API

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/academics/search` | Search academic papers |
| POST | `/tools/academics/list_engines` | List available academic search engines |

### Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | string | required | Search query |
| `engine` | string | `"auto"` | Engine to use: `auto`, `openalex`, `arxiv` |
| `count` | integer | `5` | Number of results (max 100) |
| `fallback` | boolean | `false` | Try the next engine when the selected engine fails |
| `timeout` | number | `10.0` | Request timeout in seconds |

### Result Fields

Each result includes: `title`, `authors`, `abstract`, `url`, `year`, `venue`, `doi`, `pdf_url`, `cited_by_count`, `source`.
