# Local chat stack

Open WebUI as the chat interface, a self-hosted SearXNG for web search, and `llama-server` on the host for the model. Everything listens on localhost only.

In a chat the model can, by itself:

- search the web and read pages (`search_web`, `fetch_url`, through SearXNG; no API keys);
- create, search and edit notes that persist across chats (Open WebUI's Notes), which is the store for world-building material;
- save and recall short memories about you, and search any documents you add under Knowledge.

## Everyday use

```bash
lchat start            # model server, Open WebUI and SearXNG; default preset is fast
lchat stop             # stop all three, freeing the GPU and about 1.2 GB of RAM
lchat switch big       # change model (fast, stock, big, wild)
lchat status           # what is running, VRAM in use, GPU temperature
lchat logs             # follow the model server's log
lchat open             # open the chat page in the browser
```

`lchat` is the script in this folder; link it onto your PATH once with `ln -s "$PWD/lchat" ~/.local/bin/lchat`. After `lchat stop` the containers stay stopped across reboots until the next `lchat start`.

## Start by hand

```bash
./run-server.sh fast          # the model; leave it running in a terminal (presets: fast, stock, big, wild)
docker compose up -d          # Open WebUI on http://127.0.0.1:3000 and SearXNG on 127.0.0.1:8888
./register-models.py          # once: turns web search on by default and trims the tool list
```

Open http://127.0.0.1:3000 (no login). To switch model, stop `run-server.sh` and start it with another preset, then pick that name in the model menu.

| Preset | Model | Speed | Use |
| --- | --- | --- | --- |
| `fast` | Qwen3.5-9B, abliterated (Heretic) build, fully on GPU, 32K context | about 64 tokens/s | default |
| `stock` | Qwen3.5-9B as released, fully on GPU, 32K context | 55–65 tokens/s | comparison with the default |
| `big` | Qwen3.6-35B-A3B, expert weights in RAM, 32K context | about 28 tokens/s; reads prompts at about 100 tokens/s | slower, larger model; needs about 17 GB of free RAM |
| `wild` | Gemma 4 E4B, abliterated, 32K context | 75–84 tokens/s | low-refusal experiments |

Measurements are in `../experiments/01-model-bakeoff/`.

The default is an abliterated build: its refusal behaviour has been removed as a whole, not only for speech and fiction. No published method removes one kind of refusal and keeps another. Its refusal rate has not been measured here.

After several minutes of continuous generation the GPU reaches about 85 °C and throttles; speed then drops to 19–31 tokens/s until it cools.

## First run

`docker-compose.yml` reads two secrets from a git-ignored `.env` file in this folder:

```bash
printf 'WEBUI_SECRET_KEY=%s\nSEARXNG_SECRET=%s\n' "$(openssl rand -hex 32)" "$(openssl rand -hex 32)" > .env
chmod 600 .env
```

## Why it is configured this way

- **Host networking for Open WebUI.** It lets the container reach `llama-server` on 127.0.0.1 without exposing the model server to other machines.
- **Settings live in `docker-compose.yml`.** `ENABLE_PERSISTENT_CONFIG=False` makes the compose file win over anything changed in the admin pages.
- **Title, tag and follow-up generation are off.** Each one sends an extra request after every reply and evicts the model's prompt cache.
- **Only five groups of built-in tools are offered** (notes, web search, memory, knowledge, time). With all of Open WebUI's groups on, the 9B model picked the wrong tool (it searched "artifacts" and asked for confirmation instead of searching the web). The tool definitions and system text cost about 3.9K tokens per chat.
- **`register-models.py` is needed for web search to start enabled.** The chat page ignores the global default for models that have no saved record, and reads the per-user setting "web search: always". The script sets both through Open WebUI's API.
- **Fetched pages are cut at 12,000 characters** (`WEB_FETCH_MAX_CONTENT_LENGTH`) to protect the 32K context.

## Checked

In a headless browser against the real page, with the `fast` preset: the model created a note, answered from that note in a new chat, and answered a web question with a cited source.

## Caution

The model reads web pages and can write notes. A page can contain text that tries to steer the model, so treat notes written during a web-browsing chat as untrusted until you have read them.
