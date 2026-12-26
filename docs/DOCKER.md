# Run Tessellate in Docker

For a server or a NAS. Tessellate is designed to pair with a local AI model
(Ollama, LM Studio or llama.cpp recommended) but works without one: capture,
search by keyword, documents and boards need no model.

The files are `docker/Dockerfile` and `compose.yaml` at the repository root, so
one command starts it. The image was built and run on 2026-12-22 with no
network: the default image is 928 MB on disk (252 MB to pull), runs as `mm`,
answers `/` and `/health` on port 8000, writes the notebook to `/data` and finds
a note by meaning. Without search by meaning (`WITH_EMBEDDER=0`) it is 597 MB.

## Quick start

From the repository root:

```bash
docker compose up -d --build
```

Open `http://localhost:8000` and set a password on the first screen. To seed one
instead, start with `TESSELLATE_FIRST_PASSWORD=choose-a-long-one docker compose
up -d --build`: it is used only while the notebook has no password, is never
logged, and is dropped from the process once read. After the first start, stop
passing it: the password lives in the notebook.

The container needs no internet at run time. The port is published on this
computer only, the model server is the one on your host, and anything that
reaches further (dictation models, picture reading, updates, web search) stays
off until you ask for it in Settings. The Settings, Privacy pane shows what the
container has contacted. The health check is in the image and in `compose.yaml`
(`docker compose ps` shows `healthy`).

Logs: `docker compose logs -f`. Stop: `docker compose down` (volumes are kept).

## Where the data lives

Two named volumes, set in `compose.yaml`:

| Volume | In the container | Holds |
| --- | --- | --- |
| `memorymap-data` | `/data` | Database, uploads, the LAN certificate, backups |
| `memorymap-models` | `/models` | Downloaded embedding and OCR models (`HF_HOME`) |

The volumes keep the fixed names `docker_memorymap-data` and
`docker_memorymap-models` whichever folder the file is in (list them with
`docker volume ls`), so a notebook from an earlier copy of this file is found
again.

**Back up** the notebook by either route:

- In the app: Settings, Import & export, Export full backup (a portable zip).
- From the host, a copy of the volume (stop the container first so the database is quiet):

```bash
docker compose stop
docker run --rm -v docker_memorymap-data:/data -v "$PWD":/backup alpine \
  tar czf /backup/tessellate-data.tgz -C /data .
docker compose start
```

Check the volume name with `docker volume ls` first. To restore, extract the
archive into an empty volume the same way.

`docker compose down -v` deletes the volumes, and your notes with them.

## Port and network exposure

`compose.yaml` publishes `127.0.0.1:8000:8000`: reachable from the Docker host
only. Inside the container `TESSELLATE_BIND=0.0.0.0` (the bridge is not
loopback), which is why the loopback publish matters.

**LAN caveat.** Changing the mapping to `8000:8000` puts the notebook, over
plain http, on every network the host is on. Do not do that. For other devices,
keep the loopback publish and put a reverse proxy with TLS (Caddy, nginx,
Traefik) in front. Then set `TESSELLATE_ALLOWED_HOSTS` to the public name the
proxy forwards (`notes.example.com`, several comma-separated, names only), or
the app answers 421. The "Allow other devices" switch does not apply in a
container; use the port mapping and the proxy instead. Set a strong password
before you expose it at all.

## Environment variables

Those the image or compose file sets, and the ones the code reads that make sense in a container.

| Variable | Default in the image | What it does |
| --- | --- | --- |
| `TESSELLATE_DATA_DIR` | `/data` | Where the notebook lives |
| `TESSELLATE_BIND` | `0.0.0.0` | Address the server binds inside the container (unset elsewhere: `127.0.0.1`) |
| `TESSELLATE_PORT` | `8000` | Port inside the container; change the mapping to match |
| `TESSELLATE_FIRST_PASSWORD` | unset (compose passes it through from your shell) | Seeds a password while none is set |
| `TESSELLATE_ALLOWED_HOSTS` | unset (compose passes it through) | Host names a reverse proxy forwards |
| `OLLAMA_URL` | `http://host.docker.internal:11434` | Where Ollama is |
| `HF_HOME` | `/models/hf` | Model cache, on the models volume |
| `TESSELLATE_RAM_GB` | detected | Overrides the memory the app thinks it has; set it if a container limit is lower than the host's |
| `TESSELLATE_EMBED_THREADS` | `1` | Threads for the built-in search model |
| `TESSELLATE_LAN_PORT` | `8443` | HTTPS port for LAN mode; not used in a container |

Search by meaning comes with the image (ONNX Runtime, fastembed and the models,
about 200 MB) and works with no network. `--build-arg WITH_EMBEDDER=0` (or
`WITH_EMBEDDER: "0"` in compose) leaves it out: search by keyword, plus an
Ollama embedder.

## Connect a model server on the host

The model server runs on the host, not in the container. `compose.yaml` already
maps `host.docker.internal` to the host (`extra_hosts: host-gateway`, which
Linux needs).

