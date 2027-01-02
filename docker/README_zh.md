# ToolRegistry Hub 服务器

[![Docker Image Version](https://img.shields.io/docker/v/oaklight/toolregistry-hub-server?label=Docker&logo=docker)](https://hub.docker.com/r/oaklight/toolregistry-hub-server)
[![GitHub](https://img.shields.io/badge/GitHub-Oaklight/toolregistry--hub-blue?logo=github)](https://github.com/Oaklight/toolregistry-hub)
[![文档](https://img.shields.io/badge/文档-ReadTheDocs-blue?logo=readthedocs)](https://toolregistry-hub.readthedocs.io/zh-cn/latest/)

[文档](https://toolregistry-hub.readthedocs.io/zh-cn/latest/) | [English Documentation](https://toolregistry-hub.readthedocs.io/en/latest/) | [GitHub](https://github.com/Oaklight/toolregistry-hub)

`toolregistry-hub` 的独立 Docker 部署，建立在 `oaklight/toolregistry-server`
基镜像之上。单个网关进程在端口 8000 上提供 OpenAPI、MCP streamable HTTP、
MCP SSE 以及可选的管理面板。它**取代**了
[oaklight/openwebui-tool-server](https://github.com/Oaklight/openwebui-tool-server)。

## 快速开始

```sh
cp .env.sample .env          # 设置 API_BEARER_TOKEN 与工具 API 密钥
docker compose up -d
```

（可选）挂载工具配置文件：

```sh
curl -o tools.jsonc https://cdn.jsdelivr.net/gh/Oaklight/toolregistry-hub@master/tools.jsonc.example
chmod 644 tools.jsonc        # 确保容器用户 appuser (uid 10001) 可读
```

入口：

| 路径 | 前端 |
|------|------|
| `/openapi/docs` | OpenAPI 文档 |
| `/openapi/openapi.json` | OpenAPI 文档 JSON |
| `/openapi/tools/...` | 工具 REST 端点 |
| `/mcp` | MCP streamable HTTP |
| `/sse` | MCP SSE |
| `/admin` | 管理面板（需 `--admin --admin-token-file` 启用） |

可通过 `GATEWAY_PORT` 修改发布端口（默认 `8000`），通过 `IMAGE_TAG` 固定
镜像版本（默认 `latest`）。Compose 启动命令默认传入 `--profile=remote`；
如需提供 `file_ops`、`bash` 等本地工具，请移除该标志。

## 直接运行容器

```sh
docker run --rm -p 8000:8000 --env-file .env oaklight/toolregistry-hub-server:latest
docker run --rm -p 8000:8000 --env-file .env oaklight/toolregistry-hub-server:latest \
  toolregistry-hub openapi --host=0.0.0.0 --port=8000
docker run --rm -p 8000:8000 --env-file .env oaklight/toolregistry-hub-server:latest \
  toolregistry-hub mcp --transport=streamable-http --host=0.0.0.0 --port=8000
docker run --rm -p 8000:8000 --env-file .env oaklight/toolregistry-hub-server:latest \
  toolregistry-hub gateway --host=0.0.0.0 --port=8000 --admin \
  --admin-token-file=/config/admin-token
```

网关把 OpenAPI 前端挂载在 `/openapi`，并在同一端口支持可选的管理面板
`/admin`。管理面板的运维令牌与 `API_BEARER_TOKEN` 相互独立；请只读挂载到
`/config` 并使用 `--admin-token-file`，避免令牌出现在进程列表中。

## 从源码构建

Dockerfile 会从 `dist/` 复制本地 wheel，请先创建该目录：

```sh
mkdir -p dist
python -m build --wheel
docker build -f docker/Dockerfile -t oaklight/toolregistry-hub-server:latest .
```

可用 `--build-arg SERVER_VERSION=0.14.0` 选择基镜像版本，用 `PACKAGE_VERSION`
从 PyPI 安装指定版本，或用 `LOCAL_WHEEL` 安装 `dist/` 中的 wheel。开发构建：
`docker compose -f docker/compose.dev.yaml up`。

## 配置

- `API_BEARER_TOKEN`：Bearer 令牌，多个令牌以逗号分隔。
- `API_BEARER_TOKENS_FILE`：每行一个令牌的文件。
- `BRAVE_API_KEY`、`TAVILY_API_KEY`、`SERPER_API_KEY`、
  `BRIGHTDATA_API_KEY`、`SCRAPELESS_API_KEY`、`SEARXNG_URL`：搜索服务凭证。
- `JINA_API_KEY`、`CDP_ENDPOINT`、`VEILRENDER_ENDPOINT`：可选的抓取后端。
- `TOOLS_CONFIG` 或挂载的 `tools.jsonc`：覆盖包内工具预设。没有配置文件时
  使用包内默认预设。
- `/config`：基镜像中的配置/状态卷；可挂载 `tools.jsonc` 或管理面板令牌文件。

完整参考见 [`.env.sample`](.env.sample) 与
[文档](https://toolregistry-hub.readthedocs.io/zh-cn/latest/guides/docker/)。

## 安全说明

- 容器以非特权用户 `appuser`（uid 10001）运行；容器边界就是沙箱。
- Compose 服务默认使用 `--profile=remote`，禁用服务器本地文件系统、Shell
  和定时任务工具。`file_ops`、`bash` 等本地工具需要退出该 profile。
- 保持 `--admin` 为显式开启，只读挂载管理令牌，并避免把
  `API_BEARER_TOKEN` 复用为管理面板运维令牌。

## 许可证

MIT
