#!/usr/bin/env bash
set -euo pipefail

docker run --rm \
  -p 8080:8080 \
  -v "$(pwd)/prism.db:/app/prism.db" \
  -v "$(pwd)/app/static/uploads:/app/app/static/uploads" \
  --name prism-run \
  prism-app:latest
