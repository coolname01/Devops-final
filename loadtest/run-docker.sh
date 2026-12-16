#!/usr/bin/env bash
# Запуск JMeter в Docker внутри сети docker compose (сервис доступен как app:8000).
# Файлы передаются через docker cp, поэтому bind-mount не нужен.
set -euo pipefail

cd "$(dirname "$0")/.."
NETWORK="${NETWORK:-todo-devops_default}"
IMAGE="${JMETER_IMAGE:-alpine/jmeter:5.6.3}"

rm -rf loadtest/results/report loadtest/results/results.jtl
docker rm -f jm >/dev/null 2>&1 || true
docker create --name jm --network "$NETWORK" -w / --entrypoint jmeter "$IMAGE" \
  -n -t loadtest/loadtest.jmx -l loadtest/results/results.jtl -e -o loadtest/results/report \
  -Jhost=app -Jport=8000 "$@" >/dev/null
docker cp loadtest jm:/loadtest
docker start -a jm
docker cp jm:/loadtest/results/. loadtest/results/
docker rm jm >/dev/null
echo "HTML report: loadtest/results/report/index.html"
