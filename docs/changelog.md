---
title: 更新日志
summary: toolregistry-hub 项目的版本更新历史和变更记录
description: 详细记录了 toolregistry-hub 从 0.4.14 版本以来的所有功能更新、修复和改进
keywords: changelog, 更新日志, 版本历史, 变更记录
author: Oaklight
---

# 更新日志

本页面记录了 toolregistry-hub 项目从首个正式发布版本 0.4.14 以来的所有重要变更。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，并在需要时保留项目自身的分类方式。

## [Unreleased]

### 新增

- **读取、抓取与搜索的端侧分页（core #418 L1，hub #277）**：`web-search` 接受 `offset`、`limit` 与 `max_bytes`，返回带 `next_offset`/`has_more`/字节元数据的 `SearchResultPage`（来自 `polyseek`）；`web-fetch_content` 接受仅关键字参数 `offset`、`limit` 与 `max_bytes` 并透传给 `polyfetch`，其 `metadata` 报告 `next_offset`/`has_more`；`reader-read` 接受 `max_bytes` 作为整个返回内容的 UTF-8 字节硬上限，并保留范围/总行数/续读头部；`fs-grep` 接受 `offset`、`limit` 与 `max_bytes`，返回带分页元数据的 `GrepPage`，并保留 `max_results` 作为 `limit` 的旧别名；`file_ops-read` 通过 `filewright` 更新获得 `max_bytes` 以及 `total_lines`/`next_offset`。所有现有调用仍保持返回结果头部行为不变。
- **看板工具**（`board` 命名空间）：按项目持久化的任务追踪，数据保存在一个本地 SQLite 文件。包含 `board-create_project`、`board-list_projects`、`board-archive_project`、`board-create_entry`、`board-get_entry`、`board-update_entry`、`board-update_status`、`board-delete_entry`、`board-list_entries` 与 `board-view`。条目带状态、优先级、截止日、标签、负责人与链接；id 为 `<PROJECT_KEY>-<n>`，序号永不复用。所有时间戳（`created_at`、`updated_at`、`closed_at`、`deleted_at`）由服务端按 UTC 生成，且不接受为参数。数据库路径依次从显式 `db` 参数或 `--db`、`TOOLREGISTRY_HUB_BOARD_DB`、XDG 状态目录解析。
- **独立 admin 命令**：`toolregistry-hub admin` 在独立进程中提供核心 admin 面板并挂载 Kanban 扩展（`/ext/board`，资源位于 `assets/ext/board/`）。参数：`--host`、`--port`、`--token`/`--token-file`、`--config`、`--db`、`--no-banner`。非 loopback 监听且无 token 时拒绝启动。MCP 守护进程与面板共享同一个 SQLite 文件。
- **评审加固**：`PATCH /ext/board/entries/<ref>` 与其他字段一起校验 `status`，被拒绝的请求不写入任何字段；`POST` 与 `PATCH` 一样拒绝未知字段；存储层失败返回 503。两个进程同时冷启动时，WAL 切换会重试而不是让其中一次调用失败。`force` 删除的项目 key 会保留序号，重建后继续累加；归档项目拒绝新的写入。

### 变更

- **Hub 注册表策略移入 core/server 配置（route B，hub #270）**：包内预设
  `data/tools.yaml` 现在设置 `think_augment: true` 与 `tool_discovery: true`，
  `toolregistry-server` 0.14.0 会在其构建的每个注册表上应用这两个字段以及通用
  的 `unconfigured_tool_hook`。Hub 自己的 `HubApp` 类与 `configurable_hook`
  已删除；启动器使用带 Hub 身份标识的服务器 `App`，保持包内预设只存在于内存，
  并把 `--tool-discovery` / `--no-tool-discovery` 与 `--think-augment` /
  `--no-think-augment` 映射到当前进程的对应配置字段。这些标志现在是三态覆盖：
  省略时由配置文件决定（包内预设保持两项开启，因此默认调用行为不变；未声明
  这些字段的自定义配置现在遵循服务器默认值，`think_augment` 关闭、
  `tool_discovery` 未设置）。
- **升级到 toolregistry-server 0.14 与 toolregistry 0.25**：依赖下限改为
  `toolregistry-server>=0.14.0` 与 `toolregistry>=0.25.0,<1.0.0`（含
  `server_core`、`server_openapi` 与 `server_mcp` extras），Docker 基础镜像
  升级到 `oaklight/toolregistry-server:0.14.0`。

### 变更

- **网页获取改由 `polyfetch` 提供**：移除内嵌的 `Fetch` 实现，
  `toolregistry_hub.fetch` 现在是 `polyfetch.Fetch` 的薄边界封装。
  `web-fetch_content` 工具名、签名（`url`、`timeout`、`proxy`、`strategy`）、
  结果 schema、配置项（Jina API 密钥、CDP 与 VeilRender 设置、URL 缓存、出站
  策略、响应大小上限）与元数据（标签、hints、标题、输出 schema、
  `locality="remote"`）保持不变。新增 `fetch` extra（依赖
  `polyfetch>=0.1.0`），`server_core` 包含 `toolregistry-hub[fetch]`，
  `Fetch`/`FetchError` 改为惰性加载，裸安装无需 `polyfetch` 也能导入。Hub
  不注册 `polyfetch` 额外的 `web-fetch` 或 `web-list_formats` 工具：预设仍只
  暴露 `web-fetch_content`。
- **学术搜索迁入 `polyseek`**：`toolregistry_hub.academics` 现在是薄封装，从
  `polyseek` 再导出 `AcademicSearch`、`ArxivSearch`、`OpenAlexSearch`、
  `PaperResult` 与 `AcademicSearchBackendError`；重复的 OpenAlex/arXiv 引擎与
  调度器代码已移除。工具名（`academics-search`、`academics-list_engines`）、查询
  参数（`engine`、`count`、`fallback`、`timeout`）、环境配置
  （`ACADEMIC_SEARCH_PRIORITY`、`OPENALEX_MAILTO`、`OPENALEX_API_KEY`）以及工具
  元数据（标签、hints、defer 与 `Academic Search` 标题）保持不变。新增
  `academics` extra（依赖 `polyseek>=0.17.0`），`polyseek` extra 下限提升到
  0.17.0，`server_core` 包含 `toolregistry-hub[academics]`，学术导出改为按需
  加载，因此裸安装无需 `polyseek` 也能导入。
- **文件操作改由 `filewright` 提供**：移除内嵌的 `FileOps` 实现，
  `toolregistry_hub.file_ops` 现在包装 `filewright.FileOps`，通过新增的
  `filewright` extra 安装（`filewright>=0.13.0`，已包含在 `server_core` 中）。
  Hub 在边界处附加标签、执行提示与输出 schema；`file_ops-read`/`edit`/`write`
  的名称、签名、schema 与提示保持不变，其余 `filewright.FileOps` 方法在同一
  命名空间下新增 `file_ops-apply_patch`、`file_ops-stat`、
  `file_ops-read_chunk`、`file_ops-write_chunk`、`file_ops-copy`、
  `file_ops-move` 与 `file_ops-delete`（其中六个分块、元数据与管理工具延迟
  加载，且所有工具都带 `file_system` 标签，因此 `--profile remote` 仍会禁用
  整个命名空间）。`FileOps` 改为惰性加载，裸安装缺少该 extra 时抛出指明
  extra 的 `ImportError`。
- **升级到 toolregistry-server 0.13 与 toolregistry 0.24**：依赖下限改为 `toolregistry-server>=0.13.0` 与 `toolregistry>=0.24.0`（含 `server_core`、`server_openapi` 与 `server_mcp` extras）。启动器使用服务器的 gateway 与 CLI；已弃用的核心导入路径（`toolregistry.netpolicy`、`toolregistry.parameter_models`）替换为规范模块。
- **网关管理面板取代 `--admin-port`**：移除了 Hub 专属的 `--admin-port` 参数和 `HubApp` 的管理面板启动逻辑。管理面板现在是网关前端：在 `openapi`、HTTP `mcp` 传输或 `gateway` 上传入 `--admin --admin-token-file PATH`（或 `--admin-token TOKEN`），面板在同一端口的 `/admin` 提供。带 Kanban 标签页的独立 `toolregistry-hub admin` 命令保持不变。依赖 `--admin-port` 的命令属于破坏性变更。
- **Docker 镜像基于 `oaklight/toolregistry-server:0.13.0`**：镜像改为基于服务器基镜像构建，默认命令为 `toolregistry-hub gateway --host=0.0.0.0 --port=8000`。Compose 只运行一个 `gateway` 服务，不再使用 Caddy 加三个后端的服务栈；`docker/Caddyfile` 已删除。网关在同一端口提供 `/openapi`、`/mcp`、`/sse` 与可选的 `/admin`。破坏性变更：旧 Compose 服务名与独立管理端口不再存在。
- **`bashtool` 与 `polyseek` 改为可选 extras**：新增 `bashtool`（`bashtool>=0.4.0`）与 `polyseek`（`polyseek>=0.16.1`）extras，取代 git submodule 嵌入。Hub 直接导入已发布的上层包，在边界处附加 `@tool_metadata` 声明，并把两个 extra 都加入 `server_core`（因此 `server`、`server_openapi` 与 `server_mcp` 都会包含它们）。裸 `import toolregistry_hub` 不再需要这两个包；`BashTool` 与搜索导出改为惰性加载，缺少对应 extra 时抛出明确的 `ImportError`。

### 移除

- **`HubApp` 与 `configurable_hook`**：Hub 不再定义带有注册表策略的
  `toolregistry_server.App` 子类，也不再提供提供方专用的注册后钩子。注册表设置
  通过 `apply_registry_config` 从预设/配置读取，未配置工具由服务器通用的
  `unconfigured_tool_hook` 自动禁用；`toolregistry_hub.server.app` 现在只通过
  `HubServerApp` / `create_app` 提供 Hub 身份标识、包内预设的内存模式行为以及
  启动器标志覆盖。

### 移除

- **不再使用的内置获取模块**：Hub 与
  `_vendor/zerodep.lock.json` 中移除 `_vendor/cdp.py`、
  `_vendor/websocket.py`、`_vendor/readability.py`、`_vendor/soup.py` 与
  `_vendor/useragent.py`；保留 `httpclient`、`structlog` 与 `scheduler`，
  分别供天气/版本检查、日志与 cron 调度使用。
- **内嵌的 `bashtool` / `polyseek` 源码与 shim**：移除 `.gitmodules`、`src/toolregistry_hub/bashtool/_core`、`src/toolregistry_hub/polyseek/_core`、`toolregistry_hub.bashtool` 与 `toolregistry_hub.polyseek` 挂载包、MANIFEST/package-data/CI 中的 submodule 处理，以及重复的 `tests/polyseek` 测试套件。请直接使用 `bashtool` 与 `polyseek`；Hub 保留 `toolregistry_hub.bash_tool` 与 `toolregistry_hub.polyseek_tool` 用于工具注册。
- **`todolist-update`** 与 `TodoList` 工具类：由 `board` 命名空间取代。旧工具不保存任何状态，每次调用都会覆盖整张列表。依赖 `todolist-update` 的提示词与客户端属于破坏性变更；状态词汇仍作为输入别名保留（`planned` → `todo`、`pending` → `in_progress`、`completed` → `done`、`canceled` → `cancelled`）。

### 修复

