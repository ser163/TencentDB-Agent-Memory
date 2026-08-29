# Local Embedding for memory-tencentdb (embeddinggemma-300m)

> Branch: `local-embedding` (based on `v1.0.1`)

## Purpose

The memory-tencentdb Gateway defaults its recall to a **hybrid** strategy
(keyword + vector). Without an embedding service, `POST /recall` fails with
`code 10001` (`Recall strategy "hybrid" requires EmbeddingService`), so Hermes
and Maka receive no injected memory context and vector (semantic) search is
unavailable.

This branch enables **fully offline local embedding** via `embeddinggemma-300m`
(Q8_0, ~313 MB) on `node-llama-cpp`, with **no cloud API key required**. Once
enabled:

- `POST /recall` (hybrid) works again → memory context is injected into prompts.
- `POST /capture` embeds new conversations into the 768-dim vector store.
- Hermes (its provider) and Maka (via the MCP bridge) share the same L0–L3
  memory with semantic recall.

## Changes (3 files, 15+/11-)

| File | Change |
|---|---|
| `src/config.ts` | Allow `embedding.provider: "local"` (upstream hard-disables it via `configError`); default dimensions to `768` for local. |
| `src/core/store/store-pool.ts` | Create `LocalEmbeddingService` (modelPath / modelCacheDir) and call `startWarmup()` for `provider: "local"`; use dims `768`. |
| `src/core/store/factory.ts` | Same wiring on the `createStoreBundle` path (the path the Gateway core actually uses). |

## How to deploy

Prerequisites: Node >= 22.16; a reachable HTTP/SOCKS proxy (needed in CN to
reach HuggingFace/GitHub).

```bash
# 1) Get the code
git clone https://github.com/ser163/TencentDB-Agent-Memory.git
cd TencentDB-Agent-Memory
git checkout local-embedding

# 2) One-click: patches + node-llama-cpp + model download + config + restart
bash scripts/apply-all.sh
```

Manual steps (equivalent to the script):

```bash
# a) install node-llama-cpp (npm 11 blocks install scripts → bypass, then postinstall)
npm install node-llama-cpp@3.20.0 --ignore-scripts --no-audit --no-fund --force
cd node_modules/node-llama-cpp && node ./dist/cli/cli.js postinstall

# b) download the GGUF (~313 MB) via proxy — node-llama-cpp's own downloader
#    does NOT honor HTTP_PROXY, so use curl:
curl -x socks5h://127.0.0.1:26797 -o ~/maka-embedding-setup/models/embeddinggemma-300m-qat-Q8_0.gguf \
  https://huggingface.co/ggml-org/embeddinggemma-300m-qat-q8_0-GGUF/resolve/main/embeddinggemma-300m-qat-Q8_0.gguf

# c) write the gateway config (NOTE: must be under "memory.embedding")
cat > ~/.memory-tencentdb/memory-tdai/tdai-gateway.json <<JSON
{
  "memory": { "embedding": {
    "enabled": true,
    "provider": "local",
    "model": "/Users/<you>/maka-embedding-setup/models/embeddinggemma-300m-qat-Q8_0.gguf",
    "modelCacheDir": "/Users/<you>/maka-embedding-setup/models"
  } }
}
JSON

# d) restart the gateway — kill the :8420 listener and let Hermes' watchdog
#    respawn it via GATEWAY_CMD (this patched source), so the process stays
#    owned by Hermes (no PID conflicts).
kill -9 $(lsof -t -iTCP:8420 -sTCP:LISTEN)   # watchdog re-spawns in ~15s
```

## Verify

```bash
curl -s http://127.0.0.1:8420/health          # stores.embeddingService: true
curl -s -X POST http://127.0.0.1:8420/recall \
  -H 'Content-Type: application/json' \
  -d '{"query":"user dev environment","session_key":"t"}'   # code:0 strategy:hybrid
```

## Sharing with Maka (optional)

`maka-mcp/server.mjs` is a small MCP server that wraps the Gateway HTTP API
into 5 MCP tools (`memory_search`, `conversation_search`, `memory_capture`,
`memory_recall`, `memory_health`). Register it in Maka's workspace `mcp.json`
(see `maka-mcp/mcp.json.example`) and restart Maka.

## Notes & pitfalls

- **npm 11 allow-scripts**: plain `npm install node-llama-cpp` silently rolls
  back; use `--ignore-scripts`, then run the postinstall manually.
- **Proxy**: node-llama-cpp's downloader ignores `HTTP_PROXY`; pre-download the
  GGUF with `curl -x`. At runtime the model is a local file — no network.
- **Gateway ownership**: don't hold :8420 with a manual process; Hermes'
  watchdog must own it, otherwise it keeps trying to "resurrect"
  (EADDRINUSE + log spam).
- **Old memories have no vectors** (captured before embedding): keyword search
  still works; new captures get vectors automatically.
- **Patch survival**: reinstalling/upgrading the plugin wipes the patches —
  re-run `bash scripts/apply-all.sh`.
