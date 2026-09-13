#!/usr/bin/env sh
set -eu

: "${RUNTIME_FLAG:?RUNTIME_FLAG must be set before resetting the instance.}"

docker compose down --volumes --remove-orphans
docker compose up --build -d --wait
