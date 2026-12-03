FROM node:24-bookworm-slim AS frontend-build
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ENV NEXT_TELEMETRY_DISABLED=1 \
    NEXT_PUBLIC_API_BASE_URL=/ \
    MULE_INTERNAL_API_URL=http://127.0.0.1:8001
RUN npm run build

FROM python:3.11-slim-bookworm AS backend-base
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    NEXT_TELEMETRY_DISABLED=1 \
    OPENBLAS_NUM_THREADS=1 \
    OMP_NUM_THREADS=1 \
    MALLOC_ARENA_MAX=2 \
    MULE_PRELOAD_DATASET=1 \
    MULE_DATA_DIR=/app/data \
    PORT=10000
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./backend/app

FROM backend-base AS model-build
WORKDIR /app/backend
COPY backend/scripts/train_model.py ./scripts/train_model.py
RUN python -m scripts.train_model --out /app/model --bundle-only

FROM backend-base
COPY --from=model-build /app/model ./backend/models/current
COPY --from=frontend-build /usr/local/bin/node /usr/local/bin/node
COPY --from=frontend-build --chown=10001:10001 /build/.next/standalone ./frontend
COPY --from=frontend-build --chown=10001:10001 /build/.next/static ./frontend/.next/static
RUN install -d -o 10001 -g 10001 /app/data
COPY --chown=10001:10001 data/amlsim_10k ./data/amlsim_10k
COPY --chown=10001:10001 data/synthetic/demo ./data/synthetic/demo
COPY scripts/start-web.sh ./start-web.sh
USER 10001:10001
EXPOSE 10000
CMD ["bash", "/app/start-web.sh"]
