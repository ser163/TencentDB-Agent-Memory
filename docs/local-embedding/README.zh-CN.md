# memory-tencentdb 本地 Embedding（embeddinggemma-300m）

> 分支：`local-embedding`（基于 `v1.0.1`）

## 作用

memory-tencentdb Gateway 的召回默认走 **hybrid**（关键字 + 向量）。没有 embedding 服务时
`POST /recall` 会报 `code 10001`（`Recall strategy "hybrid" requires EmbeddingService`），
导致 Hermes/Maka 拿不到记忆注入，向量语义检索也不可用。

本分支启用**完全离线的本地 embedding**：`embeddinggemma-300m`（Q8_0，约 313MB）
跑在 `node-llama-cpp` 上，**不需要任何云 API key**。启用后：

- `POST /recall`（hybrid）恢复可用 → 对话预取记忆注入生效；
- `POST /capture` 会把新对话编码进 768 维向量库；
- Hermes（其 provider）与 Maka（经 MCP 桥）共享同一份 L0–L3 记忆，且具备语义检索。

## 改动内容（3 个文件，15+/11-）

| 文件 | 改动 |
|---|---|
| `src/config.ts` | 放行 `embedding.provider: "local"`（上游把它硬编码禁用并写 `configError`）；local 时维度默认 `768`。 |
| `src/core/store/store-pool.ts` | 对 `provider: "local"` 创建 `LocalEmbeddingService`（modelPath/modelCacheDir）并调用 `startWarmup()`；维度用 `768`。 |
| `src/core/store/factory.ts` | 在 `createStoreBundle` 路径（Gateway 核心实际使用）做同样的接线。 |

## 如何部署

前置：Node >= 22.16；国内网络需要可达的 HTTP/SOCKS 代理（下载 HF/GitHub 用）。

```bash
# 1) 拉取代码（PLUGIN 指向你的 Hermes 插件目录）
git clone https://github.com/ser163/TencentDB-Agent-Memory.git
cd TencentDB-Agent-Memory
git checkout local-embedding

# 2) 一键：打补丁 + 装 node-llama-cpp + 下模型 + 写配置 + 重启
bash scripts/apply-all.sh          # scripts/ 已随分支提供
```

手动步骤（与脚本等价）：

```bash
# a) 安装 node-llama-cpp（npm 11 拦安装脚本 → 绕过 + 手动 postinstall）
npm install node-llama-cpp@3.20.0 --ignore-scripts --no-audit --no-fund --force
cd node_modules/node-llama-cpp && node ./dist/cli/cli.js postinstall

# b) 下载 GGUF（约 313MB，走代理）——node-llama-cpp 自带下载器不认 HTTP_PROXY，用 curl：
curl -x socks5h://127.0.0.1:26797 -o ~/maka-embedding-setup/models/embeddinggemma-300m-qat-Q8_0.gguf \
  https://huggingface.co/ggml-org/embeddinggemma-300m-qat-q8_0-GGUF/resolve/main/embeddinggemma-300m-qat-Q8_0.gguf

# c) 写 Gateway 配置（注意：必须放在 "memory.embedding" 下）
cat > ~/.memory-tencentdb/memory-tdai/tdai-gateway.json <<JSON
{
  "memory": { "embedding": {
    "enabled": true,
    "provider": "local",
    "model": "/Users/<你>/maka-embedding-setup/models/embeddinggemma-300m-qat-Q8_0.gguf",
    "modelCacheDir": "/Users/<你>/maka-embedding-setup/models"
  } }
}
JSON

# d) 重启 Gateway —— 杀掉 :8420 监听者，让 Hermes 的 watchdog 用 GATEWAY_CMD
#    （补丁后的这份源码）自动拉起，进程归属 Hermes（无 PID 冲突）。
kill -9 $(lsof -t -iTCP:8420 -sTCP:LISTEN)   # watchdog 约 15s 内自动重启
```

## 验证

```bash
curl -s http://127.0.0.1:8420/health          # stores.embeddingService: true
curl -s -X POST http://127.0.0.1:8420/recall \
  -H 'Content-Type: application/json' \
  -d '{"query":"用户开发环境","session_key":"t"}'   # code:0 strategy:hybrid
```

## 共享给 Maka（可选）

`maka-mcp/server.mjs` 是一个小型 MCP 服务器，把 Gateway HTTP API 封装成 5 个 MCP 工具
（`memory_search`、`conversation_search`、`memory_capture`、`memory_recall`、`memory_health`）。
在 Maka 工作区 `mcp.json` 注册（见 `maka-mcp/mcp.json.example`）后重启 Maka 即可。

## 注意与踩坑

- **npm 11 allow-scripts**：直接 `npm install node-llama-cpp` 会静默回滚；
  必须 `--ignore-scripts` 装包后手动跑 postinstall。
- **代理**：node-llama-cpp 下载器不认 `HTTP_PROXY`，模型用 `curl -x` 预下载；
  运行时模型是本地文件、不再联网。
- **Gateway 归属**：不要用手动进程长期占住 8420；必须由 Hermes watchdog 拉起，
  否则它会反复"复活"（EADDRINUSE + 刷日志）。
- **旧记忆无向量**（embedding 前捕获）：关键字检索仍可用，新对话自动补向量。
- **补丁存活**：插件被重装/升级会丢补丁 —— 重跑 `bash scripts/apply-all.sh`。
