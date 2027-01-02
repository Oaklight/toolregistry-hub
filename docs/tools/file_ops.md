# File Operations Tools

The file operations tools provide safe, atomic file read/edit/write with a digest-based version proof to prevent lost-update races and symlink injection.

!!! note "Optional extra"
    The implementation lives in the standalone
    [`filewright`](https://github.com/Oaklight/filewright) package
    (`filewright>=0.13.0`). Install it with
    `pip install toolregistry-hub[filewright]` (included in
    `toolregistry-hub[server]`). The Hub keeps the `file_ops-*` tool names,
    attaches its tags, execution hints and output schemas at the boundary,
    and re-exports `FileOps` lazily so the bare install imports without the
    extra.

## Tool Overview

All tools are registered under the `file_ops` namespace. The original
`file_ops-read`, `file_ops-edit` and `file_ops-write` names and signatures
are unchanged; the remaining `filewright.FileOps` methods add batch patch,
chunked transfer, metadata and file-management tools.

| Tool | Description | Tags / hints | Deferred |
|------|-------------|--------------|----------|
| `file_ops-read` | Read text content with digest and optional line window | `read_only`, `file_system`; read-only, non-destructive, idempotent, local | no |
| `file_ops-edit` | Replace exact text or disambiguate by line | `destructive`, `file_system`; non-read-only, destructive, non-idempotent, local | no |
| `file_ops-write` | Create, overwrite or append text | `destructive`, `file_system`; non-read-only, destructive, non-idempotent, local | no |
| `file_ops-apply_patch` | Apply a batch of add/update/delete/move edits | `destructive`, `file_system`; non-read-only, destructive, non-idempotent, local | no |
| `file_ops-stat` | Path size, mtime, SHA-256 and file/dir flags | `read_only`, `file_system`; read-only, non-destructive, idempotent, local | yes |
| `file_ops-read_chunk` | Read raw bytes at an offset as base64 + SHA-256 | `read_only`, `file_system`; read-only, non-destructive, idempotent, local | yes |
| `file_ops-write_chunk` | Write base64-decoded bytes at an offset | `destructive`, `file_system`; non-read-only, destructive, non-idempotent, local | yes |
| `file_ops-copy` | Copy a file (`overwrite` optional) | `destructive`, `file_system`; non-read-only, destructive, non-idempotent, local | yes |
| `file_ops-move` | Move or rename a file or directory | `destructive`, `file_system`; non-read-only, destructive, non-idempotent, local | yes |
| `file_ops-delete` | Permanently delete a path (`recursive` for non-empty dirs) | `destructive`, `file_system`; non-read-only, destructive, non-idempotent, local | yes |

Under the `remote` profile every `file_ops-*` tool is disabled because all
carry the `file_system` tag; the `local` profile keeps them enabled.

## Safety Semantics

- **`edit` and `write` reject symlink paths** (including `.tmp` intermediate paths) to prevent symlink-injection attacks.
- **Reading a symlink is allowed.** `read` returns `is_symlink=True` and the resolved `real_path`; callers should pass `real_path` to `edit` / `write` when the original path is a symlink.
- **Existing-file `edit` and `write` require a digest.** The digest is the SHA-256 of the file's raw bytes, returned by `read`. If the file changes between `read` and `edit`/`write`, the digest will not match and the operation is rejected, preventing silent overwrite of concurrent changes.
- **New-file `write` does not require a digest** (`digest=None` is accepted when the file does not yet exist).
- **`write(mode="append")` preserves the original file's encoding and BOM.** Content is decoded from the existing file, concatenated as a string, then re-encoded before writing atomically.
- **`apply_patch` is not all-or-nothing.** Each item is applied independently and reports its own status; check every entry in `results`.

## API Reference

### `FileOps.read(path, digest_only=False, offset=None, limit=None, max_bytes=None)`

Read text file content and return metadata for safe edits/writes.

**Arguments**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `path` | `str` | — | File path to read. Symlinks are followed. |
| `digest_only` | `bool` | `False` | Return only metadata (`digest`, `is_symlink`, `real_path`) without `content`. |
| `offset` | `int \| None` | `None` | 1-based start line; `content` contains only the requested slice while `digest` still reflects the whole file. |
| `limit` | `int \| None` | `None` | Maximum lines to return from `offset` (or line 1). |
| `max_bytes` | `int \| None` | `None` | Hard UTF-8 byte cap on the returned text content (requires the filewright release with `max_bytes`). |

**Returns** `dict[str, str | bool]`

| Key | Type | Description |
|-----|------|-------------|
| `content` | `str` | Decoded file content |
| `digest` | `str` | SHA-256 hex digest of raw file bytes |
| `is_symlink` | `bool` | Whether `path` is a symlink |
| `real_path` | `str` | Absolute resolved path |
| `total_lines` | `int` | Total lines in the file (from the paging-capable filewright release) |
| `next_offset` | `int \| None` | Next line offset to continue reading, or `None` at end of file |

**Raises** `FileNotFoundError` if the path does not exist.

---

### `FileOps.edit(path, old_string, new_string, digest, replace_all=False, start_line=None)`

Replace an exact string in a file. Requires a digest from `read(path)`.

**Arguments**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `path` | `str` | — | Absolute path to the file. Must not be a symlink. |
| `old_string` | `str` | — | Exact text to find. Must not be empty. |
| `new_string` | `str` | — | Replacement text (must differ from `old_string`). |
| `digest` | `str` | — | SHA-256 digest returned by `read(path)`. |
| `replace_all` | `bool` | `False` | Replace all occurrences instead of just the first. |
| `start_line` | `int \| None` | `None` | 1-based line hint for disambiguation when multiple matches exist. |

**Returns** `dict[str, str]`

| Key | Type | Description |
|-----|------|-------------|
| `diff` | `str` | Unified diff of the change |
| `digest` | `str` | SHA-256 digest of the updated file (use for subsequent edits) |

**Raises**

- `ValueError` — if `old_string` is empty, identical to `new_string`, not found, ambiguous without `replace_all`/`start_line`, digest is missing or stale, or path is a symlink.
- `FileNotFoundError` — if the file does not exist.

**Chaining edits:** the returned `digest` can be passed directly to the next `edit` call, enabling a read-once / edit-many workflow without re-reading between edits:

```python
result = FileOps.edit(path, "foo", "bar", digest=digest)
result = FileOps.edit(path, "baz", "qux", digest=result["digest"])
```

---

### `FileOps.write(path, content, digest=None, mode="overwrite")`

Write or append content to a file atomically.

**Arguments**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `path` | `str` | — | Destination file path. Must not be a symlink. |
| `content` | `str` | — | Content to write or append. |
| `digest` | `str \| None` | `None` | Required when the file already exists. |
| `mode` | `"overwrite" \| "append"` | `"overwrite"` | Write mode. |

**Returns** `dict[str, str]`

| Key | Type | Description |
|-----|------|-------------|
| `digest` | `str` | SHA-256 digest of the written file |

**Raises**

- `ValueError` — if `mode` is invalid, digest is required but missing/stale, or path is a symlink.

**Notes**

- `mode="append"` on an existing file decodes the file using its original encoding (including BOM), appends `content` as a string, and re-encodes before writing. This preserves UTF-16 and BOM-prefixed UTF-8 files correctly.
- `mode="append"` on a non-existent file writes `content` as plain UTF-8 (no BOM).

---

### `FileOps.apply_patch(edits)`

Apply several file edits in one call. This is **not** an all-or-nothing
transaction: each item is applied independently, in order, and a failing
item is reported with status `error` without rolling back the others.

Each edit dict has `path` and `action` (`add`, `update`, `delete`, `move`);
`new_string` is used for `add`/`update`, `old_string` for `update`,
`move_path` for `move`, and existing files require `digest`.

**Returns** `dict` with a `results` list; check every item's `status`.

---

### `FileOps.stat(path)` — deferred

Return `path`, `size`, `mtime`, `sha256`, `is_file` and `is_dir`.

### `FileOps.read_chunk(path, offset, length)` — deferred

Read up to `length` raw bytes at `offset`; return base64 data and its
SHA-256 digest.

### `FileOps.write_chunk(path, offset, data_b64, sha256=None)` — deferred

Write base64-decoded bytes at `offset` in `path` (locked and hashed).

### `FileOps.copy(src, dst, overwrite=False)` — deferred

Copy a file from `src` to `dst`; directories are rejected.

### `FileOps.move(src, dst, overwrite=False)` — deferred

Move or rename a file or directory.

### `FileOps.delete(path, recursive=False)` — deferred

Permanently delete a file or directory; non-empty directories require
`recursive=True`. There is no trash and the operation is not undoable.

---

## Usage Examples

### Read → Edit → Write workflow

```python
from toolregistry_hub import FileOps

# 1. Read the file — get content and digest
result = FileOps.read("config.py")
print(result["content"])
# is_symlink=False, real_path="/abs/path/config.py"

# 2. Edit using the returned digest
edit_result = FileOps.edit(
    "config.py",
    old_string='DEBUG = False',
    new_string='DEBUG = True',
    digest=result["digest"],
)
print(edit_result["diff"])

# 3. Chain a second edit using the updated digest
FileOps.edit(
    "config.py",
    old_string="LOG_LEVEL = 'info'",
    new_string="LOG_LEVEL = 'debug'",
    digest=edit_result["digest"],
)
```

### Create a new file

```python
# New files do not require a digest
result = FileOps.write("notes.txt", "Hello, World!")
print(result["digest"])
```

### Overwrite an existing file

```python
r = FileOps.read("notes.txt")
FileOps.write("notes.txt", "Updated content.", digest=r["digest"])
```

### Append to an existing file

```python
r = FileOps.read("log.txt")
FileOps.write("log.txt", "\nNew entry.", digest=r["digest"], mode="append")
```

### Symlink handling

```python
r = FileOps.read("link.txt")        # allowed; r["is_symlink"] == True
# Pass the real path to edit/write to avoid symlink rejection
FileOps.write(r["real_path"], "safe write", digest=r["digest"])
```

### Replace all occurrences

```python
r = FileOps.read("todos.md")
FileOps.edit("todos.md", "TODO", "DONE", digest=r["digest"], replace_all=True)
```

### Disambiguate with start_line

```python
r = FileOps.read("script.py")
# Two matches exist; select the one closest to line 42
FileOps.edit("script.py", "return result", "return value",
             digest=r["digest"], start_line=42)
```