| Server | Address from the container | Notes |
| --- | --- | --- |
| Ollama | `http://host.docker.internal:11434` (the `OLLAMA_URL` default) | Make Ollama listen beyond loopback: `OLLAMA_HOST=0.0.0.0` |
| LM Studio | `http://host.docker.internal:1234/v1` | Turn on "Serve on local network" |
| llama.cpp `llama-server` | `http://host.docker.internal:8080/v1` | Start it with `--host 0.0.0.0` |

For Ollama nothing else is needed. For LM Studio and llama.cpp, open Settings,
Models, Model backend, pick "LM Studio / llama.cpp / Jan / vLLM", enter the
address (ending `/v1`) and press Connect. The "Keep Atlas on this machine"
switch accepts addresses on your own network, which includes the host. A server
on another machine works the same way with its LAN address. Which model suits
your hardware is in [MODELS.md](MODELS.md).

A host firewall may block the Docker bridge from reaching those ports; allow the
bridge subnet if Connect fails.

## Use it from Claude or another AI (MCP)

The tool server answers at `http://localhost:8000/mcp` on the same port, so an
MCP client on the host connects with nothing else installed and nothing leaving
the machine. `compose.yaml` sets `TESSELLATE_PUBLISHED_ON_LOOPBACK=1`: because
the port is published on the host's loopback only, a request from the Docker
bridge's private address is taken as this computer for the tool server. Make a
link and its Undo ask for more: the container's own gateway, and `localhost` in
the address bar. A public or forwarded address never is. Other controls
that act on the computer, Offline lock among them, still treat the host's browser
as another device.
Remove that line if you change the port mapping, and the tool server then
refuses the host unless LAN mode is on.

1. Open Settings, Tools it can use, Use these tools from another app.
2. Choose which notes the app may reach: fill Categories or Tags
   (comma-separated), or leave both empty for the whole notebook. Tick This app
   can add and change notes only if it should write.
3. Either press Make a link and paste the snippet into the client (an
   `Authorization: Bearer` header), or give the client the address
   `http://localhost:8000/mcp` and let it sign in with OAuth: its page waits,
   the sign-in shows under Waiting to sign in with a short code, and you press
   Approve, with your password, once the codes match.

Revoke ends a link or a sign-in at once. A remote client such as claude.ai has
to reach the address itself, so it needs the reverse proxy above (with the name
in `TESSELLATE_ALLOWED_HOSTS`); the sign-in is still approved in Settings, by a
signed-in device. The full security model is in [MCP.md](MCP.md#over-http).

## Check a build on your machine

These steps check an image you built. They take about ten minutes and need a
machine with Docker.

1. Build and start: `TESSELLATE_FIRST_PASSWORD=choose-a-long-one docker compose
   up -d --build`, then `curl -s localhost:8000/health` answers.
2. Offline: `docker run -d --name tess-offline --network none -e
   TESSELLATE_FIRST_PASSWORD=x docker-memorymap` (the image name is in `docker
   image ls`), wait ten seconds, then `docker exec tess-offline python -c
   "import urllib.request as u;
   print(u.urlopen('http://127.0.0.1:8000/health').status)"` prints `200`.
   Remove it: `docker rm -f tess-offline`.
3. The tool server through the published port: `curl -si localhost:8000/mcp -X
   POST` is a `401` whose `WWW-Authenticate` names
   `http://localhost:8000/.well-known/oauth-protected-resource`.
4. The metadata: `curl -s localhost:8000/.well-known/oauth-protected-resource`
   has `"resource": "http://localhost:8000/mcp"`, and `curl -s
   localhost:8000/.well-known/oauth-authorization-server` has `"issuer":
   "http://localhost:8000"`.
5. A link works: in Settings, Tools it can use, press Make a link, then `curl -s
   localhost:8000/mcp -X POST -H "Authorization: Bearer <token>" -H
   "content-type: application/json" -d
   '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'` lists the tools.
6. The guard: comment out `TESSELLATE_PUBLISHED_ON_LOOPBACK` in `compose.yaml`,
   `up -d`, and the same call is a `403`. Put the line back.

## Updating

```bash
git pull
docker compose up -d --build
```

The volumes are reused, so the notebook and downloaded models stay. Take a
backup first; the app migrates the database on start.

## Troubleshooting

- **421 Misdirected Request:** you reached it by a name the app does not know.
  Add the name to `TESSELLATE_ALLOWED_HOSTS`.
- **Cannot reach it from another device:** by design, the port is loopback only.
  See the network section.
- **Model not found or Connect fails:** from inside the container, `localhost`
  is the container. Use `host.docker.internal`, and check the server listens
  beyond loopback.
- **On Linux, `host.docker.internal` does not resolve:** keep the `extra_hosts`
  line in `compose.yaml`.
- **Locked out:** `docker compose exec memorymap python -m tessellate
  --reset-password` clears the password (private notes stay sealed), then set a
  new one with `TESSELLATE_FIRST_PASSWORD` on the next start.
- **Permission error on `/data`:** the container runs as uid 1000 (`mm`). If you
  swap the volume for a bind mount, `chown 1000:1000` the folder.
- **Not available in a container:** the desktop window and tray, native file dialogs, and shortcuts.

More fixes are in [TROUBLESHOOTING.md](TROUBLESHOOTING.md) and the shorter
Docker note in [INSTALL.md](INSTALL.md#docker).
