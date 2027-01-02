# 文件操作工具

文件操作工具提供安全、原子的文件读/编辑/写接口，通过基于摘要（digest）的版本证明防止覆盖竞争和符号链接注入攻击。

!!! note "可选 extra"
    实现位于独立发布的 [`filewright`](https://github.com/Oaklight/filewright) 包
    （`filewright>=0.13.0`）。请通过
    `pip install toolregistry-hub[filewright]` 安装（`toolregistry-hub[server]`
    已包含）。Hub 保留 `file_ops-*` 工具名，在边界处附加标签、执行提示与输出
    schema，并惰性再导出 `FileOps`，因此裸安装无需该 extra 即可导入。

## 工具概览

所有工具都注册在 `file_ops` 命名空间下。原有的 `file_ops-read`、
`file_ops-edit` 与 `file_ops-write` 名称和签名保持不变；其余
`filewright.FileOps` 方法新增了批量补丁、分块传输、元数据与文件管理工具。

| 工具 | 描述 | 标签 / 提示 | 延迟加载 |
|------|------|-------------|----------|
| `file_ops-read` | 读取文本内容，返回 digest，支持行窗口 | `read_only`、`file_system`；只读、非破坏、幂等、本地 | 否 |
| `file_ops-edit` | 精确替换文本，或用行号消歧 | `destructive`、`file_system`；非只读、破坏性、非幂等、本地 | 否 |
| `file_ops-write` | 新建、覆盖或追加文本 | `destructive`、`file_system`；非只读、破坏性、非幂等、本地 | 否 |
| `file_ops-apply_patch` | 批量执行 add/update/delete/move 编辑 | `destructive`、`file_system`；非只读、破坏性、非幂等、本地 | 否 |
| `file_ops-stat` | 返回路径大小、mtime、SHA-256 及文件/目录标志 | `read_only`、`file_system`；只读、非破坏、幂等、本地 | 是 |
| `file_ops-read_chunk` | 按偏移读取原始字节，返回 base64 与 SHA-256 | `read_only`、`file_system`；只读、非破坏、幂等、本地 | 是 |
| `file_ops-write_chunk` | 按偏移写入 base64 解码后的字节 | `destructive`、`file_system`；非只读、破坏性、非幂等、本地 | 是 |
| `file_ops-copy` | 复制文件（可选 `overwrite`） | `destructive`、`file_system`；非只读、破坏性、非幂等、本地 | 是 |
| `file_ops-move` | 移动或重命名文件或目录 | `destructive`、`file_system`；非只读、破坏性、非幂等、本地 | 是 |
| `file_ops-delete` | 永久删除路径（非空目录需 `recursive`） | `destructive`、`file_system`；非只读、破坏性、非幂等、本地 | 是 |

在 `remote` profile 下，所有 `file_ops-*` 工具因带 `file_system` 标签而被禁用；
`local` profile 保持启用。

## 安全语义

- **`edit` 和 `write` 拒绝符号链接路径**（包括 `.tmp` 中间路径），防止符号链接注入攻击。
- **允许通过符号链接读取文件。** `read` 返回 `is_symlink=True` 和解析后的 `real_path`；若原始路径是符号链接，调用方应将 `real_path` 传给 `edit` / `write`。
- **对已有文件执行 `edit` 和 `write` 必须提供 digest。** digest 是文件原始字节的 SHA-256 值，由 `read` 返回。若文件在 `read` 和 `edit`/`write` 之间被修改，digest 不匹配则操作被拒绝，防止静默覆盖并发写入。
- **新建文件的 `write` 不需要 digest**（文件不存在时 `digest=None` 合法）。
- **`write(mode="append")` 保留原始文件的编码和 BOM。** 操作会先解码现有文件内容，以字符串形式拼接后按原编码重新编码，再原子写入。
- **`apply_patch` 不是全有或全无的事务。** 每一项独立执行并报告自己的状态；请检查 `results` 中的每一项。

## API 参考

### `FileOps.read(path, digest_only=False, offset=None, limit=None, max_bytes=None)`

读取文件内容，并返回用于安全编辑/写入的元数据。

**参数**

| 参数 | 类型 | 默认值 | 描述 |
|------|------|--------|------|
| `path` | `str` | — | 要读取的文件路径，允许符号链接。 |
| `digest_only` | `bool` | `False` | 只返回元数据（`digest`、`is_symlink`、`real_path`），不返回 `content`。 |
| `offset` | `int \| None` | `None` | 1-based 起始行；`content` 只包含请求的片段，`digest` 仍对应整个文件。 |
| `limit` | `int \| None` | `None` | 从 `offset`（或第 1 行）起返回的最大行数。 |
| `max_bytes` | `int \| None` | `None` | 返回文本内容的 UTF-8 字节硬上限（需要包含 `max_bytes` 的 filewright 版本）。 |

**返回值** `dict[str, str | bool]`

| 键 | 类型 | 描述 |
|----|------|------|
| `content` | `str` | 解码后的文件内容 |
| `digest` | `str` | 文件原始字节的 SHA-256 十六进制摘要 |
| `is_symlink` | `bool` | `path` 是否为符号链接 |
| `real_path` | `str` | 解析后的绝对路径 |
| `total_lines` | `int` | 文件总行数（来自支持分页的 filewright 版本） |
| `next_offset` | `int \| None` | 续读的下一行偏移；读到文件末尾时为 `None` |

**异常** 文件不存在时抛出 `FileNotFoundError`。

---

### `FileOps.edit(path, old_string, new_string, digest, replace_all=False, start_line=None)`

在文件中精确替换字符串。需要传入 `read(path)` 返回的 digest。

**参数**

| 参数 | 类型 | 默认值 | 描述 |
|------|------|--------|------|
| `path` | `str` | — | 目标文件的绝对路径，不能是符号链接。 |
| `old_string` | `str` | — | 要查找的精确文本，不能为空。 |
| `new_string` | `str` | — | 替换文本（必须与 `old_string` 不同）。 |
| `digest` | `str` | — | `read(path)` 返回的 SHA-256 摘要。 |
| `replace_all` | `bool` | `False` | 替换所有匹配项而非仅第一个。 |
| `start_line` | `int \| None` | `None` | 存在多个匹配时用于消歧的 1-based 行号提示。 |

**返回值** `dict[str, str]`

| 键 | 类型 | 描述 |
|----|------|------|
| `diff` | `str` | 变更的 unified diff |
| `digest` | `str` | 修改后文件的 SHA-256 摘要（可直接用于后续编辑） |

**异常**

- `ValueError` — `old_string` 为空、与 `new_string` 相同、未找到、无 `replace_all`/`start_line` 时存在歧义、digest 缺失或过期、路径为符号链接。
- `FileNotFoundError` — 文件不存在。

**链式编辑：** 返回的 `digest` 可直接传给下一次 `edit` 调用，实现一次读取、多次编辑，无需在每次编辑之间重新读取：

```python
result = FileOps.edit(path, "foo", "bar", digest=digest)
result = FileOps.edit(path, "baz", "qux", digest=result["digest"])
```

---

### `FileOps.write(path, content, digest=None, mode="overwrite")`

原子写入或追加内容到文件。

**参数**

| 参数 | 类型 | 默认值 | 描述 |
|------|------|--------|------|
| `path` | `str` | — | 目标文件路径，不能是符号链接。 |
| `content` | `str` | — | 要写入或追加的内容。 |
| `digest` | `str \| None` | `None` | 文件已存在时必填。 |
| `mode` | `"overwrite" \| "append"` | `"overwrite"` | 写入模式。 |

**返回值** `dict[str, str]`

| 键 | 类型 | 描述 |
|----|------|------|
| `digest` | `str` | 写入后文件的 SHA-256 摘要 |

**异常**

- `ValueError` — `mode` 无效、digest 必填但缺失/过期、路径为符号链接。

**说明**

- 对已有文件使用 `mode="append"` 时，会先按原始编码（含 BOM）解码文件，以字符串形式追加 `content`，然后重新编码写入。能正确保留 UTF-16 及带 BOM 的 UTF-8 文件。
- 对不存在的文件使用 `mode="append"` 时，以纯 UTF-8（无 BOM）写入 `content`。

---

### `FileOps.apply_patch(edits)`

一次调用应用多个文件编辑。它**不是**全有或全无的事务：每一项按顺序独立
执行，失败项以 `error` 状态报告，不会回滚其他项。

每个编辑字典包含 `path` 与 `action`（`add`、`update`、`delete`、`move`）；
`add`/`update` 使用 `new_string`，`update` 使用 `old_string`，`move` 使用
`move_path`，已有文件需要 `digest`。

**返回值** 包含 `results` 列表的 `dict`；请检查每一项的 `status`。

---

### `FileOps.stat(path)` — 延迟加载

返回 `path`、`size`、`mtime`、`sha256`、`is_file` 与 `is_dir`。

### `FileOps.read_chunk(path, offset, length)` — 延迟加载

从 `offset` 读取最多 `length` 个原始字节，返回 base64 数据及其 SHA-256，并附带字节分页字段 `file_size`、`next_offset` 与 `has_more`。偏移等于或超过文件大小时返回空块而不是抛异常。

### `FileOps.write_chunk(path, offset, data_b64, sha256=None)` — 延迟加载

在 `path` 的 `offset` 处写入 base64 解码后的字节（加锁并校验哈希）。

### `FileOps.copy(src, dst, overwrite=False)` — 延迟加载

把文件从 `src` 复制到 `dst`；目录会被拒绝。

### `FileOps.move(src, dst, overwrite=False)` — 延迟加载

移动或重命名文件或目录。

### `FileOps.delete(path, recursive=False)` — 延迟加载

永久删除文件或目录；非空目录需要 `recursive=True`。没有回收站，操作不可撤销。

---

## 使用示例

### 读取 → 编辑 → 写入工作流

```python
from toolregistry_hub import FileOps

# 1. 读取文件，获取内容和 digest
result = FileOps.read("config.py")
print(result["content"])
# is_symlink=False, real_path="/abs/path/config.py"

# 2. 使用 digest 进行编辑
edit_result = FileOps.edit(
    "config.py",
    old_string='DEBUG = False',
    new_string='DEBUG = True',
    digest=result["digest"],
)
print(edit_result["diff"])

# 3. 使用更新后的 digest 链式编辑
FileOps.edit(
    "config.py",
    old_string="LOG_LEVEL = 'info'",
    new_string="LOG_LEVEL = 'debug'",
    digest=edit_result["digest"],
)
```

### 创建新文件

```python
# 新文件不需要 digest
result = FileOps.write("notes.txt", "Hello, World!")
print(result["digest"])
```

### 覆盖已有文件

```python
r = FileOps.read("notes.txt")
FileOps.write("notes.txt", "更新后的内容。", digest=r["digest"])
```

### 追加内容到已有文件

```python
r = FileOps.read("log.txt")
FileOps.write("log.txt", "\n新条目。", digest=r["digest"], mode="append")
```

### 符号链接处理

```python
r = FileOps.read("link.txt")        # 允许；r["is_symlink"] == True
# 将 real_path 传给 edit/write，避免符号链接被拒绝
FileOps.write(r["real_path"], "安全写入", digest=r["digest"])
```

### 替换所有匹配项

```python
r = FileOps.read("todos.md")
FileOps.edit("todos.md", "TODO", "DONE", digest=r["digest"], replace_all=True)
```

### 使用 start_line 消歧

```python
r = FileOps.read("script.py")
# 存在两处匹配，选择最接近第 42 行的那处
FileOps.edit("script.py", "return result", "return value",
             digest=r["digest"], start_line=42)
```