- **启动器：分离 hub 警告覆盖所有 `local-hub` 带值选项**（#272）：启动器现在从已安装的服务器 CLI 解析器派生带值选项集合，不再维护手写表。此前缺少 `--regex-budget`、`--openapi-path`、`--mcp-path`、`--sse-path`、`--admin-path`、`--admin-token`、`--admin-token-file`、`--tools-list-ttl-ms`、`--tools-list-cache-scope` 以及服务器 0.13 的连接选项，导致 `local-hub --admin-token ensure` 把 `ensure` 读成动作而不打印提示警告。这是警告/可见性修复；hub 的启动行为不变。
- **发布：Docker 镜像从已发布的 wheel 产物构建**（#273）：发布工作流现在把 `dist` 产物传给可复用的 Docker 工作流，后者通过 `LOCAL_WHEEL` 安装本次构建的精确 wheel，不再依赖 PyPI CDN 传播时序。test-release 工作流也改用本地 wheel。手动 Docker 工作流仍从 PyPI 安装，但其等待步骤改为用 `pip download` 验证精确版本，而不是 grep simple 索引。
- **工具标签与提示元数据审计**：`file_ops-read` 现在标记为 `read_only` + `file_system`，不再带 `destructive`，与其 `readOnlyHint` 一致；`file_ops-write` 声明 `idempotentHint: false`，因为追加模式不是幂等的；`cron-list` 只带 `read_only`（去掉 `privileged`）；`academics-list_engines` 与 `web-list_engines` 只带 `read_only`（去掉 `network`，因为它们只是本地自省）；`bash-execute` 声明 `locality="local"` 并使用 bashtool 的搜索提示。看板工具属于服务端管理的应用状态，因此去掉 `file_system`，保留每个方法的 `read_only` 或 `destructive` 标签。随包发布的 `tools.yaml` 不再声明命名空间级 `tags`，它此前会覆盖每个方法的标签（例如抹掉看板读取工具的 `read_only`，并让 `file_ops-read` 带有 `destructive`）。行为变化：在 `--profile remote` 下，`cron-list` 与只读 `board-*` 工具现在可用，而 `board-delete_entry` 与 `board-archive_project` 仍然禁用；`--profile local` 仍会禁用网络工具。

## [0.13.0] - 2026-11-10

### 变更

- **CLI 改为启动器**（#269）：`HubCLI` 及其 dispatch 已删除。`main()` 解析预设、翻译命令（`openapi` → `gateway --openapi`，`mcp --transport streamable-http|http` → `gateway --mcp`，`sse` → `gateway --sse`，stdio 保持直连），把 Hub 专属标志交给 `HubApp`，注入 `--config`，打印 Hub 横幅，并运行 `toolregistry_server.cli.CLI`。`gateway`、`local-hub`、`hub-shim` 与 `keys` 原样透传。
- **本地客户端共享一个常驻 hub**（#269）：`toolregistry-hub local-hub run|ensure` 提供一个共享后端，stdio 客户端通过 `toolregistry-hub hub-shim --name ...` 接入。启动器设置 `TOOLREGISTRY_LOCAL_HUB_COMMAND=toolregistry-hub`，读取该变量的服务器会通过 Hub 启动器启动分离的 hub。toolregistry-server 0.9.0 不读取该变量：它分离启动的 hub（`local-hub ensure`，或未加 `--no-spawn` 的 `hub-shim`）是 `toolregistry-server local-hub run --config <预设>`，会提供预设工具，但不应用 Hub 专属辅助功能（discovery 辅助工具、`toolcall_reason` 注入、管理面板），此时启动器会在 stderr 打印警告。前台 `run` 动作仍使用 Hub app。仅支持 POSIX；以此方式启动的 hub 必须提供 `--keys-db`。

- **Hub 现在是预设 + 启动器**（#257）：注册由服务器的 `SourceManager` 负责，运行期 add/remove/retry 与 `--config-reload` 都归 `toolregistry-server`，Hub 不再保留 watcher 或来源 diff。`openapi` 与 HTTP MCP 传输由服务器 gateway 提供且只启用一个前端；`mcp --transport stdio` 仍由 MCP 服务器直接提供，因为 gateway 没有 stdio 前端。`--profile`、`--config-reload`、`--no-config-write`、`--tokens`、`--backend`、`--server-url` 与 tools/list 缓存参数行为不变。依赖下限为 `toolregistry>=0.21.0` 与 `toolregistry-server>=0.9.0`。
- **默认工具集就是随包预设**（#257）：`data/tools.yaml` 是内置列表的唯一来源——默认加载它，运行期来源变更只留在内存，不再改写包内文件。预设现在与实际提供的工具一致：新增 `weather` 与 `academics`，移除各个独立搜索后端（改由统一的 `web` 搜索在调用时选择后端）。测试把实际服务集与预设绑定，二者不会再漂移。
- **工具元数据改为在定义处声明**（#257）：标签、`defer`、执行提示、标题与输出 schema 以 `@tool_metadata(...)` 声明在工具方法上，由 core 的 `Tool.from_function` 应用；注册后的回放处理已完全移除。命名空间级默认值只存在于声明它们的工具上：注册到 Hub 命名空间的第三方工具不会再获得隐式的标签、`defer` 或提示，必须自行声明。
- **工具结果带有类型化返回注解**（#267、#268）：每个声明了 `output_schema` 的工具都返回一个 `TypedDict`，精确对应这些键，嵌套结构同样带类型；测试要求任何带声明 schema 的工具都必须有这个注解。其余结构化结果也已补上类型：`CronTool.create`/`delete` 返回 `CronJob`，`FileSearch.grep` 返回 `list[GrepMatch]`，`FileReader.read_image` 返回由 core 内容块类型构造的 `list[ContentBlock]`。静态检查器因此能看到各工具实际产出的结果。对外发布的 `outputSchema` 不变；这些注解目前是文档用途，也是未来 core 推导的输入。

### 移除

- **Hub 自己的热重载、引擎探测与输出 schema 表**（#257）：`server/hot_reload.py` 及其 watcher、`server/_compat.py` 中的 `SERVER_HAS_*` 探测、`server/output_schemas.py` 均已删除；它们发布的声明现在与工具定义放在一起。

## [0.12.1] - 2026-11-09

### 修复

- **`server_openapi` extra 会自行安装 gateway 后端的依赖**（toolregistry-server 0.9.0）：从 0.9.0 起 `toolregistry-server[openapi]` 是空别名，而 Hub 的 `openapi` 命令只要服务器提供 gateway 就通过其 ASGI 后端提供服务（0.8.0 起即如此）。在 0.9.0 之后全新 `pip install toolregistry-hub[server]` 会缺少 FastAPI 与 uvicorn，并在启动时失败。该 extra 现在直接列出 `fastapi>=0.119.0` 与 `uvicorn[standard]>=0.24.0`，因此在 0.8.x 与 0.9.x 两个下限上都能安装；启动代码不变。这是过渡措施：该 extra 将在 #257 中改为 `toolregistry-server[gateway]`。参见[安装](get-started/installation.md)。

## [0.12.0] - 2026-11-08

### 新增

- **`tools.jsonc` 热重载**（#144）：加上 `--config-reload` 后，运行中的服务会监听配置文件（按 mtime/size 轮询，不引入新依赖），并对活动注册表做 source 级 diff：新增的 source 会被注册，删除的 source 会被注销，离开配置范围的 source（`enabled: false`，或被 `mode`/`disabled`/`enabled` 过滤）只禁用而不注销，声明发生变化的 source 会重新注册。仅调整列表顺序不算变更。非法配置只记录警告并被忽略，当前注册表继续服务。启动后的第一次轮询总会执行，因此注册表构建完成到 watcher 启动之间的编辑不会丢失。从文件中删除 `tool_metadata` 条目后，该项设置会保留到重启，因为这些字段同样可由管理面板写入；面板可以立即重置。watcher 按进程生效且默认关闭；内置默认工具列表没有文件可监听，多服务部署的跨进程协调不在本次范围内。

### 修复

- **`openapi --backend` 现在会透传**：Hub 显式构造 `serve_openapi` 参数，此前丢弃了 server 的 `--backend`，因此 `toolregistry-hub openapi --backend httpserver` 实际仍运行 FastAPI。该标志现在会传给 `HubApp.serve_openapi`，默认值仍为 `fastapi`；CLI 参考已记录两种后端。
- **配置热重载绕过 `--profile`**（#234）：reload 注册的 source 没有经过部署 profile 过滤，因此修改其声明后，在 `--profile remote` 下可能重新暴露 `file_system`、`destructive` 或 `privileged` 工具（`--profile local` 下则是 `network` 工具）。现在 reload 会用与启动注册表相同的标签映射过滤本次新注册的工具，不影响已经注册的工具。
- **Hub 默认元数据会在每次 reload 时重置管理面板编辑**（#232）：`apply_hub_overrides` 每次应用 diff 都会把 `_TOOL_METADATA` 重放到整个注册表，因此从管理面板修改的 `tags`、`defer`、`title`、`search_hint` 或执行提示会被下一次无关的配置变更静默覆盖。现在 `reload_registry` 把它本次注册的工具名传给 `on_reload`，回调只处理这些工具。已存在的工具保持当前值；本次 reload 注册的工具仍会获得 Hub 默认值，文件中的 `tool_metadata` 之后仍然优先。
- **零工具的 source 不再在每次 reload 时重新注册**（#233）：空工具名集合过去同时表示「被排除」「注册失败」「注册成功但没有工具」，diff 因此把三种情况都当成需要重新注册，导致不 advertise 工具的 MCP 服务器在每次无关配置变更时都重连。现在按 source 记录 `applied`、`excluded` 或 `failed`：已应用但零工具的 source 不再重注册，失败的会重试，被排除的进入范围后才注册。
- **裸安装现在会一并安装核心库**（#226、#225）：`[project].dependencies` 原本为空，`pip install toolregistry-hub` 不会安装 `toolregistry_hub` 真正 import 的任何东西——所有工具类都继承 `toolregistry.Tool`，`file_search` 还依赖 `toolregistry.parameter_models`。核心库此前只通过 `server` extras 间接到位，所以服务器部署正常，而文档中的库模式快速开始（`pip install toolregistry-hub` 后 `from toolregistry_hub import Calculator`）会报 `ModuleNotFoundError`。现在 `toolregistry>=0.19.0,<1.0.0` 是运行时依赖，与 `toolregistry-server>=0.7.0` 已有的下限一致，并新增打包测试防止回退。该问题影响所有已发布版本，包括 0.11.0。
- **关闭 discovery 的构建不会再被自动拉起**（#241）：`build_registry(enable_discovery=False)` 现在会把注册表的 tool-discovery 模式固定为 `off`。core 0.20 默认为 `auto`，配置热重载注册 deferred 工具时会从 change callback 里启动 discovery，加入 `discover_tools`/`call_deferred`，并在重载迭代工具表时修改它（`RuntimeError: dictionary changed size during iteration`）。

### 变更

- **响应大小上限可配置**（#247）：`Fetch(max_response_size=...)` 为每个 HTTP 响应体设置字节上限，并校验为正整数；省略时读取 `FETCH_MAX_RESPONSE_SIZE`，仍未设置则默认 10 MiB。解析后的值通过同一参数传给 markdown 协商、原始抓取、Jina Reader 与 VeilRender，`tools.jsonc` 的 `kwargs` 条目也和其他构造参数一样透传。按策略分别设限仍待测量后再定。
- **超限错误会标注实际应答的端点**（#245）：当超限响应体来自 Jina Reader（`r.jina.ai`）、配置的 VeilRender 端点或重定向到的另一主机而非目标页面时，错误文案为 `response from 'r.jina.ai' for 'example.com' exceeds ...`；读取端点或重定向目标与目标同主机时仍保持单一主机名形式。文案只出现主机名，不出现解析地址，抛出时仍使用 `from None`。
- **0.12.0 抬升依赖下限**（#249）：`toolregistry>=0.20.1`、`toolregistry-server>=0.8.0`（含 `server_core`、`server_openapi`、`server_mcp` extras）。0.12.0 不再支持 core 0.19.x 或 server 0.7.x。
- **Fetch 出站策略收敛到 core**（#249）：`toolregistry_hub.url_policy` 现在只是 `toolregistry.netpolicy.validate_outbound_url` 的薄封装，保留 fetch 专用的 http/https 限制与 `FetchPolicyError` 映射，删除了重复的特殊网段与 DNS 逻辑。允许/拒绝判定不变，包括运维开关与「错误不含解析地址」的约束；拒绝与解析失败的消息改用 core netpolicy 的统一文案，不再由 hub 自行拼接。core 会缓存成功的解析结果 60 秒；失败不缓存。
- **内置 `httpclient` 0.6.4 → 0.7.1**（zerodep `48606bf`）：重定向到其他源时不再转发 `Authorization`、`Proxy-Authorization` 与 `Cookie`，Digest 认证只在请求仍位于凭据所属源时尝试（#287）；多成员 gzip 响应体现在会逐成员解压，而不再只解压第一个；`Client`/`AsyncClient` 与便捷函数新增可选参数 `max_response_size`，用于限制缓冲响应体，超限时抛出 `ResponseTooLargeError`。该参数默认 `None`，现有调用仍按原样缓冲，`stream=True` 的响应也不会被限制。Hub 代码无需改动。
- **工具名现在对客户端安全且风格统一**（#186，**破坏性变更**）：命名空间不再包含 `/`，冗余前缀也已去除。`web/websearch-search` → `web-search`、`web/websearch-list_engines` → `web-list_engines`、`web/fetch-fetch_content` → `web-fetch_content`、`fs/file_search-*` → `fs-*`、`fs/path_info-info` → `fs-info`；各搜索服务分别注册为 `brave-search`、`tavily-search`、`searxng-search`、`brightdata-search`、`scrapeless-search` 与 `serper-search`。所有名称现在都匹配 `[A-Za-z0-9_.-]{1,64}`，客户端可原样放入各家 API 的函数名字段。HTTP 路径随之调整（`/tools/fs/glob`、`/tools/web/search`）。新增回归测试，断言默认注册表与随包发布的 `data/tools.yaml` 只会注册客户端安全且不重复的名称。请同步更新提示词、已保存的工具名以及按命名空间配置的条目。

