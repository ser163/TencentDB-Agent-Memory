#!/usr/bin/env bash
# 重启 memory Gateway（让 Hermes 的 watchdog 接管，避免 PID 冲突）
# 用法: kill 掉当前 8420 监听者，Hermes provider 的 watchdog 会自动用
#       GATEWAY_CMD（补丁后的源码）重新拉起。
set -euo pipefail
PID=$(lsof -t -iTCP:8420 -sTCP:LISTEN 2>/dev/null | head -1 || true)
if [ -n "$PID" ]; then
  echo "kill 8420 监听者 pid=$PID（Hermes watchdog 将在 ~15s 内自动重启）"
  kill -9 "$PID"
fi
echo "等待 watchdog 拉起（最多 60s）..."
for i in $(seq 1 12); do
  sleep 5
  NP=$(lsof -t -iTCP:8420 -sTCP:LISTEN 2>/dev/null | head -1 || true)
  if [ -n "$NP" ]; then echo "✅ 新 gateway pid=$NP"; break; fi
  echo "  [$((i*5))s] 未起来..."
done
sleep 8
curl -s http://127.0.0.1:8420/health | python3 -m json.tool 2>/dev/null || true
