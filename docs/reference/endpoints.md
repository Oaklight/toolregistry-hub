---
title: API Endpoints
summary: Complete list of OpenAPI server endpoints
description: Every REST endpoint exposed by the toolregistry-hub OpenAPI server, grouped by tool namespace.
keywords: api, endpoints, rest, openapi, routes
author: Oaklight
---

# API Endpoints

When running in OpenAPI mode, the gateway mounts the OpenAPI frontend under
`/openapi`, so every path below is relative to `/openapi` (for example
`POST http://localhost:8000/openapi/tools/calculator/evaluate`). Interactive
documentation is available at `/openapi/docs` after startup.

## Calculator

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/calculator/evaluate` | Evaluate a math expression |
| POST | `/tools/calculator/list_allowed_fns` | List allowed calculator functions |
| POST | `/tools/calculator/help` | Help for a specific function |

## Unit Converter

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/unit_converter/convert` | Perform unit conversion |
| POST | `/tools/unit_converter/list_conversions` | List available conversions |
| POST | `/tools/unit_converter/help` | Conversion help info |

## Date & Time

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/datetime/now` | Get current time |
| POST | `/tools/datetime/convert_timezone` | Convert between timezones |

## File Operations

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/file_ops/edit` | Replace exact string in file (returns unified diff) |
| POST | `/tools/file_ops/read_file` | Read file content |
| POST | `/tools/file_ops/write_file` | Write content to file |
| POST | `/tools/file_ops/append_file` | Append content to file |
| POST | `/tools/file_ops/search_files` | Search for files matching a pattern |
| POST | `/tools/file_ops/make_diff` | Generate a diff between contents |
| POST | `/tools/file_ops/make_git_conflict` | Generate git conflict markers |

## File Reader

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/reader/read` | Read text file with line numbers and pagination |
| POST | `/tools/reader/read_pdf` | Read PDF and extract text |
| POST | `/tools/reader/read_notebook` | Read Jupyter notebook cells and outputs |

## File Search

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/fs/glob` | Find files matching a glob pattern |
| POST | `/tools/fs/grep` | Search file contents using regex |
| POST | `/tools/fs/tree` | Display directory tree structure |

## Path Info

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/fs/info` | Get file/directory metadata |

## Web Fetch

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/web/fetch_content` | Extract readable content from a URL |

## Web Search

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/web/search` | Unified search (auto-selects engine) |
| POST | `/tools/web/list_engines` | List available engines and their status |
| POST | `/tools/brave/search` | Brave Search *(deferred)* |
| POST | `/tools/tavily/search` | Tavily Search *(deferred)* |
| POST | `/tools/searxng/search` | SearXNG Search *(deferred)* |
| POST | `/tools/scrapeless/search` | Scrapeless Search *(deferred)* |
| POST | `/tools/brightdata/search` | BrightData Search *(deferred)* |
| POST | `/tools/serper/search` | Serper Search *(deferred)* |

!!! note "Deferred Tools"
    Endpoints marked *(deferred)* are registered but hidden by default when tool discovery is enabled. They become visible through the `discover_tools` tool or when tool discovery is disabled.

## Academic Search

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/academics/search` | Search academic papers |
| POST | `/tools/academics/list_engines` *(deferred)* | List available academic engines |

## Bash

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/bash/execute` | Execute a shell command (with safety validation) |

## Cron

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/cron/create` | Schedule a recurring or one-shot prompt *(deferred)* |
| POST | `/tools/cron/list` | List scheduled jobs *(deferred)* |
| POST | `/tools/cron/delete` | Cancel a scheduled job *(deferred)* |

## Think Tool

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/think/think` | Structured reasoning / brainstorming |

## Kanban Board

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tools/board/create_project` | Create a project |
| GET | `/tools/board/list_projects` | List projects with counts |
| POST | `/tools/board/archive_project` | Archive or delete a project |
| POST | `/tools/board/create_entry` | Create an entry |
| GET | `/tools/board/get_entry` | Read one entry |
| POST | `/tools/board/update_entry` | Update entry fields |
| POST | `/tools/board/update_status` | Move an entry between columns |
| POST | `/tools/board/delete_entry` | Soft-delete an entry |
| GET | `/tools/board/list_entries` | List entries |
| GET | `/tools/board/view` | Render a project as a kanban |
