---
title: Docker Deployment
summary: Deploy ToolRegistry Hub server with Docker and Docker Compose
description: Run the hub server in a container built on toolregistry-server, with a single gateway for OpenAPI, MCP, SSE and the opt-in admin panel.
keywords: docker, compose, gateway, deployment, container
author: Oaklight
---

# Docker Deployment

Pre-built Docker images are built on
[`oaklight/toolregistry-server`](https://hub.docker.com/r/oaklight/toolregistry-server)
and install the Hub with the `server` extra (including the `bashtool`,
`filewright`, `polyfetch` and `polyseek` tool packages; `polyseek` provides
web and academic search). One gateway process exposes OpenAPI, MCP
streamable HTTP, MCP SSE and the opt-in admin panel on port 8000.

## Docker Files

The project includes several Docker-related files in the `docker/` directory:

- [`Dockerfile`](https://github.com/Oaklight/toolregistry-hub/blob/master/docker/Dockerfile) — Container definition built on `oaklight/toolregistry-server:0.13.0`
- [`compose.yaml`](https://github.com/Oaklight/toolregistry-hub/blob/master/docker/compose.yaml) — Docker Compose configuration with the single gateway service
- [`compose.dev.yaml`](https://github.com/Oaklight/toolregistry-hub/blob/master/docker/compose.dev.yaml) — Local build configuration
- [`.env.sample`](https://github.com/Oaklight/toolregistry-hub/blob/master/docker/.env.sample) — Sample environment variables file
- [`Makefile`](https://github.com/Oaklight/toolregistry-hub/blob/master/docker/Makefile) — Build automation and deployment targets

## Quick Start

The quickest way to get started is using the pre-built Docker image with Docker Compose:

1. Create a `.env` file based on the sample
2. (Optional) Create a `tools.jsonc` file to customize which tools are loaded (see [Tool Configuration](#tool-configuration) below)
3. Start the server using Docker Compose: `docker compose up -d`

The server is available at `http://localhost:8000` (or the port set by `GATEWAY_PORT`).

Endpoints:

| Path | Frontend |
|------|----------|
| `/openapi/docs` | OpenAPI documentation |
| `/openapi/openapi.json` | OpenAPI document |
| `/openapi/tools/...` | Tool REST endpoints |
| `/mcp` | MCP streamable HTTP |
| `/sse` | MCP SSE |
| `/admin` | Admin panel (opt-in, `--admin --admin-token-file`) |

## Environment Variables

Key environment variables:

- `API_BEARER_TOKEN`: Authentication token for API access
- `GATEWAY_PORT`: External port for the gateway (default: 8000)
- `IMAGE_TAG`: Docker image tag to use (default: `latest`)
- `SEARXNG_URL`: URL for SearXNG search engine
- `BRAVE_API_KEY`: API key for Brave search, supporting comma separating multiple keys (round robin)
- `TAVILY_API_KEY`: API key for Tavily search, supporting comma separating multiple keys (round robin)
- `JINA_API_KEY`: Optional Jina Reader API key for authenticated requests (comma-separated for multi-key rotation)
- `CDP_ENDPOINT`: Optional WebSocket URL of a CDP-compatible browser for self-hosted SPA rendering (e.g., `ws://localhost:9222`)
- `WEBSEARCH_PRIORITY`: Comma-separated engine priority order for auto mode
- `WEBSEARCH_PARALLEL_ENGINES`: Comma-separated engines to query in parallel mode (default: `brightdata,brave`)

## Architecture

### Single Gateway

The Compose stack runs one `gateway` service. The gateway serves every
frontend on one port:

| Path | Backend | Description |
|------|---------|-------------|
| `/openapi/docs` | OpenAPI | Interactive API documentation |
| `/openapi/openapi.json` | OpenAPI | OpenAPI document |
| `/mcp` | MCP streamable-http | Primary MCP endpoint |
| `/sse` | MCP SSE | Server-Sent Events transport |
| `/admin` | Admin panel | Opt-in operator panel |

The Compose service passes `--profile=remote` by default. Remove that flag or
set a profile in your own command to serve local tools such as `file_ops` and
`bash`.

### Admin Panel Access

The admin panel is a gateway frontend, disabled by default. Enable it on the
service command with an operator token:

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

The panel is then served at `/admin` on the same port. The operator token is
separate from `API_BEARER_TOKEN`; mount it read-only and keep it out of the
process list by using `--admin-token-file`.

For a standalone panel with the Kanban tab in its own process, use
`toolregistry-hub admin`; see the [Admin Panel guide](admin_panel.md).

The Docker image is available for both `linux/amd64` and `linux/arm64` architectures. Multi-arch images are automatically built and published to DockerHub on each release.

## Server Modes

The gateway serves all modes simultaneously on one port by default. To run a
single mode, override the command:

### OpenAPI Mode

```bash
docker run -p 8000:8000 oaklight/toolregistry-hub-server:latest toolregistry-hub openapi --host=0.0.0.0 --port=8000
```

### MCP Mode with Streamable HTTP Transport

```bash
docker run -p 8000:8000 oaklight/toolregistry-hub-server:latest toolregistry-hub mcp --transport=streamable-http --host=0.0.0.0 --port=8000
```

### MCP Mode with SSE Transport

```bash
docker run -p 8000:8000 oaklight/toolregistry-hub-server:latest toolregistry-hub mcp --transport=sse --host=0.0.0.0 --port=8000
```

## Tool Configuration

You can customize which tools are loaded at startup using a `tools.jsonc` configuration file. The Docker Compose files mount `./tools.jsonc` into the container automatically.

### Setup

1. Download the example configuration:

    ```bash
    # Via jsDelivr CDN (recommended, works in regions where GitHub is not directly accessible)
    curl -o tools.jsonc https://cdn.jsdelivr.net/gh/Oaklight/toolregistry-hub@master/tools.jsonc.example

    # Or directly from GitHub
    curl -o tools.jsonc https://raw.githubusercontent.com/Oaklight/toolregistry-hub/master/tools.jsonc.example

    # Ensure the file is readable by the container user (appuser, uid=10001)
    chmod 644 tools.jsonc
    ```

2. Edit `tools.jsonc` to customize your setup:

    ```jsonc
    {
      // Denylist mode: all tools enabled except those listed
      "mode": "denylist",
      "disabled": [
        "file_ops"     // security sensitive
      ]
    }
    ```

3. Restart the container:

    ```bash
    docker compose restart
    ```

### Configuration Options

- **`mode`**: `"denylist"` (default) or `"allowlist"`
- **`disabled`**: Namespaces to disable (denylist mode)
- **`enabled`**: Namespaces to enable (allowlist mode)
- **`tools`**: Custom tool class list (optional, overrides built-in defaults)

For full configuration details, see the [Server Configuration — Tool Configuration](server.md#tool-configuration) documentation.

!!! tip "No Configuration File"
    If no `tools.jsonc` file is present, the server loads the packaged default tool preset. The volume mount will simply be ignored if the file doesn't exist.

## Build from Source

The Dockerfile copies `dist/` for local wheels, so create it first:

```bash
mkdir -p dist
python -m build --wheel
docker build -f docker/Dockerfile -t oaklight/toolregistry-hub-server:latest .
```

Use `--build-arg SERVER_VERSION=0.13.0` to choose the base server image,
`PACKAGE_VERSION` to install a release from PyPI, or `LOCAL_WHEEL` to install
a wheel from `dist/`.

## Development Deployment

The Makefile includes a `deploy-dev` target for building and deploying to a remote server:

```bash
make deploy-dev SSH_TARGET=your-server
```

This target:

1. Builds a Python wheel from the current source
2. Builds the Docker image locally
3. Transfers the image via zstd compression over SSH
4. Restarts the remote Docker Compose stack
5. Runs a health check against the deployed service

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Container fails to start | `docker logs <container>` |
| Cannot connect to server | Check port mapping and firewall rules |
| Auth failing | Verify `API_BEARER_TOKEN` matches the request header |
| Search tools unavailable | Confirm API keys are set — see [Environment Variables](../reference/environment.md) |
