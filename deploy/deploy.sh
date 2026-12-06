#!/usr/bin/env bash
set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
HTTP_PORT="${HTTP_PORT:-8000}"
IMAGES=("survey-collector-backend" "survey-collector-frontend")

retag_previous() {
  for img in "${IMAGES[@]}"; do
    if docker image inspect "${img}:latest" >/dev/null 2>&1; then
      docker tag "${img}:latest" "${img}:previous"
    fi
  done
}

restore_previous() {
  for img in "${IMAGES[@]}"; do
    if docker image inspect "${img}:previous" >/dev/null 2>&1; then
      docker tag "${img}:previous" "${img}:latest"
    fi
  done
}

cleanup_previous() {
  for img in "${IMAGES[@]}"; do
    docker rmi "${img}:previous" >/dev/null 2>&1 || true
  done
}

retag_previous

if ! docker compose -f "${COMPOSE_FILE}" build; then
  echo "deploy: build failed, restoring previous tags" >&2
  restore_previous
  exit 1
fi

docker compose -f "${COMPOSE_FILE}" up -d --remove-orphans

for _ in $(seq 1 45); do
  if curl -fsS "http://127.0.0.1:${HTTP_PORT}/" >/dev/null 2>&1 && \
     curl -fsS "http://127.0.0.1:${HTTP_PORT}/api/health" >/dev/null 2>&1; then
    cleanup_previous
    echo "deploy: healthy on port ${HTTP_PORT}"
    exit 0
  fi
  sleep 2
done

echo "deploy: health check failed, rolling back" >&2
docker compose -f "${COMPOSE_FILE}" logs --tail=50 >&2 || true
restore_previous
docker compose -f "${COMPOSE_FILE}" up -d --no-build
exit 1