### 安全

- **CDP 渲染的 HTML 在传输前检查大小**（#246）：`_render_with_cdp` 原先通过一次带 `returnByValue` 的 `Runtime.evaluate` 读取完整的 `document.documentElement.outerHTML`，因此巨大或恶意的 DOM 会越过 WebSocket 并在 hub 中实体化，任何上限都来不及生效。现在先探测页面长度，超过配置的上限（默认 10 MiB）时直接抛出 `FetchError`，不再求值 `outerHTML`；探测结果不可读时按未知大小处理并拒绝内容。探测与读取之间 DOM 可能增长，因此收到的字符串会再次测量，超限页面依旧拒绝。该探测统计 UTF-16 码元，因此刚好低于上限的页面按 UTF-8 计仍可能占用约三倍上限——正常情况下探测限制传输量，返回的字符串则始终不超过上限，但两种测量都不是精确的字节数。错误消息只包含调用方提供的 host 与上限，绝不含解析后的地址。VeilRender 的 HTML 受其请求配置的 body 上限约束（默认 10 MiB；JSON 字符串不会比它编码的字符更短），因此无需另行检查；docstring 已说明这一点。
- **Fetch 增加出站地址策略**（#240，引用）：`fetch_content` 现在会在发出任何请求前校验调用方提供的 URL 与代理。仅允许 http/https；主机名解析出的每个地址都必须是全球可路由地址（回环、RFC 1918、链路本地（含 `169.254.169.254`）、CGNAT、组播、NAT64、6to4、Teredo、ORCHID、文档/基准测试网段均拒绝），解析失败同样拒绝。IPv4-mapped 与 NAT64 内嵌地址按 IPv4 判断。重定向采用事后校验：当 `response.url` 指向私有地址时丢弃响应体并抛出 `FetchPolicyError`。CDP 在导航后校验 `document.location.href`；VeilRender 校验 `metadata.url`；两者在无法确认最终地址时拒绝返回内容。运维人员可用 `Fetch(allow_private_hosts=True)`、`FETCH_ALLOW_PRIVATE_HOSTS=1` 或 `tools.jsonc` 中的构造参数显式开启；不提供逐次调用开关。残余风险：连接时会再次解析 DNS（重绑定窗口）；连接期地址固定仍未提供。上述盲重定向请求已由下方 #250 的逐跳校验处理。
- **Fetch 限制响应体大小**（#243）：所有请求——markdown 协商、原始抓取、Jina Reader 调用与 VeilRender——现在都会向内置 HTTP 客户端传入 10 MiB 的 `max_response_size`；超大的 `Content-Length` 在读取任何 body 之前即被拒绝，chunked body 一旦越过上限也会立即停止。`ResponseTooLargeError` 会映射为 `FetchError`，消息包含调用方提供的 host 与上限，绝不含解析后的地址。此前整个响应体会先被完整缓冲，然后才做 content-type 检查，因此单个数 GB 的响应即可把共享 hub 打到 OOM。
- **重定向改为逐跳校验**（#250）：`fetch.py` 现在以 `follow_redirects=False` 调用内置客户端，每一跳的 `Location` 先相对于当前 URL 解析，再用同一出站策略校验，通过后才发下一跳。指向私有地址的重定向链会在连接该地址之前被拒绝，而不是先跟随、再丢弃响应体。内置 `httpclient` 升级到 0.7.2（zerodep `0665306`），新增 `follow_redirects`；markdown 协商、原始抓取、Jina Reader 与 VeilRender 全部使用。跨源重定向会删除 `Authorization`、`Proxy-Authorization` 与 `Cookie`，令牌不会被重放到其他主机。连接仍不会固定到已校验的地址，因此校验与连接之间的 DNS 重绑定仍可能存在（zerodep #305）。
- **CDP 的地址与 HTML 改为原子读取**（#246 后续）：`_render_with_cdp` 现在用一次 `Runtime.evaluate` 同时取回 `{url, html}`，导航无法在地址校验与 HTML 读取之间插入。快照中的地址在返回 HTML 之前校验；长度探测与 Python 侧二次测量保持不变。超限错误现在写明测量单位——探测为 UTF-16 码元，收到的字符串为码点——host 取自共享的 `_url_host()`。

## [0.11.0] - 2026-10-23

### 新增

- **`FileSearch` 遵循 `.gitignore`**（#73）：当搜索根目录位于 Git 仓库内时，`glob()`、`grep()` 与 `tree()` 默认跳过被忽略的路径，结果不再被 `node_modules/`、`__pycache__/` 与构建产物填满。新增的无依赖 `toolregistry_hub.gitignore` 匹配器按层级读取规则（先根目录文件，再叠加嵌套文件），支持取反、仅目录规则、锚定、`**`、`?` 与字符类，并保留 Git 的规则：被忽略目录下的路径无法再被取反重新包含。三个工具都新增 `respect_gitignore` 参数（`None` 表示跟随仓库、`True` 表示始终应用根目录下的规则、`False` 表示关闭）；显式传给 `grep()` 的文件总是会被搜索。
- **为结构化工具声明结果 Schema**（#189）：十个工具现在会发布 MCP `outputSchema`，并在文本块之外返回 `structuredContent`，客户端可以直接把结果当作数据读取，而不必再从文本块里重新解析 JSON：`weather-get_current`/`get_forecast`/`get_astronomy`、`datetime-convert_timezone`、`file_ops-read`/`edit`/`write`、`fs/path_info-info`、`web/fetch-fetch_content` 与 `bash-execute`。这些 Schema 通过新增的 `toolregistry_hub.server.output_schemas` 表声明在 `ToolMetadata.extra["output_schema"]` 上，描述每个工具必定返回的键；不含 `required` 列表并设置 `additionalProperties: true`，因此上游 API 省略某个字段时（`fs/path_info-info` 对不存在的路径只返回 `{"exists": false}`）也不会与已发布的 Schema 冲突。返回数组的工具（`fs/file_search-glob`/`grep`、`web/websearch-search`、`academics-search`）有意不做声明，因为 MCP 的 `structuredContent` 必须是对象。
- **内置工具集声明 MCP 执行提示**（#280）：所有工具现在都会声明 `readOnlyHint`，多数还会声明 `destructiveHint`、`idempotentHint` 与 `openWorldHint`，使 MCP 宿主可以自动批准只读调用（`datetime-now`、`weather-*`、`websearch-search`、`academics-search`、`reader-*`、`fs/*`、`think`、`calculator`、`unit_converter`、`todolist`），并把确认留给 `bash-execute`、`file_ops-edit`/`write` 以及 `cron-create`/`delete`/`shutdown`。`file_ops-read` 现在正确声明为只读，而不再继承命名空间的破坏性标记；`cron-list` 为只读。主要入口还设置了人类可读的标题。
- **Hub 元数据覆盖支持 `title` 与执行提示**：`_TOOL_METADATA` 条目可在命名空间或方法级别设置 `title`、`read_only_hint`、`destructive_hint`、`idempotent_hint` 和 `open_world_hint`。当前安装的 `toolregistry` 未定义的字段会被跳过，因此 Hub 在较旧的 core 上仍可正常工作。

### 修复

- **`bash-execute` 的拒绝列表依据 `rm` 删除的内容判断，而不是路径写法**（#6）：`rm -rf /tmp/build`、`/srv/app/cache`、`/etc/nginx/cache` 重新可用，而根目录、系统目录名本身、无法重装的目录（`/usr/lib`、`/boot`、`/dev`、`/var/lib`、`/etc/ssh` 等）、`$HOME`/`~`、`.`/`..` 及其 Shell 写法（`//etc`、`./`、`/et?`、`/{etc,usr}`）仍被阻止。只判断 `rm` 自己的操作数，因此 `echo 'rm -rf /'` 可以执行。命令在引号之外的 `;`、`&`、`|` 与换行处切分，分组与复合语法会被剥离（`( … )`、`{ …; }`、`!`、`then`/`do`、case 分支、函数体），命令替换（`$(…)`、反引号）与 `find -exec` / `sh -c` / `bash -lc` 负载都会被检查，无操作数的 `xargs` 会被拒绝，GNU 长选项的无歧义前缀（`rm --rec -f`）也能识别。行为来自本版本固定的 `bashtool` 0.3.2 + 0.3.3；镜像用例位于 `tests/test_bash_tool.py`，Bash 工具文档的安全章节已更新为新规则。
- **`todolist-update` 会确认简单更新，而不再返回 `None`**（#212）：`format="simple"` 是默认值，而该方法以 `return None` 结束，因此最常见的调用会把字面量 `"None"` 交给模型——模型无法分辨"已记录"与"什么都没发生"，这与 #185 和 #202 在别处修复的问题相同。默认路径现在返回 `"todo list updated"`（输入为空时返回 `"todo list cleared"`），返回类型标注为 `str`，markdown/ascii 输出保持不变。
- **`cron-shutdown` 会确认已停止，而不再返回 `None`**（#202）：该方法此前标注为 `-> None`，因此 `tools/call` 会把字面字符串 `None` 交给模型，看起来像调用失败或没有结果。现在返回 `"scheduler stopped"`。连同 #185（`think`）在内，这是 `build_registry()` 产出的工具中最后一个 `NoneType` 返回值。
- **SearXNG 与 Bright Data 超时现在是错误，而不是空结果**（#211）：这两个引擎是 #193 一类问题中的最后两个，超时时返回 `[]`，使得在故障期间固定引擎的查询看起来像"这个话题没有结果"。现在两者都会像其他引擎一样抛出 `SearchBackendError`，消息中包含"timed out after Ns"；请求成功但没有结果时仍返回 `[]`，`auto` / `parallel` 会回退到其他引擎而不是报告空结果。
- **Reddit 超时现在是错误，而不是空结果**（#205）：`reddit` 是 `_ENGINE_REGISTRY` 中最后一个在 Arctic Shift 超时时仍返回 `[]` 的引擎，因此在服务故障期间指定 `engine="reddit"` 会被误认为「该话题没有帖子」——正是 #193 描述的症状，只是换了一个引擎。现在它与其他引擎一样抛出 `SearchBackendError`；请求成功但没有帖子的情况仍返回 `[]`。`auto` 与 `parallel` 会改回退到其他引擎，而不是报告空结果。
- **`think` 返回确认信息而非 `None`**（#185）：该方法原先标注为 `-> None` 并以裸 `return` 结束，导致每次 `tools/call` 都把字面量 `"None"` 交给模型——在对话记录中毫无意义，还容易被当成失败标记。现在返回类似 `"[reasoning] probe recorded"` 的确认（未提供 `focus_area` 时只包含模式名）。

### 变更

