# File Search Tools

The FileSearch tools provide file discovery and content search capabilities commonly needed in agent workflows: glob-based file finding, regex content search (grep), and directory tree display.

## Class Overview

- `FileSearch` - Three static methods covering the most common file-discovery operations:
    - `glob()` - Find files by pattern
    - `grep()` - Search file contents with regex
    - `tree()` - Display directory structure

## Usage

### Glob - Find Files by Pattern

```python
from toolregistry_hub import FileSearch

# Find all Python files recursively
files = FileSearch.glob("**/*.py", root="/path/to/project")

# Non-recursive search in root only
files = FileSearch.glob("*.txt", root=".", recursive=False)
```

Results are sorted by modification time (most recent first), capped at 1000 results. Paths are relative to `root`.

### Grep - Search File Contents

```python
# Search for pattern in directory
results = FileSearch.grep("import os", path="/path/to/project")
# [{"file": "main.py", "line_number": 3, "content": "import os"}, ...]

# Search with file filter
results = FileSearch.grep(r"def\s+test_", path=".", file_pattern="*.py")

# Single file search
results = FileSearch.grep("TODO", path="src/main.py")

# Limit results (legacy alias for limit)
results = FileSearch.grep(".", path=".", max_results=10)

# Producer-side paging: offset (0-based), limit, optional hard max_bytes
page = FileSearch.grep("TODO", path="src/", offset=0, limit=20, max_bytes=4096)
if page.has_more:
    next_page = FileSearch.grep(
        "TODO", path="src/", offset=page.next_offset, limit=20
    )
```

Each result is a dict with `file` (relative path), `line_number` (1-based), and `content` (stripped line). The return value is a `GrepPage` (a `list[GrepMatch]`) that also exposes paging metadata: `offset`, `limit`, `returned`, `next_offset`, `has_more`, `total` (currently `None`), `max_bytes`, `byte_length` and `truncated_bytes` (also available via `.metadata`). When `max_bytes` cuts the page, trailing rows are dropped (or the first row's `content` is trimmed) and `next_offset` points at the first omitted row.

### Tree - Directory Structure

```python
# Basic tree
print(FileSearch.tree("/path/to/project"))
# project/
# +-- src/
# |   +-- main.py
# |   +-- utils.py
# +-- tests/
# |   +-- test_main.py
# +-- README.md

# Limit depth and filter files
print(FileSearch.tree(".", max_depth=2, file_pattern="*.py"))

# Show hidden files
print(FileSearch.tree(".", show_hidden=True))
```

### Parameters

#### `glob()`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `pattern` | `str` | required | Glob pattern (e.g. `"**/*.py"`) |
| `root` | `str` | `"."` | Root directory to search from |
| `recursive` | `bool` | `True` | Whether `**` matches subdirectories |
| `respect_gitignore` | `bool \| None` | `None` | Skip `.gitignore`d paths (on inside a repo by default) |

#### `grep()`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `pattern` | `str` | required | Regex pattern to search for |
| `path` | `str` | `"."` | File or directory to search in |
| `recursive` | `bool` | `True` | Search subdirectories |
| `file_pattern` | `str \| None` | `None` | Glob to filter files (e.g. `"*.py"`) |
| `max_results` | `int` | `50` | Legacy maximum results per page (capped at 200); used when `limit` is omitted |
| `respect_gitignore` | `bool \| None` | `None` | Skip `.gitignore`d files (on inside a repo by default); an explicitly named file is always searched |
| `offset` | `int` | `0` | 0-based index of the first match to return |
| `limit` | `int \| None` | `None` | Maximum matches in this page (non-negative, capped at 200); overrides `max_results` |
| `max_bytes` | `int \| None` | `None` | Hard UTF-8 byte cap on the returned compact JSON array (>= 2) |

#### `tree()`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `path` | `str` | `"."` | Root directory |
| `max_depth` | `int` | `3` | Maximum depth to display |
| `show_hidden` | `bool` | `False` | Show hidden files/directories |
| `file_pattern` | `str \| None` | `None` | Glob to filter displayed files |
| `respect_gitignore` | `bool \| None` | `None` | Hide `.gitignore`d entries (on inside a repo by default) |

### Ignoring Build Output

All three tools honour `.gitignore` by default when the search root is inside a git repository, so results do not fill up with `node_modules/`, `__pycache__/` or build artifacts. Rules are read hierarchically (root `.gitignore` first, nested files on top) and support negation (`!keep.log`), directory-only rules (`build/`), anchoring (`/secret.txt`), `**`, `?` and character classes — implemented in-tree with no external dependency.

`respect_gitignore` overrides the default: `False` searches everything, `True` applies the rules found under the search root even outside a checkout. A file passed explicitly to `grep()` is always searched.

```python
# Include ignored files too
FileSearch.glob("**/*.py", root=".", respect_gitignore=False)
```

### Safety Caps

- Glob: 1000 results max
- Grep: 200 results max
- Tree: 2000 entries max

## MCP Server Endpoints

```
POST /tools/fs/glob
POST /tools/fs/grep
POST /tools/fs/tree
```

## API Reference

::: toolregistry_hub.file_search.FileSearch
