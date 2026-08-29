#!/usr/bin/env bash
# 安装 node-llama-cpp（本地 embedding 运行时）到 memory-tencentdb 插件。
# npm 11 默认拦截安装脚本（allow-scripts 策略），用 --ignore-scripts 装包，
# 再手动跑 postinstall 下载/链接 mac-arm64 原生二进制。
set -euo pipefail
PLUGIN="${1:-$HOME/.memory-tencentdb/tdai-memory-openclaw-plugin}"
PROXY="${PROXY:-http://127.0.0.1:7890}"   # 改成你的代理，或 export 后留空

cd "$PLUGIN"
export HTTP_PROXY="$PROXY" HTTPS_PROXY="$PROXY" ALL_PROXY="$PROXY"

# 1) 从 peerDependencies 里移除 node-llama-cpp，避免与 dependencies 冲突
python3 - <<'PY'
import json
p = json.load(open("package.json"))
p.get("peerDependencies", {}).pop("node-llama-cpp", None)
json.dump(p, open("package.json", "w"), indent=2, ensure_ascii=False)
print("removed node-llama-cpp from peerDependencies")
PY

# 2) 装包（跳过脚本），版本 3.20.0
npm install node-llama-cpp@3.20.0 --ignore-scripts --no-audit --no-fund --force

# 3) 手动跑 postinstall（下载/链接 @node-llama-cpp/mac-arm64-metal 二进制）
cd node_modules/node-llama-cpp
node ./dist/cli/cli.js postinstall || echo "postinstall 有警告属正常（Metal 在无 GPU 会话下会禁用）"

echo "✅ node-llama-cpp installed. 检查:"
ls node_modules/@node-llama-cpp/mac-arm64-metal/bins/mac-arm64-metal/llama-addon.node 2>/dev/null \
  && echo "  原生二进制 OK" || echo "  ⚠️ 二进制缺失，检查代理/网络"
