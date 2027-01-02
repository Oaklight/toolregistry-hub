---
title: Installation
summary: Install ToolRegistry Hub as a Python library or with server extras
description: Step-by-step installation for toolregistry-hub — library-only, server extras, or Docker.
keywords: install, pip, python, setup, server, docker
author: Oaklight
---

# Installation

## Library Only

```bash
pip install toolregistry-hub
```

This gives you every tool as a direct Python import — no server, no extra dependencies.

## With Server Extras

If you want to expose tools as REST API or MCP endpoints:

!!! tip
    **zsh users** (default on macOS): wrap the package name in quotes, e.g. `pip install 'toolregistry-hub[server]'` — zsh treats `[]` as glob patterns.

```bash
# Full server (OpenAPI + MCP, Python 3.10+)
pip install toolregistry-hub[server]

# OpenAPI server only
pip install toolregistry-hub[server_openapi]

# MCP server only (Python 3.10+)
pip install toolregistry-hub[server_mcp]
```

`server_openapi` installs `toolregistry-server[gateway]`, which carries
FastAPI and uvicorn, because the Hub's `openapi` command is served through
the gateway's ASGI backend. `server`, `server_openapi` and `server_mcp`
include the optional tool packages described below.

### Optional Tool Extras

Several tools come from separately released packages and are optional extras:

```bash
pip install toolregistry-hub[bashtool]     # BashTool (bashtool>=0.4.0)
pip install toolregistry-hub[filewright]   # FileOps (filewright>=0.13.0)
pip install toolregistry-hub[fetch]        # Fetch (polyfetch>=0.1.0)
pip install toolregistry-hub[polyseek]     # WebSearch and engines (polyseek>=0.17.0)
pip install toolregistry-hub[academics]    # AcademicSearch and engines (polyseek>=0.17.0)
```

`polyseek` owns both web search and academic search; the `academics` extra is
an alias for the same dependency. `polyfetch` owns web fetch. The bare
`toolregistry-hub` install imports without these packages; accessing
`BashTool`, `FileOps`, `Fetch` or a search/academic-search class then raises
an `ImportError` naming the extra.

## Docker

Pre-built images are available on Docker Hub:

```bash
docker run -p 8000:8000 oaklight/toolregistry-hub-server:latest
```

See [Docker Deployment](../guides/docker.md) for compose files and production setup.

## Verify

```python
from toolregistry_hub import Calculator

print(Calculator.evaluate("1 + 1"))  # 2
```

## Next Steps

- **[Quick Start](quickstart.md)** — try tools in 60 seconds
- **[Library Usage](../guides/library.md)** — full library guide
- **[Launch a Server](server.md)** — start an API server
- **[Server Configuration](../guides/server.md)** — auth, tool selection, profiles
