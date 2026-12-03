#!/usr/bin/env bash
set -eu

python -m uvicorn app.main:app --app-dir /app/backend --host 127.0.0.1 --port 8001 &
backend_pid=$!
HOSTNAME=0.0.0.0 node /app/frontend/server.js &
frontend_pid=$!

stop_servers() {
    kill "$backend_pid" "$frontend_pid" 2>/dev/null || true
    wait "$backend_pid" "$frontend_pid" 2>/dev/null || true
}

trap stop_servers EXIT
trap 'exit 0' TERM INT
wait -n "$backend_pid" "$frontend_pid"