- **服务端依赖下限提升到 `toolregistry-server>=0.7.0`** (#187)：服务端现在会把数据类工具结果结构化编码，因此 `web/websearch-search` 与 `academics-search` 在文本块中返回真正的 JSON 对象（`title`、`url`、`content`、`score` 等），而不再是 Python `repr()` 字符串。hub 侧 API 不变。
- **开发者本地的 `.env` 不再改变测试集合**（#210）：`tests/websearch/test_brightdata_engines.py` 在模块作用域调用 `load_dotenv()`，导致其后收集的所有测试都继承了这些键，其他模块里的 `skipif` 守卫不再跳过——存在 `.env` 时，需要联网的模块会发起真实 API 请求并因配额或响应结构变化而失败，不存在时则跳过。现在该调用只位于 `if __name__ == "__main__":` 之下；`test_debug_google_apis.py` 与 `test_serper_integration.py` 标注 `pytestmark = pytest.mark.integration` 并默认被排除（需要时用 `pytest -m integration` 运行）；若新模块再次在导入作用域调用 `load_dotenv()`，`tests/test_no_implicit_dotenv.py` 会失败。
- **vendored 的 zerodep 模块恢复为扁平布局并清除重复副本**：`soup` 与 `readability` 同时以单文件与包目录形式存在（`soup.py` + `soup/soup.py`），而 `cdp`/`websocket` 只有包形式，导致 `zerodep outdated` 无法识别它们。现在全部用 `zerodep add` 以默认（扁平）布局重新 vendor——这正是 CLI 与更新工作流期望的形式；包副本已删除，`zerodep outdated` 现在能报告全部九个模块。期间 `soup` 从 0.6.0 升到 0.8.1，`httpclient` 从 0.5.0 升到 0.5.1。Hub 业务代码无需改动。
- **`bash-execute` 超时现在属于错误**（#188、#190）：`BashTool.execute()` 在超时时抛出 `CommandTimeoutError`，而不再把 `{"timed_out": true, "exit_code": -1}` 当作成功结果返回，因此 MCP 会报告 `isError: true`，模型能知道命令为何没有输出。异常会携带被杀之前写入的部分 stdout/stderr。超时现在还会杀掉整个进程树——此前只杀掉 `shell=True` 的子进程，像 `sleep 300 &` 这样的后台子进程会继续运行。该行为来自本版本锁定的 `bashtool` 0.3.0。

### 修复

- **搜索引擎失败现在属于错误，而不再返回空列表**（#193）：`brave`、`tavily`、`serper`、`github` 与 `scrapeless` 在 HTTP 错误、超时、API key 耗尽以及响应无法解析时都返回 `[]`，调用方因此无法区分「没有结果」与「该引擎已损坏」——指定 `engine=` 时更像是一个不存在的话题。现在它们会抛出 `SearchBackendError`，与 `searxng` 和 `brightdata` 已有的策略保持一致。`auto` 与 `parallel` 仍会回退到其他引擎；只有确实无法完成的请求才会抛错，并以 `isError: true` 携带提供方的错误信息返回。

### 修复

- **`bash-execute` 拒绝列表的精度**（#191）：`eval`/`exec` 只有在作为被调用的命令时才会被拦截，因此 `find … -exec`、`grep eval` 与 `echo > eval.txt` 恢复正常。`rm` 的参数会被归一化，`rm -r -f /x`、`rm --recursive --force /x`、`rm -Rf /x` 与 `rm -rf /x` 一样被拦截，包括置于包装命令之后（`sudo -u root`、`env -i`、`nice -n`、`timeout`、`xargs`）以及 `find -exec`/`-execdir` 载荷和 `sh -c` 字符串之中。命令分段现在会按单个 `|` 切分，因此检查能覆盖管道两侧。`rm -rf ./build` 仍然允许。该行为来自本版本锁定的 `bashtool` 0.3.1。

## [0.10.0] - 2026-09-16

### 新增

- **学术搜索工具** — 新增 `academics` 命名空间，支持 OpenAlex 和 arXiv 引擎。OpenAlex 支持免密钥的 polite-pool 模式（通过 `OPENALEX_MAILTO` 配置）。优先级可通过 `ACADEMIC_SEARCH_PRIORITY` 配置。
- **GitHub 搜索引擎** — 通过 REST API 搜索 GitHub 仓库。公共仓库无需令牌；可选 `GITHUB_TOKEN` 以获得更高的速率限制，支持多密钥轮换。
- **Reddit 搜索引擎** — 通过 Arctic Shift API 搜索 Reddit 帖子（免费，无需认证）。查询需指定子版块（如 `r/python web scraping`）。
- **Docker CI 工作流** — 多架构（amd64 + arm64）Docker 构建集成到发布流水线。镜像发布到 DockerHub，名称为 `oaklight/toolregistry-hub-server`。
- **Test PyPI 发布工作流** — 向 Test PyPI 发布开发版本的 CI 工作流，Docker 构建支持 `testpypi` 标志。
- **管理面板 Caddy 路由** — 通过 `/admin/openapi/`、`/admin/mcp-http/`、`/admin/mcp-sse/` 集中访问管理面板，受 HTTP Basic Auth 保护。管理面板绑定与主服务相同的网络接口，兼容 Docker 网络。

### 变更

- **`toolregistry-server` 依赖**升级至 `>=0.6.0`。
- **适配 toolregistry 0.18.0** — 冻结 `Tool`/`ToolMetadata` 数据类和 `call_deferred` 集成。

### 修复

- **引擎 Schema 收窄** — `_configured_engine_names()` 现在包含所有已配置引擎（包括 reddit、github），而不仅限于优先级列表中的引擎。此前 `engine="reddit"` 和 `engine="github"` 会触发 API Schema 验证失败。
- **文件摘要丢失** — 修复 `file_ops-read` 输出截断时摘要丢失的问题。

### 改进

- **流式摘要** — `file_ops-read` digest_only 模式下使用流式摘要计算，提升性能。

## [0.9.3] - 2026-08-06

### 修复

- **发布 CI：构建时包含 git 子模块** — v0.9.2 发布时未包含 `bashtool` 子模块，导致导入时 `ModuleNotFoundError`。在发布 workflow 的 checkout 步骤中添加 `submodules: recursive`。

## [0.9.2] - 2026-08-06 [已撤回]

### 变更

- **BashTool 提取为子模块**：用 `bashtool` 子模块（v0.2.0）替代内联的 `BashTool` 实现。从默认拒绝列表中移除 `sudo`；新增 `BASHTOOL_UNSAFE` 环境变量以启用不受限模式。简化了 unsafe 模式测试。
- **Core 依赖提升至 `toolregistry>=0.15.0`**：确保用户获得 core 的执行栈重构（`ainvoke`、`aexecute_tool_calls`、按工具解析后端、MCP v2 兼容）。
- **Server 依赖提升至 `toolregistry-server>=0.4.3`**：确保 server 侧 MCP v2 兼容层与 core 匹配。

### 修复

- **用户配置 `tool_metadata` 覆盖 hub 默认值**：之前 hub 提供的元数据静默覆盖用户配置；现在用户提供的 `tool_metadata` 优先。
- **shim 中 `_validate_command` 使用稳定导入路径**：修复 `bashtool` 子模块内部路径变更时的导入异常。
- **解决 ty 0.0.53+ 类型检查警告**。

### 基础设施

- 更新 vendor 依赖：`httpclient` 0.4.4 → 0.4.5、`readability` 0.1.0 → 0.2.0、`validate` 0.4.3 → 0.6.1。
- 固定开发工具版本：`ruff==0.15.20`、`ty==0.0.54`、`complexipy==5.6.1`。

## [0.9.1] - 2026-06-22

### 变更

- **服务器：采用 toolregistry-server 0.4.0 架构**（[#147](https://github.com/Oaklight/toolregistry-hub/pull/147)）— 将 Hub 迁移至上游 `App`/`Adapter`/`registry_builder` 架构。`HubApp(App)` 仅覆写 `prepare_registry()` 实现 Hub 特定的注册表构建；`run_cli()` 和 `Adapter.add_cli_arguments()` 替代手写的同等逻辑。移除 `server/auth.py`、`server/routes/` 及相关重导出，净减少 798 行代码。
- **服务器：采用 toolregistry-server 的 `ServerIdentity` + `CLI` 类**（[#149](https://github.com/Oaklight/toolregistry-hub/pull/149)）— `HubApp` 现在接受 `ServerIdentity`（`HUB_IDENTITY`：名称、版本、描述、Banner 图案），自动流转至 OpenAPI 标题、MCP 服务器名称和 CLI Banner。`HubCLI` 继承 `toolregistry_server.cli.CLI`，仅覆写四个方法（`configure_subparsers`、`get_version_string`、`print_banner`、`dispatch`）而非重新实现主循环。`main()` 缩减为一行：`HubCLI().main(args)`。用户可见的 CLI 接口无任何变化。

### 优化

- **服务器：`HubApp` 懒加载 + `configure_subparsers` 钩子** — 模块级 `HubApp` 改为首次使用时创建，避免 `HubCLI` 初始化时重复实例化。`create_parser` 不再访问 argparse 私有 API（`_subparsers._actions`），改用 `configure_subparsers(subparsers: dict[str, ArgumentParser])` 回调注入 Hub 特有参数。
- **服务器：`_run_update_check()` 辅助函数** — 将 `_get_version_string` 和 `_print_hub_banner` 中重复的异步事件循环样板代码提取为共享的 `_run_update_check()` 辅助函数，消除冗余。

### 修复

- **Docker：将 `*.key` 和 `*.pem` 加入 `.dockerignore`** — 防止私钥和证书意外包含在 Docker 构建上下文中。

### 文档

- 修正 jina 策略描述，并明确说明 `VEILRENDER_TOKEN` 为可选配置。

## [0.9.0] - 2026-06-21

### 新增

- **天气工具**（[#131](https://github.com/Oaklight/toolregistry-hub/pull/131)）— 新增 `weather` 命名空间，提供三个方法，基于免费的 [wttr.in](https://wttr.in) JSON API，无需 API key，使用现有的零依赖 `httpclient`。
    - `get_current(location, units)` — 当前天气：温度、体感温度、湿度、风速、降水量、云量、UV 指数、能见度、气压。
    - `get_forecast(location, days, units, include_hourly)` — 最多 3 天预报，可选展开 3 小时级别的详细数据。
    - `get_astronomy(location)` — 日出日落、月出月落、月相及月亮亮度。
    - 支持公制/英制单位、城市名、坐标、机场代码。

### 优化

- **Fetch：复用 markdown negotiation 的响应体**（[#132](https://github.com/Oaklight/toolregistry-hub/pull/132)）— Cloudflare Content Negotiation 返回 `text/html` 而非 `text/markdown` 时（绝大多数情况），响应体现在会保留并直接传给 Readability/Soup 提取流程，省去一次冗余的 HTTP 请求。此前 HTML 响应会被丢弃，`_fetch_raw` 再对同一 URL 发起完全相同的 GET 请求。
- **Fetch：二进制内容类型提前拦截**（[#132](https://github.com/Oaklight/toolregistry-hub/pull/132)）— 返回二进制内容类型（`image/*`、`audio/*`、`video/*`、`font/*`、`application/pdf`、`application/zip`、`application/octet-stream` 等）的 URL 现在会在进入提取流程前被检测到，并抛出带描述信息的 `FetchError`。此前二进制响应会被当作文本解码并送入 Readability/Soup，产生乱码输出。
- **Fetch：URL 级结果缓存**（[#135](https://github.com/Oaklight/toolregistry-hub/pull/135)）— 新增实例级 URL 结果缓存，可配置 TTL（默认 5 分钟）和 LRU 淘汰（默认 128 条）。TTL 窗口内对同一 URL 的重复请求直接返回缓存结果。仅缓存成功结果，错误始终重试。可通过 `cache_ttl=0` 禁用缓存，或调用 `Fetch.clear_cache()` 清空。
- **Fetch：基于 readability 评分改进 SPA 检测**（[#138](https://github.com/Oaklight/toolregistry-hub/pull/138)）— 当 readability 算法对页面的评分超过置信度阈值（score ≥ 20）时，跳过 SPA 空壳指标匹配，避免对包含 "loading..." 等字样的正常页面产生误判。同时收紧了 SPA 指标列表，并为更宽泛的指标增加了短文本阈值。
- **Fetch：readability 结果充分时跳过 soup 提取**（[#139](https://github.com/Oaklight/toolregistry-hub/pull/139)）— 当 readability 产生高置信度结果（score ≥ 100 且内容长度 ≥ 2,000 字符）时，完全跳过 soup 提取步骤，每个页面节省 30–185 ms。性能分析表明在此阈值下，soup 额外提取的内容不超过 16%。跳过的调用会以 DEBUG 级别记录 score 和长度，便于后续调整阈值。同时应用于主提取流程和 CDP 渲染路径。
- **WebSearch：并行多引擎搜索 + BM25 去重**（[#142](https://github.com/Oaklight/toolregistry-hub/pull/142)）— 新增 `engine="parallel"` 模式，通过 `ThreadPoolExecutor` 并发查询多个搜索引擎，按 URL 去重并使用 BM25 重新排序。并行引擎可通过 `WEBSEARCH_PARALLEL_ENGINES` 环境变量配置（默认：`brightdata,brave`）。自动跳过未配置或失败的引擎，并优雅回退到 auto 模式。同时将 `search()` 签名中的 `max_results` 重命名为 `count`，移除 `**kwargs`，简化 LLM 工具 schema。
- **WebSearch：去重时 URL 归一化**（[#143](https://github.com/Oaklight/toolregistry-hub/pull/143)）— 去重现在会在比较前归一化 URL：去除 `www.` 前缀、去除末尾斜杠、过滤常见跟踪参数（`utm_*`、`fbclid`、`gclid`、`msclkid`、`mc_*`）。搜索结果中的原始 URL 保持不变。
- **Docker：Caddy 网关统一入口**（[#141](https://github.com/Oaklight/toolregistry-hub/pull/141)）— 新增 Caddy 反向代理，将三个服务后端统一到单一端口：`/mcp` → MCP streamable-http、`/sse` → MCP SSE、其余 → OpenAPI。所有后端配置 `flush_interval -1` 防止 SSE/流式传输缓冲，后端服务从 `ports` 改为 `expose`（不再直接暴露到宿主机），新增 `/openapi` 便捷重定向到 `/docs`。
- **Docker：`deploy-dev` Makefile target**（[#141](https://github.com/Oaklight/toolregistry-hub/pull/141)）— `make deploy-dev SSH_TARGET=host` 可构建 wheel、构建 Docker 镜像、通过 zstd 压缩传输并重启远程服务栈，并运行健康检查。
- **FileOps：Claude Code 风格 read/edit/write digest 工作流**（[#146](https://github.com/Oaklight/toolregistry-hub/pull/146)）— 用无状态的 digest 版本证明机制替换已弃用的 `read_file` / `write_file` / `append_file` 接口：
    - `read(path)` → `{content, digest, is_symlink, real_path}` — 读取文件字节，返回 SHA-256 摘要作为版本令牌。允许读取符号链接；返回 `is_symlink` 和 `real_path`，供调用方将实际路径传给写入操作。
    - `edit(path, old_string, new_string, digest, replace_all=False, start_line=None)` → `{diff, digest}` — 精确字符串替换，由 digest 把守；返回更新后的 digest，支持链式编辑而无需重复读取。
    - `write(path, content, digest=None, mode="overwrite"|"append")` → `{digest}` — 原子覆盖或追加；新文件不需要 digest，已有文件必须提供匹配的 digest 以防静默覆盖。`append` 模式按原始编码/BOM 解码后以字符串形式追加，再重新编码写入，正确保留 UTF-16 及带 BOM 的 UTF-8 文件。
    - `edit` 和 `write` 拒绝符号链接路径（包括 `.tmp` 中间路径）。外部修改会导致 digest 失效，强制重新读取。30 个测试；无服务端状态。

### 内部变更

- 重构 `_extract`（认知复杂度 26→16）和 `_is_content_sufficient`（22→4），提取四个辅助函数：`_should_skip_soup`、`_try_readability_and_soup`、`_try_fallback_strategies`、`_handle_spa_indicators`。
- 重命名 `_get_content_with_markdown_negotiation` → `_try_markdown_negotiation`；返回类型从 `str` 改为 `(md_content, fallback_body, fallback_ct)` 三元组以支持响应复用。
- 新增 `_is_binary_content_type()` 辅助函数，支持前缀匹配和精确匹配两种检测方式。
- 新增 10 个测试，覆盖响应复用路径、回退到 `_fetch_raw` 路径、二进制拦截，以及参数化的二进制/非二进制检测。
- 新增 `_should_skip_soup()` 判断函数，配合 `_SOUP_SKIP_SCORE_THRESHOLD`（100.0）和 `_SOUP_SKIP_MIN_LENGTH`（2000）两个常量。
- 新增 11 个测试覆盖 soup 跳过行为：8 个单元测试（`_should_skip_soup`）+ 3 个集成测试（完整 `_extract` 流程）。
- 新增 `dedup.py` 模块，包含 `_normalize_url()`、`_tokenize()`、`_bm25_score()` 和 `deduplicate_results()`。14 个新测试覆盖 BM25 评分、URL 归一化和去重行为。
- 新增 `_search_parallel()` 策略，使用 `ThreadPoolExecutor`。7 个新测试覆盖并行模式。
- 新增 `Caddyfile` 反向代理配置；重构 `compose.yaml` 使用网关服务，支持 `IMAGE_TAG` 和 `GATEWAY_PORT` 变量；Makefile 新增 `deploy-dev` target。

### 修复

- 修正 `README.md` 软链接目标，从 `readme_en.md`（不存在）改为 `README_en.md`。

### 优化（续）

- **Fetch：VeilRender 浏览器 fallback**（[#140](https://github.com/Oaklight/toolregistry-hub/pull/140)）—— 新增 VeilRender 作为可选远程无头浏览器 fallback，在 auto fallback 链中位于 CDP 之前。VeilRender 通过 REST API（`POST /render`）渲染 JS 页面，再用 Readability/Soup 解析返回的 HTML。通过 `VEILRENDER_ENDPOINT` 配置，可选配置 `VEILRENDER_TOKEN`。未配置时，该策略在运行时从 `strategy` Literal 注解中隐藏。
- **Fetch：结构化返回值**（[#140](https://github.com/Oaklight/toolregistry-hub/pull/140)）—— `fetch_content` 现在返回 `FetchResult` TypedDict 而非纯字符串：`{content, url, strategy, quality, content_type, cached, elapsed_ms, metadata}`。`quality` 字段取値 `"high"` 或 `"low"`；`metadata` 包含策略相关字段，如 `readability_score` 和 `content_length`。
- **Fetch：显式 `strategy` 参数**（[#140](https://github.com/Oaklight/toolregistry-hub/pull/140)）—— `fetch_content` 新增可选的 `strategy` 参数（默认 `"auto"`）。可选值：`auto`、`markdown`、`readability`、`soup`、`jina`（始终可用），以及配置了对应端点时的 `veilrender` 和 `cdp`。Literal 注解在 `__init__` 时通过 `_narrow_strategy_annotation()` 动态缩窄为当前可用策略。指定策略时绕过 fallback 链，直接运行对应提取逻辑。
- **Fetch：更新后的 fallback 链**（[#140](https://github.com/Oaklight/toolregistry-hub/pull/140)）—— auto 流程顺序：`markdown → readability → soup → veilrender → cdp → jina → local_fallback`。Docker `compose.yaml` 保留对外直连端口（55093/55094/55095）与 Caddy 网关并存。

### 内部变更（续）

- 新增 `FetchResult` TypedDict、`_make_result()` 工厂函数和 `_extract_with_strategy()` / `_extract_auto()` 拆分，替代原先单一的 `_extract()`。策略处理器拆分为 `_strategy_markdown()`、`_strategy_local()`、`_strategy_browser()`、`_strategy_jina()`。
- 新增 `_render_with_veilrender()` 和 `_try_veilrender_extraction()`，与现有 CDP 辅助函数对称设计。
- 新增 `_try_browser_rendering()` 封装 auto 流程中的 VeilRender → CDP 级联逻辑。
- `Fetch._available_strategies()` 同时驱动运行时验证和 Literal 缩窄；仅在配置了端点时 `veilrender` / `cdp` 才出现。
- **服务器：采用 toolregistry-server 的 `ServerIdentity` + `CLI` 类**（[#149](https://github.com/Oaklight/toolregistry-hub/pull/149)）—— `HubApp` 现在接受 `ServerIdentity`（`HUB_IDENTITY` 包含名称、版本、描述、Banner 图案），自动流转至 OpenAPI 标题、MCP 服务器名称和 CLI Banner。`HubCLI` 继承 `toolregistry_server.cli.CLI`，仅覆写四个方法（`create_parser`、`get_version_string`、`print_banner`、`dispatch`）而非重新实现主循环。`main()` 缩减为一行：`HubCLI().main(args)`。用户可见的 CLI 接口无任何变化。

## [0.8.3] - 2026-06-03

### 新增

- **Fetch CDP 渲染阶段** — 配置 `CDP_ENDPOINT` 后，`fetch-fetch` 会对初始 HTML 为空壳 JavaScript 的 SPA 页面尝试无头浏览器渲染。CDP 不可用或页面已是服务端渲染时自动回退到普通 HTTP 响应。
- 新增 `toolregistry_hub.utils.bind_literal()` 辅助函数：返回一个函数的拷贝，并将指定参数的注解改写为 `Literal[*choices]`。供需要在 MCP / JSON 输入 schema 中把运行期才能确定的取值集合以 enum 形式暴露出来的工具使用，避免每个工具手写 `FunctionType` 拼接逻辑。

### 修复

- **SearXNG：JSON API 请求从 GET 切换为 POST**（[#115](https://github.com/Oaklight/toolregistry-hub/issues/115)）。启用 `limiter: true` 的现代 SearXNG 实例会通过 `Sec-Fetch-*` 请求头检查阻止 `format=json` 的 GET 请求；POST 方式可绕过 limiter，且符合上游文档中的 JSON API 用法。同时将 HTTP 错误时静默返回 `[]` 替换为抛出类型化的 `SearchBackendError`，使调用方能区分"无结果"和"后端拒绝请求"。
- `unit_converter-convert` 的输入 schema 现在把 `conversion` 暴露为包含全部 41 个转换函数名的闭合 enum，而不是任意字符串（#117）。MCP 客户端可以本地校验入参，无需再先调用 `list_conversions` 来发现可选值。
- `todolist-update` 现在接受 `in_progress`（以及 `in-progress`、`inprogress`）作为 `pending` 的别名（#116）。`update` 的 docstring 也明确列出了 status 枚举，使其出现在生成的工具描述中。
- `fetch-fetch` 现在在 HTTP 失败时抛出 `FetchError`，`timeout` 改为 wall-clock 时间预算而非单次请求超时。
- Bright Data 网页搜索：对齐官方 MCP 包接口并增加默认超时时间。
- Scrapeless 网页搜索：增加默认超时时间；添加 `cast()` 以适配 ty 类型检查器。

### 变更

- `unit_converter-help` 和 `calculator-help` 现在支持不带 `fn_name` 调用，返回所有可用函数的概览（#120）。
- `cron-list` 列表头由 `ID` 改为 `Job ID`，与 `cron-delete` 的 `job_id` 参数保持一致（#118）。
- **不兼容变更：** `file_ops-edit` 的首个参数由 `file_path` 重命名为 `path`，与其它 `file_ops-*` 方法以及 `reader-*` 系列保持一致（#119）。通过关键字传 `file_path=` 的调用方需要改为 `path=`；按位置传参不受影响。
- 内置 `httpclient` 更新至 0.4.2，简化 SearXNG POST 内部实现。
- 重新构建并推送 `oaklight/toolregistry-hub-server:0.8.3` 和 `latest`。

### 移除

- `FileOps.validate_path()`（#113）。该方法只检查空字符串和少量 shell 通配符，但函数名暗示进行真正的路径校验，导致 MCP/LLM 调用方把不存在的路径当作有效路径。如需真正的路径检查，请使用 `fs/path_info-info`。

## [0.8.2] - 2026-05-28

### 变更

- 构建 hub 注册表时应用 `tool_metadata` 配置覆盖。
- 支持从 `_TOOL_METADATA` 读取方法级 tag 与 defer 覆盖。
- server extras 中 `toolregistry-server` 依赖版本要求提升至 `>=0.3.2`。
- 修复包元数据中的 README 路径，改为使用 `README_en.md`。
- 将 complexipy pre-commit 钩子切换为官方 `complexipy-pre-commit`，并使用明确的文件过滤。

## [0.8.1] - 2026-05-19

### 新增
- CLI 新增 `--profile {remote,local}` 部署环境过滤参数。`remote` 模式禁用文件系统/Shell/定时任务类工具（它们访问的是服务器自身的文件系统，远程部署时对用户无实际价值）；`local` 模式仅保留本机工具，禁用网络/计算类工具。默认不过滤。
- 随 hub 打包默认 `tools.yaml` manifest，用于配置驱动部署。

### 变更
- **服务层收敛至上游 API**（解决 #109）：删除 hub 自有的 `tool_config.py`（约 355 行）及其测试，改用 core 层的 `toolregistry.config.{load_config, PythonSource, ToolConfig}`。profile 过滤现在直接委托给 `toolregistry-server` 的 `run_openapi_server(registry=, profile=)` / `run_mcp_server(registry=, profile=)`。
- `registry.py` 中的 `_DEFAULT_TOOLS` 迁移为 `list[PythonSource]`；注册后钩子通过 `ToolRegistry.add_post_register_hook()` 注入。
- 配置文件自动发现：依次检查 `TOOLS_CONFIG` 环境变量、当前目录下的 `tools.jsonc` / `tools.yaml` / `tools.yml`。
- server extras 中 `toolregistry-server` 依赖版本要求提升至 `>=0.3.1`。
- README 文件改为大写命名，以匹配包元数据和仓库约定。

### 修复

- 将 `_register_python_source_fn` 类型改为 `Callable[..., None]`，以满足类型检查。
- CI 在安装上游 release 前等待 PyPI 可用，避免发布传播延迟导致失败。

### 依赖

- 更新内置 `httpclient` 模块从 0.3.1 至 0.4.1（zerodep）

## [0.8.0] - 2026-04-06

### 新功能

- **工具发现与渐进式披露**
    - 调用 `registry.enable_tool_discovery()` 注册 `discover_tools` 工具，支持 BM25F 全文检索所有已注册工具
    - 低频工具（FileReader、FileSearch、PathInfo、BashTool、CronTool、TodoList、UnitConverter）标记为延迟加载——可通过 `discover_tools` 发现，但智能客户端初始 schema 中不包含
    - 新增 `--tool-discovery / --no-tool-discovery` CLI 参数（默认：启用）

- **思维增强工具调用**
    - 向工具 schema 注入 `thought` 属性，支持链式思维推理（[arXiv:2601.18282](https://arxiv.org/abs/2601.18282)）
    - 内置去重逻辑，当服务端和 harness 同时启用时不会重复注入
    - 新增 `--think-augment / --no-think-augment` CLI 参数（默认：启用）

- **为所有注册工具添加 ToolTag 元数据**
    - 根据工具行为分配 `ToolTag` 标签（`READ_ONLY`、`DESTRUCTIVE`、`NETWORK`、`FILE_SYSTEM`、`PRIVILEGED`）
    - 标签通过 `tool.metadata.tags` 可用于过滤和展示

- **Fetch：Jina API 密钥支持与多密钥轮询**
    - `Fetch` 类现在接受可选的 `api_keys` 参数用于 Jina Reader 认证
    - 回退到 `JINA_API_KEY` 环境变量（逗号分隔多个密钥）
    - 轮询式密钥轮换，自动故障追踪（HTTP 401/403 → 1 小时冷却，HTTP 429 → 5 分钟冷却）

- **Fetch：用户指定提取引擎**
    - 为 `_extract()` 添加 `engine` 参数：`"auto"`（默认回退链）、`"markdown"`、`"readability"`、`"soup"`、`"jina"`
    - 直接引擎模式跳过回退链——仅尝试指定的引擎

- **Fetch：用 readability + soup 替换 BS4 提取管道** ([#87](https://github.com/Oaklight/toolregistry-hub/pull/87), [#83](https://github.com/Oaklight/toolregistry-hub/issues/83))
    - 用多策略管道替换简单的 BeautifulSoup CSS 选择器提取：readability（Mozilla Readability.js 移植，智能文章评分）→ soup（结构化 CSS 降级）
    - HTML 只获取一次，两个本地策略共用；优先使用 readability，除非 soup 提取内容超过 2 倍
    - 从 [zerodep](https://github.com/Oaklight/zerodep) 引入 readability 和 soup 模块到 `_vendor/`，采用嵌套目录布局

- **Fetch：非 HTML 响应的 Content-Type 检测** ([#93](https://github.com/Oaklight/toolregistry-hub/pull/93), [#92](https://github.com/Oaklight/toolregistry-hub/issues/92))
    - 将 `_fetch_html` 重命名为 `_fetch_raw`，返回 `(body, content_type)` 元组
    - 对非 HTML 内容类型（JSON、纯文本、CSV、Markdown、XML、YAML）在 HTML 提取管道前短路返回
    - 防止结构化数据被 readability/soup 提取管道错误处理

- **Fetch：SPA 内容质量检测** ([#96](https://github.com/Oaklight/toolregistry-hub/pull/96), [#94](https://github.com/Oaklight/toolregistry-hub/issues/94))
    - 为 `_is_content_sufficient()` 添加文本结构分析，检测仅包含导航内容的提取结果
    - 启发式算法灵感来自 [jusText](https://github.com/miso-belica/jusText)：若 >70% 的行为短行（<30 字符）且段落级长行（>80 字符）不足 2 行，则判定为导航碎片并拒绝
    - 保守策略：仅在文本超过 5 行时触发，短内容不受影响

- **WebSearch：统一入口与动态引擎选择**
    - 新增 `WebSearch` 类注册到 `web/websearch` 命名空间；原有 6 个 provider 工具（`web/brave_search`、`web/tavily_search` 等）改为 defer，可通过 `discover_tools` 发现
    - `search(query, engine="auto", fallback=False, ...)` —— `engine="auto"` 按优先级尝试已配置的 provider；指定具体 engine 时若未配置则严格报错，或在 `fallback=True` 时降级到 auto 链
    - 通过 `WEBSEARCH_PRIORITY` 环境变量配置优先级（逗号分隔），默认顺序为付费 provider 优先
    - `engine` 参数 `Literal` 注解的实例级动态收窄：构造时 LLM 看到的 JSON schema 只包含当前服务实际配置了 API key 的 engine
    - 新增 `list_engines()` 辅助方法，运行时查询可用 provider

### 代码清理

- 移除 `fetch.py` 中的死代码：`_get_lynx_useragent()`、`HEADERS_LYNX`、`_remove_emojis()`、未使用的 `random` 导入
- 将基于 Lynx 的用户代理生成移至 `_legacy`，为未来 Chrome CDP 实现保留参考
- 将 `Fetch` 从静态工具类转换为实例类，用于管理 API 密钥状态

### 弃用

- **FileSystem 从默认服务端注册表中移除**
    - `FileSystem` 类不再在服务端模式中注册；已由 PathInfo、FileSearch 和 FileReader 替代
    - 该类本身保留以兼容库用户，仍会发出 `DeprecationWarning`

### 内部变更

- **零外部运行时依赖** ([#98](https://github.com/Oaklight/toolregistry-hub/issues/98))
    - 用 zerodep 的 `httpclient` 替换 `httpx`——仅使用标准库的同步+异步 HTTP 客户端
    - 用 zerodep 的 `useragent` 模块替换 `ua-generator`
    - 用标准库 `dataclasses` 替换 `TodoList` 中的 `pydantic`
    - 通过 `zerodep` CLI 重新 vendor 所有模块，确保元数据和版本一致
    - 结果：`dependencies = []`——基础包零 PyPI 运行时依赖

- **移除 `websearch_legacy` 模块**
    - 旧版 Bing 和 Google HTML 抓取搜索 provider 已归档至 `archive/websearch-legacy` 分支
    - 关联的 `filter.py` 屏蔽列表模块也一并移除
    - 所有搜索功能现由 `websearch/` 中基于 API 的 provider 提供

- **引入 complexipy 认知复杂度分析** ([#103](https://github.com/Oaklight/toolregistry-hub/pull/103))
    - 添加 `complexipy>=5.2.0` 到开发依赖，阈值设为 15，排除 `_vendor/`
    - 重构 10 个超过阈值的函数：
        - `build_registry` (31→7)、`load_tool_config` (24→8)、`compare_versions` (21→1)
        - `SerperSearch::_search_impl` (21→10)、`BraveSearch::_search_impl` (20→9)、`_extract` (20→11)
        - `CronTool::_make_callback` (19→9)、`FileSearch::_build_tree` (17→14)
        - `BrightDataSearch::_search_impl` (17→14)、`TavilySearch::_search_impl` (17→14)
    - 提取共享的 `_handle_http_error` 到 `BaseSearch`，统一 websearch API 密钥故障转移逻辑

- 将所有 zerodep 模块（structlog、scheduler、readability、soup）整合到 `_vendor/` 嵌套目录布局 ([#87](https://github.com/Oaklight/toolregistry-hub/pull/87))
- 移除 `beautifulsoup4` 外部依赖；将 `websearch_legacy`（bing、google）迁移至 zerodep soup ([#87](https://github.com/Oaklight/toolregistry-hub/pull/87))
- 排除 `_vendor/` 目录的 ruff UP035 lint 规则和 ty 类型检查
- 重构 CLI，始终使用 CLI 参数构建注册表，而非仅在指定 `--config` 时构建
- 修复 `register_from_class()` 调用中已弃用的 `with_namespace=` 参数（改用 `namespace=`）

### 修复

- **SearXNG：支持可选的 X-API-Key 请求头用于保护实例** ([#85](https://github.com/Oaklight/toolregistry-hub/pull/85))
    - 为 `SearXNGSearch` 添加可选的 `api_key` 参数，支持回退到 `SEARXNG_API_KEY` 环境变量
    - 设置后在 JSON API 请求中发送 `X-API-Key` 请求头；完全向后兼容

## [0.8.0] - 2026-04-06

### 破坏性变更

- **FileOps：用精确字符串替换取代 diff 编辑** ([#70](https://github.com/Oaklight/toolregistry-hub/pull/70), [#62](https://github.com/Oaklight/toolregistry-hub/issues/62))
    - 移除了 `replace_by_diff()` 和 `replace_by_git()` 方法
    - 新增 `edit(file_path, old_string, new_string)` 精确字符串匹配替换
    - 支持 `replace_all` 批量替换和 `start_line` 多匹配消歧
    - 保留文件编码（UTF-8/UTF-8-sig/UTF-16）和行尾（CRLF/LF）
    - 返回 unified diff 格式的变更

### 新功能

- **BashTool：带安全验证的 Shell 命令执行** ([#77](https://github.com/Oaklight/toolregistry-hub/pull/77), [#66](https://github.com/Oaklight/toolregistry-hub/issues/66))
    - 通过 `subprocess.run` 执行 Shell 命令，支持超时和工作目录配置
    - 内置拒绝列表阻止危险模式（rm -rf、sudo、fork bomb、pipe-to-shell、git force push 等）
    - 拒绝列表基于 6 个 AI 编程 CLI 工具的安全调研
    - 上游 `ToolMetadata` 懒加载集成，为未来权限系统做准备
    - stdout/stderr 截断上限 64KB，防止内存溢出

- **FileReader：多格式文件读取** ([#75](https://github.com/Oaklight/toolregistry-hub/pull/75), [#65](https://github.com/Oaklight/toolregistry-hub/issues/65), [#79](https://github.com/Oaklight/toolregistry-hub/pull/79))
    - `read()` — 文本文件，带行号和分页（10MB 上限，默认 2000 行）
    - `read_notebook()` — Jupyter Notebook，显示单元格类型和输出（仅需标准库）
    - `read_pdf()` — PDF 文本提取，通过 pypdf 或 pdfplumber（可选依赖）
    - `read_image()` — 图片文件，返回多模态内容块（`[TextBlock, ImageBlock]`），通过 Pillow 自适应压缩（[#79](https://github.com/Oaklight/toolregistry-hub/pull/79), [#74](https://github.com/Oaklight/toolregistry-hub/issues/74)）
    - 支持 `.png`、`.jpg`、`.jpeg`、`.gif`、`.webp` 格式
    - 超出 base64 大小限制（默认 5 MB）时自动压缩，支持格式特定的质量下限
    - 新增 `reader_image = ["Pillow>=10.0.0"]` 可选依赖组

- **FileSearch：文件发现工具** ([#72](https://github.com/Oaklight/toolregistry-hub/pull/72))
    - `glob()` — 按模式查找文件，按修改时间排序（上限 1000 条）
    - `grep()` — 正则表达式内容搜索，支持文件过滤（上限 200 条）
    - `tree()` — 目录树显示，支持深度控制（上限 2000 条目）

- **PathInfo：统一元数据查询** ([#71](https://github.com/Oaklight/toolregistry-hub/pull/71))
    - 单次 `info()` 调用返回存在性、类型、大小、修改时间和权限
    - 替代 `FileSystem` 的五个独立方法
    - 目录大小递归计算

- **CronTool：定时 Prompt 执行** ([#69](https://github.com/Oaklight/toolregistry-hub/issues/69), [4864ca7](https://github.com/Oaklight/toolregistry-hub/commit/4864ca7))
    - 支持标准 5 字段 cron 表达式调度
    - 循环和一次性两种模式，提供 `on_trigger` 回调用于 agent 运行时集成
    - 循环任务 7 天 TTL 自动过期
    - 可选持久化存储（JSON 文件）
    - 内置 zerodep/scheduler (v0.3.0) 作为内部依赖

- **API 密钥故障转移与认证/限流错误重试** ([#53](https://github.com/Oaklight/toolregistry-hub/issues/53), [29bdd13](https://github.com/Oaklight/toolregistry-hub/commit/29bdd13))
    - `APIKeyParser` 中线程安全的失败密钥追踪，基于 TTL 自动恢复（401/403 为 1 小时，429 为 5 分钟）
    - 修复双重密钥消耗 bug：将 `_headers` 属性替换为 `_build_headers(api_key)` 方法
    - 所有基于 API 密钥的搜索提供商（Brave、Tavily、Serper、Scrapeless、BrightData）新增重试循环，在 401/403/429 错误时自动尝试下一个有效密钥

### 弃用

- **FileSystem 类已弃用** ([#76](https://github.com/Oaklight/toolregistry-hub/pull/76))
    - 由 PathInfo（元数据）、FileSearch（发现）和 FileReader（读取）替代
    - 所有方法发出 `DeprecationWarning` 并附带迁移指引
    - 将在未来的主版本中移除

- **FileOps 旧方法已弃用** ([#76](https://github.com/Oaklight/toolregistry-hub/pull/76))
    - `read_file()` → 请使用 `FileReader.read()`
    - `write_file()` → 修改文件请使用 `FileOps.edit()`

### 内部变更

- **用 vendored zerodep/structlog 替换 loguru** ([#80](https://github.com/Oaklight/toolregistry-hub/pull/80), [7e17fb4](https://github.com/Oaklight/toolregistry-hub/commit/7e17fb4))
    - 移除 `loguru` 外部依赖，替换为 vendored 零依赖 structlog 模块
    - 所有日志现通过内部 `_structlog` 模块的 `get_logger()` 统一管理

### 修复

- **tool_config.py ty 类型检查错误** ([5890365](https://github.com/Oaklight/toolregistry-hub/commit/5890365))
    - 修复 ty 0.0.23 与 0.0.27 之间的字典类型收窄问题

### 构建

- `toolregistry-server` 最低版本提升至 `>=0.1.2`，修复 MCP 参数验证问题

### CI

- 增强上游兼容性测试，覆盖 `toolregistry-server`
- 支持兼容性检查中的多个上游包 ([d8d25e4](https://github.com/Oaklight/toolregistry-hub/commit/d8d25e4))
- 为 upstream-compat 工作流添加版本验证和 issues 权限 ([f590cc0](https://github.com/Oaklight/toolregistry-hub/commit/f590cc0))

## [0.7.0] - 2026-03-18

### 破坏性变更

- **服务器代码迁移至 `toolregistry-server`** ([#56](https://github.com/Oaklight/toolregistry-hub/issues/56), [#57](https://github.com/Oaklight/toolregistry-hub/pull/57))
    - 服务器相关功能（OpenAPI 适配器、MCP 适配器、CLI 服务器命令）已迁移至独立的 `toolregistry-server` 包
    - 依赖服务器功能的用户需单独安装 `toolregistry-server`

- **最低 Python 版本升级至 3.10** ([#54](https://github.com/Oaklight/toolregistry-hub/issues/54))
    - 不再支持 Python 3.8 和 3.9
    - 与 Python 3.9 EOL 及 MCP SDK 要求保持一致

- **`is_configured` 重命名为 `_is_configured`** ([#58](https://github.com/Oaklight/toolregistry-hub/pull/58))
    - 该方法现为私有方法，不再作为工具端点暴露

### 新功能

- **管理面板支持** ([a88ab25](https://github.com/Oaklight/toolregistry-hub/commit/a88ab25))
    - 新增 `--admin-port` 参数以启用服务器管理面板
    - 依赖 `toolregistry-server>=0.1.1`

- **Serper 搜索提供商** ([2305551](https://github.com/Oaklight/toolregistry-hub/commit/2305551))
    - 新增 Serper (serper.dev) 搜索提供商，获取 Google 搜索结果
    - 每月 2,500 次免费查询
    - 支持国家、语言和位置定向

- **`.env` 文件加载支持** ([#59](https://github.com/Oaklight/toolregistry-hub/pull/59))
    - 支持从 `.env` 文件加载环境变量
    - 新增 `--env-file` 和 `--no-env` CLI 选项

### 改进

- **依赖更新**
    - `toolregistry` 最低版本提升至 `>=0.6.0`
    - `toolregistry-server` 最低版本提升至 `>=0.1.1`

- **CI/CD**
    - 新增 ruff/ty CI 工作流用于代码检查和类型检查 ([e5b2f06](https://github.com/Oaklight/toolregistry-hub/commit/e5b2f06))
    - 新增上游兼容性测试工作流 ([79585d2](https://github.com/Oaklight/toolregistry-hub/commit/79585d2))
    - 在根 Makefile 中添加 lint 和 lint-fix 目标

### 重构

- **现代化类型注解至 Python 3.10+**
    - 将旧式 typing 导入替换为 Python 3.10+ 现代语法

- **MCP 服务器 FastMCP 重写**
    - 使用 FastMCP（MCP SDK 官方高级 API）重构 MCP 服务器实现
    - 修复 streamable-http transport 时序问题
    - 修复 ASGI 响应重复发送错误

### 文档

- **Brave Search 定价更新**
    - 记录 Brave Search API 免费计划移除（2026 年 2 月）
    - 更新为积分定价：$5/千次请求，每月赠送 $5 免费积分（约 1,000 次查询）

- **网络搜索文档刷新**
    - 新增 Serper 搜索文档（中/英）
    - 更新免费额度汇总表
    - 移除过时的"（推荐）"标签

## [0.6.0] - 2026-03-10

### 新功能

- **启动工具配置文件（JSONC）** ([#37](https://github.com/Oaklight/toolregistry-hub/issues/37), [#38](https://github.com/Oaklight/toolregistry-hub/pull/38))
    - 支持 JSONC（带注释的 JSON）配置文件，用于声明式指定服务器启动时加载的工具
    - 新增 `tool_config.py` 模块，包含 JSONC 解析器和工具配置加载器
    - 添加 `--tools-config` CLI 选项，用于指定配置文件路径
    - 提供 `tools.jsonc.example` 作为带文档说明的示例配置
    - 优雅降级：未指定配置文件时加载所有工具

- **从 ToolRegistry 自动生成路由** ([#31](https://github.com/Oaklight/toolregistry-hub/issues/31), [#36](https://github.com/Oaklight/toolregistry-hub/pull/36))
    - 新增 `autoroute.py` 模块，从 ToolRegistry 中注册的工具自动生成 FastAPI 路由
    - 内省 ToolRegistry 中注册的工具，自动生成端点处理器
    - 消除手写路由样板代码的需要
    - 将自动路由集成到服务器启动流程，支持回退到手动路由
    - 添加自动路由功能的全面测试

- **工具环境需求声明与中央注册表** ([#30](https://github.com/Oaklight/toolregistry-hub/issues/30), [#35](https://github.com/Oaklight/toolregistry-hub/pull/35))
    - 添加 `@requires_env` 装饰器，用于声明工具类所需的环境变量
    - 添加 `Configurable` 协议，提供 `is_configured()` 方法用于实例状态就绪检查（结构化子类型）
    - 添加 `build_registry()` / `get_registry()` 中央注册表，自动禁用未配置的工具
    - 将 `APIKeyParser` 和 `SearXNGSearch` 验证延迟到调用时，允许在无环境变量时正常初始化

- **WebSearch 工具嵌套命名空间** ([#39](https://github.com/Oaklight/toolregistry-hub/issues/39), [#40](https://github.com/Oaklight/toolregistry-hub/pull/40))
    - 支持嵌套命名空间如 `web/brave_search`，生成 `/tools/web/brave_search/search` 形式的 URL
    - 通过 `_HIDDEN_METHODS` 从 API 端点中隐藏内部方法（`is_configured`）

### 修复

- **Jina Reader 多引擎重试** ([#43](https://github.com/Oaklight/toolregistry-hub/pull/43))
    - 分离 httpx 传输超时与 Jina `X-Timeout`（增加 10 秒缓冲），防止竞态条件
    - 添加 `X-Wait-For-Selector` 请求头，使用常见内容选择器等待动态内容
    - 添加多引擎重试：先尝试 `browser`，失败后回退到 `cf-browser-rendering` 引擎
    - 提取 `_jina_reader_request()` 作为底层单次请求函数

- **Dockerfile 缺少服务器依赖**
    - 本地 wheel 安装路径改为使用 `[server]` extra，替代硬编码依赖列表
    - 确保所有依赖由 `pyproject.toml` 统一管理，防止 Docker 容器中出现 `ModuleNotFoundError`

### 重构

- **移除旧版手写路由文件** ([#39](https://github.com/Oaklight/toolregistry-hub/issues/39), [#40](https://github.com/Oaklight/toolregistry-hub/pull/40))
    - 移除 `calculator.py`、`datetime_tools.py`、`fetch.py`、`think.py`、`todo_list.py`、`unit_converter.py` 及 `routes/websearch/` 目录
    - 替换为从 ToolRegistry 自动生成的路由
    - 简化 `routes/__init__.py`，仅导出 `version_router`
    - `server_core.py` 使用自动生成路由配合 `version_router`

- **移除 BingSearch** ([#34](https://github.com/Oaklight/toolregistry-hub/pull/34))
    - 移除已弃用的 `BingSearch` 类、服务器路由及相关测试
    - 重写和现代化剩余搜索引擎的测试套件

- **重构服务器可选依赖** ([#29](https://github.com/Oaklight/toolregistry-hub/issues/29), [#33](https://github.com/Oaklight/toolregistry-hub/pull/33))
    - 更新 `server_openapi` 和 `server_mcp` extras 要求 `toolregistry>=0.5.0`
    - 重构 `server` extra 使用自引用组合

- 将 pyright 替换为 ty 进行类型检查
- `APIKeyParser.__init__` 不再在缺少密钥时抛出异常，改为延迟到调用时验证

## [0.5.6] - 2026-03-05

### 新功能

- **网页抓取改进**
	- 添加 Cloudflare 内容协商策略用于 Markdown 提取，增加默认超时时间
	- 为 `_extract()` 添加策略追踪日志，提升可观测性和调试能力
	- 改进 Jina Reader 回退机制：修复请求头（移除占位选择器，添加 `X-Engine: browser`、`X-Timeout`），使用 POST 方式发送 JSON 请求体并解析结构化 JSON 响应
	- 添加 `_is_content_sufficient()` 方法评估 BeautifulSoup 内容质量（最小长度阈值 + SPA 空壳页面检测）
	- 改进 `_extract()` 回退逻辑：BS4 低质量内容触发 Jina Reader；若 Jina 也失败，则回退到 BS4 结果
	- 增强日志记录，包含策略选择原因和内容质量指标
	- 添加全面的单元测试（43 个测试用例）

## [0.5.5] - 2026-01-31

### 重构

- **Think 工具增强**
	- 统一 reason 和 think 端点为单一的 think 端点
	- 重新排序参数并简化思考模式

### 维护

- **Docker 改进**
	- Dockerfile 添加 `REGISTRY_MIRROR` 构建参数，支持自定义镜像仓库
	- `.dockerignore` 添加 `references/` 目录忽略，减小镜像体积

## [0.5.4.post1] - 2026-01-13

### 修复

- **版本端点可见性**
	- 使用 `include_in_schema=False` 从 OpenAPI 文档中隐藏版本端点（`/version/` 和 `/version/check`）
	- 版本端点保持完全功能，可通过 HTTP 请求正常访问
	- 防止版本端点在 MCP 模式下被暴露为 LLM 工具

## [0.5.4] - 2026-01-13

### 重构

- **认知工具统一架构**
	- 将 reason 和 think 端点合并为单一的 think 端点，整合结构化推理与探索性思考功能
	- 合并思考模式：分析、假设、规划、验证、修正（结构化）与头脑风暴、心理模拟、换位思考、直觉（探索性）
	- 简化 API 表面，移除独立的 /reason 端点，更新请求模型
	- 统一参数命名：'thought' → 'thought_process'，'thinking_type' → 'thinking_mode'
	- 重构测试套件，覆盖所有思考模式和参数组合
	- 更新文档，反映 "recall + think" 的双工具认知架构

### 新功能

- **PyPI 版本检查与更新通知**
	- 添加完整的 PyPI 版本检查系统，参考 argo-proxy 实现
	- 新增 `version_check.py` 模块，支持异步 PyPI API 调用和智能版本比较
	- 实现预发布版本支持（alpha、beta、rc）和事件循环安全处理
	- 添加 `/version/` 和 `/version/check` API 端点，返回版本信息和更新状态
	- CLI 新增 `--version` 参数，显示当前版本并检查更新
	- 启动横幅增强，自动显示版本信息和更新通知
	- 使用标准库实现版本比较，无需额外依赖
	- 包含完整的同步测试套件（10个测试）

- **ASCII 艺术横幅**
	- 添加新的 banner.py 模块，包含 ASCII 艺术横幅
	- 实现居中对齐和一致的边框样式（80字符宽度）
	- 在 CLI 启动时显示横幅，可通过 show_banner=False 参数禁用

### 文档改进

- **网页搜索时间敏感查询指导**
	- 在所有网页搜索类 docstring 中添加重要提示
	- 强调 LLM 无时间感知能力，训练数据可能过时
	- 要求处理"最近新闻"等查询时先使用时间工具获取当前时间
	- 应用于所有搜索提供商类

- **日期时间工具文档增强**
	- 为 now() 和 convert_timezone() 方法添加详细描述
	- 扩展参数文档，包含时区格式示例
	- 路由描述直接引用方法 docstrings，提升一致性

### 维护

- **版本属性修复**
	- 更新 pyproject.toml 使用 __version__ 属性替代 version
	- 在 __init__.py 中添加 __version__ 变量，遵循 Python 版本约定
	- 保留 version 变量以保持向后兼容性

## [0.5.3] - 2025-12-13

### 重构

- **多API密钥管理系统**
	- 将分散的API密钥实现整合为统一的APIKeyParser工具
	- 替换网络搜索引擎中分散的API密钥管理为统一系统
	- 在所有搜索提供商中实现一致的API密钥轮换和错误处理
	- 重构所有网络搜索引擎（Brave、Brightdata、Scrapeless、Tavily）以使用集中式API密钥管理
	- 提升搜索引擎的可靠性和性能
	- 为API密钥解析器添加速率限制支持

- **工具模块结构**
	- 将工具模块迁移到包结构，提升组织性
	- 添加fn_namespace.py模块用于函数命名空间工具
	- 改进模块导入和依赖关系
	- 简化从pyproject.toml中提取版本的过程
	- 更新构建配置，提升可重现性

- **版本管理系统**
	- 配置pyproject.toml使用从toolregistry_hub.version动态加载版本
	- 从pyproject.toml中移除硬编码版本，使用setuptools动态版本属性
	- 通过在`__init__.py`中设置单一版本来源来集中版本管理
	- 通过setuptools动态版本支持改进构建流程

### 修复

- **Docker 构建流程**
	- 修复Dockerfile中包含服务器扩展包(fastapi, uvicorn, fastmcp)的包安装
	- 改进Makefile构建逻辑，提升包安装处理
	- 移除冗余的docker/requirements.txt文件
	- 增强本地wheel、特定版本和从PyPI最新版本的包安装逻辑

- **类型注解与兼容性**
	- 解决pyright兼容性的类型注解和参数命名问题
	- 修复server_core.py和websearch模块中的类型提示
	- 改进测试兼容性和类型安全

### 文档

- **Docker 文档**
	- 添加全面的Docker文档和迁移指南
	- 添加中英文Docker README文件
	- 提供OpenWebUI工具服务器迁移文档

## [0.5.2] - 2025-12-12

### 新功能

- **单位转换器 API 路由**
	- 添加单位转换器 API 路由
	- 重构单位转换器，使用基类和工具方法
	- 更新单位转换器测试

- **网络搜索增强**
	- 添加 Scrapeless DeepSERP API (Google SERP) 集成
	- 添加 Bright Data (Google SERP) 搜索集成
	- 实现通用 Google 搜索结果解析器
	- 添加 Bright Data 引擎测试（Bing 和 Yandex）
	- 为 Bing 搜索添加环境变量支持

### 弃用

- **Bing 搜索**：由于机器人检测问题，标记 BingSearch 为已弃用

### 文档改进

- 更新 README 中的徽章样式
- 添加 DeepWiki 徽章到文档
- 更新项目描述和 README 文件
- 将 references 目录添加到 gitignore

## [0.5.1] - 2025-12-05

### 安全与认证

- **MCP 服务器认证** (#15)
	- 为 MCP 服务器添加 Bearer Token 认证支持
	- 实现 `DebugTokenVerifier` 用于 MCP 认证
	- 支持基于 Token 配置的认证和开放模式
	- 添加全面的认证事件日志记录
	- 将 Token 验证移至 FastAPI 全局依赖项
	- 重构认证架构，解耦路由和认证关注点

### 任务管理

- **Todo List 工具增强** (#15)
	- 添加 Todo List 工具，支持灵活的输入格式
	- 支持字典格式和简单字符串格式 `"[id] content (status)"`
	- 实现全面的输入验证和详细的错误消息
	- 增强状态选项，添加 "pending" 状态
	- 支持多种输出格式：'simple'（无输出）、'markdown' 和 'ascii'
	- 添加 Markdown 表格生成 API 端点
	- 改进文档和类型注解

### 服务器

- **架构重构**
	- 创建 `server_core.py` 模块提供基础 FastAPI 应用
	- 从所有路由中移除认证依赖
	- 支持创建认证和非认证服务器变体
	- 改进路由发现日志逻辑
	- 优化服务器架构，提升可维护性

### 日期时间

- **API 增强**
	- 为 `time_now` 端点添加 `TimeNowRequest` 模型
	- 使用结构化请求体替代查询参数
	- 保持与现有时区名称功能的向后兼容性
	- 改进 API 文档结构

### 文档

- **项目文档**
	- 更新项目描述和 README 文件
	- 将 README 引用从 `README.md` 改为 `readme_en.md`
	- 更新 PyPI 和 GitHub 徽章链接
	- 改进文档视觉一致性

## [0.5.0] - 2025-11-11

### 安全与认证

- **多 Bearer Token 认证** (#11)
	- 支持通过环境变量或文件配置多个 Bearer Token
	- 支持 `API_BEARER_TOKEN` 环境变量（逗号分隔）
	- 支持 `API_BEARER_TOKENS_FILE` 文件配置（每行一个 Token）
	- 添加 Token 缓存机制提升效率
	- 增强认证日志和调试功能
	- 新增独立的多 Token 认证测试套件

### 服务器 (#9)

- **REST API 服务器**
	- 新增 `toolregistry-server` CLI 命令行工具
	- 支持 OpenAPI 和 MCP 两种服务模式
	- 为每个工具提供独立的 REST API 端点：
		- 计算器 API (`/calculator`)
		- 日期时间 API (`/datetime`)
		- 网页抓取 API (`/fetch`)
		- 思考工具 API (`/think`)
		- 网络搜索 API (`/websearch`)
	- 自动路由发现和注册机制
	- 递归路由发现支持嵌套模块

### Docker

- **完整的容器化部署方案**
	- 添加 Dockerfile 用于构建容器镜像
	- 提供 `.env.sample` 环境变量参考
	- 添加 `requirements.txt` 依赖安装文件
	- 提供 `compose.yaml` 和 `compose.dev.yaml` 编排配置
	- 添加构建和推送自动化 Makefile
	- 优化 `.dockerignore` 减少镜像大小

### 网络搜索 (#8)

- **新搜索引擎支持**

	- 添加 Brave Search API 集成
	- 添加 Tavily Search API 集成
	- 添加 SearXNG 搜索引擎支持
	- 重构 Bing 搜索为现代化实现

- **统一搜索架构**

	- 引入 `BaseSearch` 抽象基类
	- 标准化搜索 API 方法签名
	- 使用 `SearchResult` 数据类提供类型安全
	- 统一头部生成和内容获取逻辑

- **高级搜索功能**

	- 多 API Key 支持（Brave 和 Tavily）
	- 分页支持，最多可获取 180 条结果
	- 灵活的搜索参数和过滤选项
	- 改进的结果解析和错误处理

- **用户代理优化**

	- 使用 `ua-generator` 替代 `fake-useragent`
	- 动态用户代理生成提升反爬虫能力
	- 增强浏览器指纹识别真实性

- **模块重构**
	- 现代搜索引擎移至 `websearch/` 目录
	- 旧版搜索实现移至 `websearch_legacy/` 目录
	- 清理过时的 Google 搜索模块

### 时区功能增强 (#5)

- **时区支持**

	- `DateTime.now()` 支持指定时区参数
	- 新增 `convert_timezone()` 时区转换功能
	- 支持 IANA 时区名称（如 "Asia/Shanghai"）
	- 支持 UTC/GMT 偏移格式（如 "UTC+5:30", "GMT-3"）
	- 处理分数小时偏移（如尼泊尔 UTC+5:45）

- **Python 兼容性**
	- 通过 `backports.zoneinfo` 支持 Python 3.8
	- 统一时区解析逻辑
	- 改进错误处理和异常信息

### 文档 (#10)

- **文档结构优化**
	- 重构文档结构，提升可读性
	- 添加多语言文档支持
	- 详细的 Docker 部署指南
	- 网络搜索引擎使用文档
	- API 端点和配置说明

### 测试 (#12)

- **测试覆盖增强**
	- 添加 0.4.16a0 版本测试
	- 多 Token 认证测试套件
	- 时区功能单元测试
	- 网络搜索引擎测试

### 重构

- **think_tool**: 简化 think 方法返回类型
	- 将返回类型从 `Dict[str, str]` 改为 `None`
	- 移除未使用的 typing 导入
	- 移除思考日志返回值，因为它未被使用

### 文档

- **文档托管**: 迁移文档到 ReadTheDocs 托管平台

## [0.4.15] - 2025-08-11

### 新功能

- **DateTime 工具**: 添加用于获取当前时间的 DateTime 实用工具
- **ThinkTool**: 新增推理和头脑风暴工具，为 AI 工具集成提供认知处理空间

### 文档

- 增强工具描述和使用示例
- 更新独立性声明和包上下文
- 改进 README 文档结构

### 维护

- 版本号提升至 0.4.15
- 依赖项更新和优化

## [0.4.14] - 首个正式发布版本

### 初始发布

- 基础工具集合
- 核心功能实现
- 基本文档结构
- 测试框架建立

---

## 版本说明

### 语义化版本控制

本项目遵循 [语义化版本控制](https://semver.org/lang/zh-CN/) 规范：

- **主版本号**：不兼容的 API 修改
- **次版本号**：向下兼容的功能性新增
- **修订号**：向下兼容的问题修正

### 变更类型图例

- **新功能** - 新增功能或特性
- **重构** - 代码重构，不影响功能
- **修复** - 错误修复
- **文档** - 文档更新
- **安全** - 安全相关改进
- **服务器** - 服务器功能
- **Docker** - 容器化相关
- **搜索** - 搜索功能相关
- **时区** - 时区功能相关
- **测试** - 测试相关改进
- **维护** - 维护性更新

### 获取更新

要获取最新版本，请使用：

```bash
pip install --upgrade toolregistry-hub
```

### 反馈和建议

如果您发现任何问题或有改进建议，请在我们的 [GitHub 仓库](https://github.com/OakLight/toolregistry-hub) 提交 Issue。
