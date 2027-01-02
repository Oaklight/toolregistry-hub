# ToolRegistry Hub Server

[![Docker Image Version](https://img.shields.io/docker/v/oaklight/toolregistry-hub-server?label=Docker&logo=docker)](https://hub.docker.com/r/oaklight/toolregistry-hub-server)
[![GitHub](https://img.shields.io/badge/GitHub-Oaklight/toolregistry--hub-blue?logo=github)](https://github.com/Oaklight/toolregistry-hub)
[![Docs](https://img.shields.io/badge/Docs-ReadTheDocs-blue?logo=readthedocs)](https://toolregistry-hub.readthedocs.io/en/latest/)

[Documentation](https://toolregistry-hub.readthedocs.io/en/latest/) | [中文文档](https://toolregistry-hub.readthedocs.io/zh-cn/latest/) | [GitHub](https://github.com/Oaklight/toolregistry-hub)

Standalone Docker deployment for `toolregistry-hub`, built on the
`oaklight/toolregistry-server` base image. One gateway process exposes
OpenAPI, MCP streamable HTTP, MCP SSE and the opt-in admin panel on port
8000. It **replaces** [oaklight/openwebui-tool-server](https://github.com/Oaklight/openwebui-tool-server).

## Quick start

```sh
cp .env.sample .env          # set API_BEARER_TOKEN and tool API keys
docker compose up -d
```

(Optional) mount a tool configuration file:

```sh
curl -o tools.jsonc https://cdn.jsdelivr.net/gh/Oaklight/toolregistry-hub@master/tools.jsonc.example
chmod 644 tools.jsonc        # readable by appuser (uid 10001)
```

Endpoints:

| Path | Frontend |
|------|----------|
| `/openapi/docs` | OpenAPI documentation |
| `/openapi/openapi.json` | OpenAPI document |
| `/openapi/tools/...` | Tool REST endpoints |
| `/mcp` | MCP streamable HTTP |
| `/sse` | MCP SSE |
| `/admin` | Admin panel (opt-in, `--admin --admin-token-file`) |

Set `GATEWAY_PORT` to change the published port (default `8000`) and
`IMAGE_TAG` to pin the image version (default `latest`). The Compose command
passes `--profile=remote`; remove it to serve local tools such as `file_ops`
and `bash`.

## Direct container run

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

The gateway mounts the OpenAPI frontend at `/openapi` and supports the
opt-in admin panel at `/admin` on the same port. The admin operator token is
separate from `API_BEARER_TOKEN`; mount it read-only into `/config` and use
`--admin-token-file` so the secret does not appear in the process list.

## Build from source

The Dockerfile copies `dist/` for local wheels, so create it first:

```sh
mkdir -p dist
python -m build --wheel
docker build -f docker/Dockerfile -t oaklight/toolregistry-hub-server:latest .
```

Use `--build-arg SERVER_VERSION=0.14.0` to choose the base server image,
`PACKAGE_VERSION` to install a release from PyPI, or `LOCAL_WHEEL` to install
a wheel from `dist/`. Dev builds: `docker compose -f docker/compose.dev.yaml up`.

## Configuration

- `API_BEARER_TOKEN`: bearer token(s), comma-separated for multiple tokens.
- `API_BEARER_TOKENS_FILE`: file with one token per line.
- `BRAVE_API_KEY`, `TAVILY_API_KEY`, `SERPER_API_KEY`,
  `BRIGHTDATA_API_KEY`, `SCRAPELESS_API_KEY`, `SEARXNG_URL`: search
  provider credentials.
- `JINA_API_KEY`, `CDP_ENDPOINT`, `VEILRENDER_ENDPOINT`: optional fetch
  backends.
- `TOOLS_CONFIG` or a mounted `tools.jsonc`: override the packaged tool
  preset. If no config file is present, the packaged default preset is used.
- `/config`: config/state volume in the base image; use it for mounted
  `tools.jsonc` or admin token files.

See [`.env.sample`](.env.sample) and the
[documentation](https://toolregistry-hub.readthedocs.io/en/latest/guides/docker/)
for the full reference.

## Security notes

- The container runs as the unprivileged `appuser` (uid 10001); the
  container boundary is the sandbox.
- The Compose service uses `--profile=remote` by default, which disables
  server-local filesystem, shell and cron tools. Local tools such as
  `file_ops` and `bash` require opting out of that profile.
- Keep `--admin` opt-in, mount the admin token read-only, and do not reuse
  `API_BEARER_TOKEN` as the admin operator token.

## License

MIT
