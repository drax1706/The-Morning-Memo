$ErrorActionPreference = "Stop"

if (-not $env:RUNTIME_FLAG) {
    throw "RUNTIME_FLAG must be set before resetting the instance."
}

docker compose down --volumes --remove-orphans
docker compose up --build -d --wait
