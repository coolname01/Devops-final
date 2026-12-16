# Запуск JMeter в Docker внутри сети docker compose (сервис доступен как app:8000).
# Файлы передаются через docker cp, поэтому bind-mount не нужен.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$network = if ($env:NETWORK) { $env:NETWORK } else { "todo-devops_default" }
$image = if ($env:JMETER_IMAGE) { $env:JMETER_IMAGE } else { "alpine/jmeter:5.6.3" }

foreach ($p in @("loadtest/results/report", "loadtest/results/results.jtl")) {
    if (Test-Path $p) { Remove-Item -Recurse -Force $p }
}
docker rm -f jm 2>$null | Out-Null
docker create --name jm --network $network -w / --entrypoint jmeter $image `
    -n -t loadtest/loadtest.jmx -l loadtest/results/results.jtl -e -o loadtest/results/report `
    -Jhost=app -Jport=8000 @args | Out-Null
docker cp loadtest jm:/loadtest
docker start -a jm
docker cp jm:/loadtest/results/. loadtest/results/
docker rm jm | Out-Null
Write-Host "HTML report: loadtest/results/report/index.html"
