#!/usr/bin/env bash
# 写入 tdai-gateway.json：memory.embedding -> provider=local（指向本地 GGUF）
set -euo pipefail
DATA_DIR="${1:-$HOME/.memory-tencentdb/memory-tdai}"
MODEL_PATH="${MODEL_PATH:-$HOME/maka-embedding-setup/models/embeddinggemma-300m-qat-Q8_0.gguf}"
MODEL_CACHE="${MODEL_CACHE:-$(dirname "$MODEL_PATH")}"

mkdir -p "$DATA_DIR"
cat > "$DATA_DIR/tdai-gateway.json" <<JSON
{
  "memory": {
    "embedding": {
      "enabled": true,
      "provider": "local",
      "model": "$MODEL_PATH",
      "modelCacheDir": "$MODEL_CACHE"
    }
  }
}
JSON
echo "✅ 已写入 $DATA_DIR/tdai-gateway.json"
JSON
