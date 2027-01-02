# ToolRegistry Hub Documentation

[![PyPI version](https://img.shields.io/pypi/v/toolregistry-hub?color=green)](https://pypi.org/project/toolregistry-hub/)
[![TestPyPI version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Ftest.pypi.org%2Fpypi%2Ftoolregistry-hub%2Fjson&query=%24.info.version&label=TestPyPI&color=orange)](https://test.pypi.org/project/toolregistry-hub/)
[![Docker Image](https://img.shields.io/docker/v/oaklight/toolregistry-hub-server?label=docker&color=green)](https://hub.docker.com/r/oaklight/toolregistry-hub-server)
[![CI](https://github.com/Oaklight/toolregistry-hub/actions/workflows/ci.yml/badge.svg)](https://github.com/Oaklight/toolregistry-hub/actions/workflows/ci.yml)

[中文版](readme_zh.md) | English version

Welcome to the ToolRegistry Hub documentation! This document provides detailed descriptions of all tools in the project.

## Ecosystem

| Package | Description | PyPI | TestPyPI | Docs |
|---------|-------------|------|----------|------|
| [**toolregistry**](https://github.com/Oaklight/ToolRegistry) | Core library — tool registration, schema generation, execution | [![PyPI](https://img.shields.io/pypi/v/toolregistry?color=green)](https://pypi.org/project/toolregistry/) | [![TestPyPI](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Ftest.pypi.org%2Fpypi%2Ftoolregistry%2Fjson&query=%24.info.version&label=TestPyPI&color=orange)](https://test.pypi.org/project/toolregistry/) | [Docs](https://toolregistry.readthedocs.io/) |
| [**toolregistry-server**](https://github.com/Oaklight/toolregistry-server) | Server adapters — expose tools via OpenAPI & MCP | [![PyPI](https://img.shields.io/pypi/v/toolregistry-server?color=green)](https://pypi.org/project/toolregistry-server/) | [![TestPyPI](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Ftest.pypi.org%2Fpypi%2Ftoolregistry-server%2Fjson&query=%24.info.version&label=TestPyPI&color=orange)](https://test.pypi.org/project/toolregistry-server/) | [Docs](https://toolregistry-server.readthedocs.io/) |
| [**toolregistry-hub**](https://github.com/Oaklight/toolregistry-hub) | Ready-to-use tools — calculator, web search, file ops, etc. | [![PyPI](https://img.shields.io/pypi/v/toolregistry-hub?color=green)](https://pypi.org/project/toolregistry-hub/) | [![TestPyPI](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Ftest.pypi.org%2Fpypi%2Ftoolregistry-hub%2Fjson&query=%24.info.version&label=TestPyPI&color=orange)](https://test.pypi.org/project/toolregistry-hub/) | [Docs](https://toolregistry-hub.readthedocs.io/) |

## 📚 Documentation

For detailed documentation, please visit our ReadTheDocs pages:

- **English Documentation**: [https://toolregistry-hub.readthedocs.io/en/latest/](https://toolregistry-hub.readthedocs.io/en/latest/)
- **中文文档**: [https://toolregistry-hub.readthedocs.io/zh-cn/latest/](https://toolregistry-hub.readthedocs.io/zh-cn/latest/)
- **Changelog**: [https://toolregistry-hub.readthedocs.io/en/latest/changelog/](https://toolregistry-hub.readthedocs.io/en/latest/changelog/)

## Tools Overview

ToolRegistry Hub is a Python library that provides various utility tools designed to support common tasks. Here are the main tool categories:

- Calculator Tools - Provides various mathematical calculation functions
- Date Time Tools - Handles date, time, and timezone conversions
- File Operations Tools - Provides file content manipulation functions
- File System Tools - Provides file system operation functions
- Web Search Tools - Provides web search functionality
- Unit Converter Tools - Provides conversions between various units
- Kanban Board Tools - Project-scoped task tracking with an admin panel
- Kanban Board Tools - Project-scoped task tracking with an admin panel
- Other Tools - Other utility tools
- Server Mode - REST API and MCP server
- Docker Deployment - Docker containerization deployment

For detailed information about each tool category, please refer to the [online documentation](https://toolregistry-hub.readthedocs.io/en/latest/).

## Quick Start

To use ToolRegistry Hub, first install the library:

```bash
pip install toolregistry-hub
```

Then, you can import and use the required tools:

```python
from toolregistry_hub import Calculator, DateTime, FileOps

# Use calculator
result = Calculator.evaluate("2 + 2 * 3")
print(result)  # Output: 8

# Get current time
current_time = DateTime.now()
print(current_time)
```

### Optional Tool Extras

`BashTool`, the file operations tools, the web fetch tool and the web search
and academic search tools come from released packages available as optional
extras (all are included in `toolregistry-hub[server]`):

```bash
pip install toolregistry-hub[bashtool]     # BashTool (bashtool>=0.4.0)
pip install toolregistry-hub[filewright]   # FileOps (filewright>=0.13.0)
pip install toolregistry-hub[fetch]        # Fetch (polyfetch>=0.1.0)
pip install toolregistry-hub[polyseek]     # WebSearch and engines (polyseek>=0.17.0)
pip install toolregistry-hub[academics]    # AcademicSearch (polyseek>=0.17.0)
```

The bare `toolregistry-hub` install imports without these extras.

### Server Extras

```bash
pip install toolregistry-hub[server]          # all tools + OpenAPI and MCP servers
pip install toolregistry-hub[server-openapi]  # OpenAPI / gateway server
pip install toolregistry-hub[server-mcp]      # MCP server
```

`server-openapi` and `server-mcp` are feature-marker extras: the OpenAPI and
MCP servers run on `toolregistry-server`'s vendored native implementations, so
they install no third-party packages beyond `toolregistry-server`. They are
kept so each transport stays visible in the dependency list.

## Docker

Pre-built images are published on Docker Hub as
[`oaklight/toolregistry-hub-server`](https://hub.docker.com/r/oaklight/toolregistry-hub-server)
and are built on `oaklight/toolregistry-server:0.13.0`. One gateway process
serves OpenAPI (`/openapi`), MCP streamable HTTP (`/mcp`), MCP SSE (`/sse`)
and the opt-in admin panel (`/admin`) on port 8000:

```bash
docker run -d --name toolregistry-hub -p 8000:8000 \
  -e API_BEARER_TOKEN=your_token_here \
  oaklight/toolregistry-hub-server:latest
```

See [Docker Deployment](https://toolregistry-hub.readthedocs.io/en/latest/guides/docker/)
and [`docker/README_en.md`](docker/README_en.md) for Compose, admin panel and
configuration details.

## Documentation Structure

This documentation is organized by tool categories, with each tool category having its own page that details all tools, methods, and usage examples under that category.

## Contributing

If you want to contribute to ToolRegistry Hub, please refer to the [GitHub repository](https://github.com/Oaklight/toolregistry-hub).
