#!/usr/bin/env bash
set -eu

python -m uvicorn app.main:app --app-dir /app/backend --host 127.0.0.1 --port 8001 &
backend_pid=$!
frontend_pid=

stop_servers() {
    local -a pids=("$backend_pid")
    if [[ -n "$frontend_pid" ]]; then
        pids+=("$frontend_pid")
    fi
    kill "${pids[@]}" 2>/dev/null || true
    wait "${pids[@]}" 2>/dev/null || true
}

trap stop_servers EXIT
trap 'exit 0' TERM INT

# Uvicorn opens its socket only after the dataset has been preloaded.
until ( : >/dev/tcp/127.0.0.1/8001 ) 2>/dev/null; do
    if ! kill -0 "$backend_pid" 2>/dev/null; then
        wait "$backend_pid"
        exit 1
    fi
    sleep 0.25
done

HOSTNAME=0.0.0.0 node /app/frontend/server.js &
frontend_pid=$!
wait -n "$backend_pid" "$frontend_pid"
