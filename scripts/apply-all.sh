#!/usr/bin/env bash
# 一键：打补丁 + 装 node-llama-cpp + 下模型 + 写配置 + 重启 gateway + 装 Maka MCP
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "== 1/5 打补丁 =="
python3 "$DIR/scripts/apply-patches.py"

echo "== 2/5 安装 node-llama-cpp =="
bash "$DIR/scripts/01-install-node-llama-cpp.sh"

echo "== 3/5 下载模型 =="
bash "$DIR/scripts/02-download-model.sh"

echo "== 4/5 写 Gateway 配置 =="
bash "$DIR/scripts/03-configure-gateway.sh"

echo "== 5/5 重启 Gateway（Hermes watchdog 接管）=="
bash "$DIR/scripts/04-restart-gateway.sh"

echo ""
echo "✅ 完成。最后一步：把 maka-mcp/mcp.json.example 配置到 Maka 工作区 mcp.json 并重启 Maka。"
