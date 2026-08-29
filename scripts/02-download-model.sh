#!/usr/bin/env bash
# 下载 embeddinggemma-300m Q8_0 GGUF（约 313MB）到本地模型目录。
set -euo pipefail
MODEL_DIR="${1:-$HOME/maka-embedding-setup/models}"
PROXY="${PROXY:-socks5h://127.0.0.1:26797}"
URL="https://huggingface.co/ggml-org/embeddinggemma-300m-qat-q8_0-GGUF/resolve/main/embeddinggemma-300m-qat-Q8_0.gguf"

mkdir -p "$MODEL_DIR"
echo "下载 $URL -> $MODEL_DIR/embeddinggemma-300m-qat-Q8_0.gguf (走代理 $PROXY)"
curl -sSL -x "$PROXY" -o "$MODEL_DIR/embeddinggemma-300m-qat-Q8_0.gguf" "$URL"
ls -la "$MODEL_DIR/embeddinggemma-300m-qat-Q8_0.gguf"
echo "✅ 模型就绪"
