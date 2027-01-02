# ToolRegistry Hub 文档

[![PyPI version](https://img.shields.io/pypi/v/toolregistry-hub?color=green)](https://pypi.org/project/toolregistry-hub/)
[![TestPyPI version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Ftest.pypi.org%2Fpypi%2Ftoolregistry-hub%2Fjson&query=%24.info.version&label=TestPyPI&color=orange)](https://test.pypi.org/project/toolregistry-hub/)
[![Docker Image](https://img.shields.io/docker/v/oaklight/toolregistry-hub-server?label=docker&color=green)](https://hub.docker.com/r/oaklight/toolregistry-hub-server)
[![CI](https://github.com/Oaklight/toolregistry-hub/actions/workflows/ci.yml/badge.svg)](https://github.com/Oaklight/toolregistry-hub/actions/workflows/ci.yml)

[English version](readme_en.md) | 中文版

欢迎使用 ToolRegistry Hub 文档！本文档提供了对项目中所有工具的详细说明。

## 生态系统

| 包 | 描述 | PyPI | TestPyPI | 文档 |
|---|------|------|----------|------|
| [**toolregistry**](https://github.com/Oaklight/ToolRegistry) | 核心库 — 工具注册、Schema 生成、执行 | [![PyPI](https://img.shields.io/pypi/v/toolregistry?color=green)](https://pypi.org/project/toolregistry/) | [![TestPyPI](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Ftest.pypi.org%2Fpypi%2Ftoolregistry%2Fjson&query=%24.info.version&label=TestPyPI&color=orange)](https://test.pypi.org/project/toolregistry/) | [文档](https://toolregistry.readthedocs.io/) |
| [**toolregistry-server**](https://github.com/Oaklight/toolregistry-server) | 服务端适配器 — 通过 OpenAPI 和 MCP 暴露工具 | [![PyPI](https://img.shields.io/pypi/v/toolregistry-server?color=green)](https://pypi.org/project/toolregistry-server/) | [![TestPyPI](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Ftest.pypi.org%2Fpypi%2Ftoolregistry-server%2Fjson&query=%24.info.version&label=TestPyPI&color=orange)](https://test.pypi.org/project/toolregistry-server/) | [文档](https://toolregistry-server.readthedocs.io/) |
| [**toolregistry-hub**](https://github.com/Oaklight/toolregistry-hub) | 即用工具集 — 计算器、网页搜索、文件操作等 | [![PyPI](https://img.shields.io/pypi/v/toolregistry-hub?color=green)](https://pypi.org/project/toolregistry-hub/) | [![TestPyPI](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Ftest.pypi.org%2Fpypi%2Ftoolregistry-hub%2Fjson&query=%24.info.version&label=TestPyPI&color=orange)](https://test.pypi.org/project/toolregistry-hub/) | [文档](https://toolregistry-hub.readthedocs.io/) |

## 📚 文档

如需详细文档，请访问我们的 ReadTheDocs 页面：

- **中文文档**: [https://toolregistry-hub.readthedocs.io/zh-cn/latest/](https://toolregistry-hub.readthedocs.io/zh-cn/latest/)
- **English Documentation**: [https://toolregistry-hub.readthedocs.io/en/latest/](https://toolregistry-hub.readthedocs.io/en/latest/)
- **更新日志**: [https://toolregistry-hub.readthedocs.io/zh-cn/latest/changelog/](https://toolregistry-hub.readthedocs.io/zh-cn/latest/changelog/)

## 工具概览

ToolRegistry Hub 是一个提供各种实用工具的 Python 库，旨在支持各种常见任务。以下是主要工具类别：

- 计算器工具 - 提供各种数学计算功能
- 日期时间工具 - 处理日期、时间和时区转换
- 文件操作工具 - 提供文件内容操作功能
- 文件系统工具 - 提供文件系统操作功能
- 网络搜索工具 - 提供网络搜索功能
- 单位转换工具 - 提供各种单位之间的转换
- 看板工具 - 按项目组织的任务追踪，带独立 admin 面板
- 其他工具 - 其他实用工具
- 服务器模式 - REST API 和 MCP 服务器
- Docker 部署 - Docker 容器化部署

如需了解每个工具类别的详细信息，请参阅[在线文档](https://toolregistry-hub.readthedocs.io/zh-cn/latest/)。

## 快速入门

要使用 ToolRegistry Hub，首先需要安装该库：

```bash
pip install toolregistry-hub
```

然后，您可以导入并使用所需的工具：

```python
from toolregistry_hub import Calculator, DateTime, FileOps

# 使用计算器
result = Calculator.evaluate("2 + 2 * 3")
print(result)  # 输出: 8

# 获取当前时间
current_time = DateTime.now()
print(current_time)
```

### 可选工具 extra

`BashTool`、文件操作工具、网页获取工具以及网页搜索与学术搜索工具来自独立
发布的包，以可选 extra 提供（全部包含在 `toolregistry-hub[server]` 中）：

```bash
pip install toolregistry-hub[bashtool]     # BashTool（bashtool>=0.4.0）
pip install toolregistry-hub[filewright]   # FileOps（filewright>=0.13.0）
pip install toolregistry-hub[fetch]        # Fetch（polyfetch>=0.1.0）
pip install toolregistry-hub[polyseek]     # WebSearch 与搜索引擎（polyseek>=0.17.0）
pip install toolregistry-hub[academics]    # AcademicSearch（polyseek>=0.17.0）
```

裸 `toolregistry-hub` 安装无需这些 extra 即可导入。

### 服务端 extra

```bash
pip install toolregistry-hub[server]          # 全部工具 + OpenAPI 与 MCP 服务
pip install toolregistry-hub[server-openapi]  # OpenAPI / 网关服务
pip install toolregistry-hub[server-mcp]      # MCP 服务
```

`server-openapi` 与 `server-mcp` 是功能标记 extra：OpenAPI 与 MCP 服务运行在
`toolregistry-server` 自带的原生实现上，这两个 extra 除 `toolregistry-server`
外不安装任何第三方包。保留它们是为了让每种传输方式在依赖列表中清晰可见。

## Docker

预构建镜像发布在 Docker Hub：
[`oaklight/toolregistry-hub-server`](https://hub.docker.com/r/oaklight/toolregistry-hub-server)，
基于 `oaklight/toolregistry-server:0.14.0` 构建。单个网关进程在端口 8000 上
提供 OpenAPI（`/openapi`）、MCP streamable HTTP（`/mcp`）、MCP SSE（`/sse`）
以及可选的管理面板（`/admin`）：

```bash
docker run -d --name toolregistry-hub -p 8000:8000 \
  -e API_BEARER_TOKEN=your_token_here \
  oaklight/toolregistry-hub-server:latest
```

Compose、管理面板与配置详情见
[Docker 部署](https://toolregistry-hub.readthedocs.io/zh-cn/latest/guides/docker/)
与 [`docker/README_zh.md`](docker/README_zh.md)。

## 文档结构

本文档按工具类别组织，每个工具类别有自己的页面，详细说明了该类别下的所有工具、方法和用法示例。

## 贡献

如果您想为 ToolRegistry Hub 做出贡献，请参阅 [GitHub 仓库](https://github.com/Oaklight/toolregistry-hub)。
