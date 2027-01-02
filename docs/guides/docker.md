---
title: Docker 部署
summary: 使用 Docker 和 Docker Compose 部署 ToolRegistry Hub 服务器
description: 使用基于 toolregistry-server 的容器运行 Hub，单个网关同时提供 OpenAPI、MCP、SSE 以及可选的管理面板。
keywords: docker, compose, gateway, deployment, container
author: Oaklight
---

# Docker 部署

预构建的 Docker 镜像基于
[`oaklight/toolregistry-server`](https://hub.docker.com/r/oaklight/toolregistry-server)
构建，并安装带 `server` extra 的 Hub（包含 `bashtool`、`filewright`、
`polyfetch` 与 `polyseek` 工具包；`polyseek` 同时提供网络搜索与学术搜索）。
单个网关进程在端口 8000 上同时提供 OpenAPI、MCP streamable HTTP、MCP SSE
以及可选的管理面板。

## Docker 文件

项目在 `docker/` 目录中包含几个与 Docker 相关的文件：

- [`Dockerfile`](https://github.com/Oaklight/toolregistry-hub/blob/master/docker/Dockerfile) — 基于 `oaklight/toolregistry-server:0.13.0` 的容器定义
- [`compose.yaml`](https://github.com/Oaklight/toolregistry-hub/blob/master/docker/compose.yaml) — 单网关服务的 Docker Compose 配置
- [`compose.dev.yaml`](https://github.com/Oaklight/toolregistry-hub/blob/master/docker/compose.dev.yaml) — 本地构建配置
- [`.env.sample`](https://github.com/Oaklight/toolregistry-hub/blob/master/docker/.env.sample) — 环境变量示例文件
- [`Makefile`](https://github.com/Oaklight/toolregistry-hub/blob/master/docker/Makefile) — 构建自动化和部署目标

## 快速开始

最快的入门方式是使用预构建的 Docker 镜像和 Docker Compose：

1. 基于示例创建 `.env` 文件
2. （可选）创建 `tools.jsonc` 文件以自定义加载的工具（参见下方[工具配置](#工具配置)）
3. 使用 Docker Compose 启动服务器：`docker compose up -d`

服务器将在 `http://localhost:8000`（或 `GATEWAY_PORT` 指定的端口）可用。

入口：

| 路径 | 前端 |
|------|------|
| `/openapi/docs` | OpenAPI 文档 |
| `/openapi/openapi.json` | OpenAPI 文档 JSON |
| `/openapi/tools/...` | 工具 REST 端点 |
| `/mcp` | MCP streamable HTTP |
| `/sse` | MCP SSE |
| `/admin` | 管理面板（需 `--admin --admin-token-file` 启用） |

## 环境变量

主要环境变量：

- `API_BEARER_TOKEN`：API 访问认证令牌
- `GATEWAY_PORT`：网关外部端口（默认：8000）
- `IMAGE_TAG`：Docker 镜像标签（默认：`latest`）
- `SEARXNG_URL`：SearXNG 搜索引擎 URL
- `BRAVE_API_KEY`：Brave 搜索 API 密钥，支持逗号分隔多个密钥（轮询使用）
- `TAVILY_API_KEY`：Tavily 搜索 API 密钥，支持逗号分隔多个密钥（轮询使用）
- `JINA_API_KEY`：可选的 Jina Reader API 密钥，用于认证请求（逗号分隔支持多密钥轮转）
- `CDP_ENDPOINT`：可选的 CDP 兼容浏览器 WebSocket URL，用于自托管 SPA 渲染（例如 `ws://localhost:9222`）
- `WEBSEARCH_PRIORITY`：逗号分隔的引擎优先级顺序（auto 模式）
- `WEBSEARCH_PARALLEL_ENGINES`：逗号分隔的并行查询引擎（默认：`brightdata,brave`）

## 架构

### 单网关

Compose 服务栈只运行一个 `gateway` 服务。网关在一个端口上提供所有前端：

| 路径 | 后端 | 说明 |
|------|------|------|
| `/openapi/docs` | OpenAPI | 交互式 API 文档 |
| `/openapi/openapi.json` | OpenAPI | OpenAPI 文档 |
| `/mcp` | MCP streamable-http | 主要 MCP 端点 |
| `/sse` | MCP SSE | Server-Sent Events 传输 |
| `/admin` | 管理面板 | 可选运维面板 |

Compose 服务默认传入 `--profile=remote`。如需提供 `file_ops`、`bash` 等本地
工具，请移除该标志或使用自定义命令设置 profile。

### 管理面板访问

管理面板是网关的一个前端，默认关闭。在服务命令中加入运维令牌即可启用：

```yaml
command:
  [
    "toolregistry-hub",
    "gateway",
    "--host=0.0.0.0",
    "--port=8000",
    "--admin",
    "--admin-token-file=/config/admin-token",
  ]
volumes:
  - ./admin-token:/config/admin-token:ro
```

启用后，管理面板位于同一端口的 `/admin`。运维令牌与 `API_BEARER_TOKEN`
相互独立；请只读挂载令牌文件并使用 `--admin-token-file`，避免令牌出现在进程
列表中。

如需带 Kanban 标签页的独立管理面板进程，请使用 `toolregistry-hub admin`；
参见 [Admin 面板指南](admin_panel.md)。

Docker 镜像同时支持 `linux/amd64` 和 `linux/arm64` 架构。多架构镜像在每次发布时自动构建并发布到 DockerHub。

## 服务器模式

网关默认在同一端口同时提供所有模式。如需只运行单一模式，可覆盖启动命令：

### OpenAPI 模式

```bash
docker run -p 8000:8000 oaklight/toolregistry-hub-server:latest toolregistry-hub openapi --host=0.0.0.0 --port=8000
```

### MCP 模式与可流式 HTTP 传输

```bash
docker run -p 8000:8000 oaklight/toolregistry-hub-server:latest toolregistry-hub mcp --transport=streamable-http --host=0.0.0.0 --port=8000
```

### MCP 模式与 SSE 传输

```bash
docker run -p 8000:8000 oaklight/toolregistry-hub-server:latest toolregistry-hub mcp --transport=sse --host=0.0.0.0 --port=8000
```

## 工具配置

您可以使用 `tools.jsonc` 配置文件自定义启动时加载的工具。Docker Compose 文件会自动将 `./tools.jsonc` 挂载到容器中。

### 设置步骤

1. 下载示例配置：

    ```bash
    # 通过 jsDelivr CDN（推荐，适用于无法直接访问 GitHub 的地区）
    curl -o tools.jsonc https://cdn.jsdelivr.net/gh/Oaklight/toolregistry-hub@master/tools.jsonc.example

    # 或直接从 GitHub 下载
    curl -o tools.jsonc https://raw.githubusercontent.com/Oaklight/toolregistry-hub/master/tools.jsonc.example

    # 确保容器用户（appuser, uid=10001）可以读取该文件
    chmod 644 tools.jsonc
    ```

2. 编辑 `tools.jsonc` 自定义配置：

    ```jsonc
    {
      // 拒绝列表模式：除列出的工具外，所有工具均启用
      "mode": "denylist",
      "disabled": [
        "file_ops"     // 安全敏感
      ]
    }
    ```

3. 重启容器：

    ```bash
    docker compose restart
    ```

### 配置选项

- **`mode`**：`"denylist"`（默认）或 `"allowlist"`
- **`disabled`**：要禁用的命名空间（拒绝列表模式）
- **`enabled`**：要启用的命名空间（允许列表模式）
- **`tools`**：自定义工具类列表（可选，覆盖内置默认值）

完整配置详情请参阅[服务器模式 - 工具配置](server.md#工具配置)文档。

!!! tip "无配置文件"
    如果没有 `tools.jsonc` 文件，服务器将使用包内默认工具预设。如果文件不存在，卷挂载将被忽略。

## 从源码构建

Dockerfile 会从 `dist/` 复制本地 wheel，请先创建该目录：

```bash
mkdir -p dist
python -m build --wheel
docker build -f docker/Dockerfile -t oaklight/toolregistry-hub-server:latest .
```

可用 `--build-arg SERVER_VERSION=0.13.0` 选择基镜像版本，用 `PACKAGE_VERSION`
从 PyPI 安装指定版本，或用 `LOCAL_WHEEL` 安装 `dist/` 中的 wheel。

## 开发部署

Makefile 包含 `deploy-dev` 目标，用于构建并部署到远程服务器：

```bash
make deploy-dev SSH_TARGET=your-server
```

该目标会：

1. 从当前源码构建 Python wheel
2. 在本地构建 Docker 镜像
3. 通过 SSH 以 zstd 压缩传输镜像
4. 重启远程 Docker Compose 服务栈
5. 运行健康检查

## 故障排除

| 问题 | 解决方案 |
|------|----------|
| 容器无法启动 | 使用 `docker logs <container>` 检查日志 |
| 无法连接到服务器 | 确保端口正确映射 |
| 认证问题 | 验证 `API_BEARER_TOKEN` 是否正确设置 |
| 搜索功能不工作 | 确认搜索服务的 API 密钥是否有效 |
