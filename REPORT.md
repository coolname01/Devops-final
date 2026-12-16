# Отчёт по итоговому проекту «Построение DevOps-процесса для REST-сервиса»

- **Репозиторий:** https://github.com/coolname01/Devops-final
- **Сервис:** Todo REST API (Python 3.12, FastAPI, uvicorn, prometheus_client), хранение в памяти.
- **Инструкция по запуску:** [README.md](README.md)

Легенда статусов: ✅ выполнено и проверено, ⏳ подготовлено, требуется ручное действие владельца репозитория (см. раздел [«Что сделать вручную»](#что-сделать-вручную)).

## Чек-лист обязательных требований

| № | Требование | Статус | Доказательство | Как проверить |
|---|------------|--------|----------------|---------------|
| 1 | Публичный Git-репозиторий с историей коммитов и веток | ✅ | [репозиторий](https://github.com/coolname01/Devops-final), [ветки](https://github.com/coolname01/Devops-final/branches), [коммиты dev](https://github.com/coolname01/Devops-final/commits/dev), [Pull Requests](https://github.com/coolname01/Devops-final/pulls?q=is%3Apr) | `git log --oneline --graph --all` |
| 2 | Нет секретов, есть `.gitignore` | ✅ | [.gitignore](.gitignore), [.env.example](.env.example), в CI только встроенный `GITHUB_TOKEN` | см. [п. 2](#2-отсутствие-секретов) |
| 3 | README.md с инструкцией запуска | ✅ | [README → Локальный запуск](README.md#локальный-запуск), [README → Docker Compose](README.md#запуск-в-docker-compose) | выполнить команды из README |
| 4 | HTTP-эндпоинты отвечают (`/health`, `/items`, `/metrics`) | ✅ | [README → Примеры curl](README.md#примеры-curl), [app/main.py](app/main.py) | `curl -s localhost:8000/health` |
| 5 | CI на push и PR | ✅ | [ci.yml](.github/workflows/ci.yml), [вкладка Actions](https://github.com/coolname01/Devops-final/actions) | зелёные прогоны на `dev` |
| 6 | CI падает при ошибке, работает статический анализ | ✅ | красный прогон pytest: [run 49784802942](https://github.com/coolname01/Devops-final/actions/runs/49784802942); красный прогон Ruff с аннотацией: [run 49785632328](https://github.com/coolname01/Devops-final/actions/runs/49785632328); [pyproject.toml](pyproject.toml) | см. [п. 6](#6-ci-падает-при-ошибке-и-статический-анализ) |
| 7 | Запуск через `docker compose up` | ✅ | [docker-compose.yml](docker-compose.yml), [Dockerfile](Dockerfile) | `docker compose up -d --build` |
| 8 | Образ в GHCR с тегами `v1.0.0` и `latest` | ⏳ | [release.yml](.github/workflows/release.yml), [пакеты](https://github.com/coolname01?tab=packages), [страница пакета](https://github.com/coolname01/Devops-final/pkgs/container/devops-final) | `docker pull ghcr.io/coolname01/devops-final:v1.0.0` |
| 9 | Prometheus и Grafana с дашбордом | ✅ | [prometheus.yml](prometheus/prometheus.yml), [provisioning](grafana/provisioning), [дашборд](grafana/dashboards/todo-service.json) | http://localhost:3000/d/todo-service/todo-service |
| 10 | Нагрузочный тест и результаты | ✅ | [loadtest.jmx](loadtest/loadtest.jmx), [HTML-отчёт](loadtest/results/report/index.html), [таблица](#10-нагрузочное-тестирование) | `jmeter -n -t loadtest/loadtest.jmx ...` |

Пункт 8 помечен ⏳: workflow публикации проверен линтером (actionlint), а образ с теми же тегами и метками собран и запущен локально. Сама публикация запускается push'ем тега `v1.0.0`, который делает владелец репозитория после merge `dev` → `main`. После этого статус меняется на ✅.

---

## Архитектура

```
                    ┌────────────────────── docker compose (сеть todo-devops_default) ──────────────────────┐
 curl / JMeter ───► │  app :8000  (FastAPI, uvicorn)  ── /metrics ◄── scrape 5s ──  prometheus :9090         │
                    │   /health /items /metrics /version                                 ▲                  │
                    │                                                                     │ PromQL           │
                    │                                                         grafana :3000 (datasource +    │
                    │                                                         дашборд через provisioning)    │
                    └────────────────────────────────────────────────────────────────────────────────────────┘

 git push ──► GitHub Actions ci.yml:      Ruff ─► pytest (+coverage) ─► docker build + smoke test ─► артефакты
 git tag v* ─► GitHub Actions release.yml: Ruff + pytest ─► build & push ghcr.io/coolname01/devops-final ─► pull + smoke
```

- **app**: middleware FastAPI считает `http_requests_total`, `http_request_duration_seconds` (гистограмма) и `http_errors_total`. В метке `path` хранится шаблон маршрута, поэтому кардинальность ограничена. Конфигурация задаётся только через переменные окружения: `APP_HOST`, `APP_PORT`, `APP_VERSION`, `LOG_LEVEL`.
- **Dockerfile**: базовый образ `python:3.12-slim`, зависимости ставятся отдельным слоем (`COPY requirements.txt` → `pip install` → `COPY app`), процесс работает от непривилегированного пользователя `app`. HEALTHCHECK обращается к `/health` через стандартную библиотеку Python, без curl. OCI-метки `version` и `revision` связывают образ с коммитом.
- **Prometheus и Grafana** собираются из официальных образов, в которые добавлены конфиги из репозитория (`prometheus/Dockerfile`, `grafana/Dockerfile`). Причина описана в разделе «Ограничения».

## Использованные инструменты

| Область | Инструмент |
|---------|------------|
| Язык и фреймворк | Python 3.12, FastAPI 0.115, uvicorn, pydantic v2 |
| Метрики | prometheus_client |
| Тесты | pytest, pytest-cov, httpx (TestClient) |
| Статический анализ | Ruff 0.8 (правила E, W, F, I, B, UP, S (bandit), SIM, N) и `ruff format` |
| CI/CD | GitHub Actions (`ci.yml`, `release.yml`), actionlint для локальной проверки workflow |
| Контейнеризация | Docker, Docker Compose v2, Buildx |
| Реестр | GitHub Container Registry (GHCR) |
| Мониторинг | Prometheus v3.1, Grafana 11.4 |
| Нагрузка | Apache JMeter 5.6.3 (Docker-образ `alpine/jmeter:5.6.3`) |

---

## Подробности по пунктам

### 1. Git-репозиторий

Ветки:

- `main` — стабильная ветка, изменения попадают в неё только через Pull Request из `dev`;
- `dev` — разработка, коммиты по Conventional Commits (`feat`, `fix`, `test`, `ci`, `build`, `docs`, `chore`);
- `demo/broken-test` — демонстрация падения CI на тестах;
- `demo/ruff-violation` — демонстрация падения CI на статическом анализе.

Проверка:

```bash
git clone https://github.com/coolname01/Devops-final.git && cd Devops-final
git log --oneline --graph --all
```

### 2. Отсутствие секретов

- [.gitignore](.gitignore) исключает `.env`, `.env.*` (кроме `.env.example`), `*.pem`, `*.key`, `.venv`, `__pycache__`, кэши и отчёты.
- [.env.example](.env.example) содержит только безопасные значения по умолчанию.
- Публикация в GHCR использует встроенный `secrets.GITHUB_TOKEN` с правами `packages: write`, поэтому собственных секретов не нужно.
- Пароль Grafana `admin/admin` — значение по умолчанию для локального стенда, он переопределяется через `GRAFANA_ADMIN_PASSWORD` в `.env`.

Проверка по истории коммитов:

```bash
git log -p --all | grep -iE "password=|token=|secret=|api[_-]?key|BEGIN .*PRIVATE KEY" \
  | grep -v "GRAFANA_ADMIN_PASSWORD" || echo "секретов не найдено"
# опционально: docker run --rm -v "$PWD:/repo" zricethezav/gitleaks:latest detect -s /repo
```

### 3–4. README и эндпоинты

Проверка после `docker compose up -d --build`:

```bash
curl -s http://localhost:8000/health                       # {"status":"ok"}
curl -s -X POST http://localhost:8000/items -H "Content-Type: application/json" -d '{"title":"demo"}'
curl -s http://localhost:8000/items                        # [{"title":"demo","done":false,"id":1}]
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:8000/items -H "Content-Type: application/json" -d '{}'   # 422
curl -s http://localhost:8000/metrics | grep http_requests_total
```

Результат проверки при выполнении проекта (локально, в Docker Compose):

```
{"status":"ok"}
{"title":"compose","done":false,"id":1}
[{"title":"compose","done":false,"id":1}]
invalid POST -> 422
http_requests_total{method="GET",path="/health",status="200"} 4.0
http_requests_total{method="POST",path="/items",status="201"} 1.0
http_errors_total{method="POST",path="/items",status="422"} 1.0
user in container: app
```

### 5. CI на push и PR

[ci.yml](.github/workflows/ci.yml) запускается на `push` в любую ветку и на `pull_request` в `main` и `dev`. Job'ы:

1. **Static analysis (Ruff)**: `pip install` + `pip check`, затем `ruff check --output-format=github` (аннотации в PR и в коде), `ruff format --check`, артефакт `ruff-report` (JSON).
2. **Tests (pytest)**: 10 тестов, JUnit XML и coverage XML сохраняются в артефакт `test-reports`.
3. **Docker build smoke test**: `docker compose config`, сборка образа, запуск контейнера, curl на `/health`, `/items`, `/metrics`, ожидание статуса HEALTHCHECK `healthy`.

Зелёные прогоны: [dev @ 0630940](https://github.com/coolname01/Devops-final/actions/runs/49787118169), [dev @ eb8a588](https://github.com/coolname01/Devops-final/actions/runs/49786389523) (все три job'а прошли).

### 6. CI падает при ошибке и статический анализ

| Сценарий | Красный прогон | Исправление (зелёный прогон) |
|----------|----------------|------------------------------|
| Ветка `demo/broken-test`: в `test_health` намеренно ожидается `{"status":"broken"}` (коммит `c148451`) | [run 49784802942](https://github.com/coolname01/Devops-final/actions/runs/49784802942): job «Tests (pytest)» упал, `AssertionError` | коммит `9e54469 fix(test): restore correct /health assertion` → [run 49785103582](https://github.com/coolname01/Devops-final/actions/runs/49785103582) |
| Ветка `demo/ruff-violation`: добавлен неиспользуемый `import sys` (коммит `c487503`) | [run 49785632328](https://github.com/coolname01/Devops-final/actions/runs/49785632328): job «Static analysis (Ruff)» упал с аннотацией `app/main.py:11 F401 'sys' imported but unused` | коммит `5eeb1ec fix(app): remove unused import flagged by Ruff F401` → [run 49785795577](https://github.com/coolname01/Devops-final/actions/runs/49785795577) |
| Реальная ошибка при настройке CI: `pytest` не находил пакет `app` (коммит `69390b4`) | [run 49784284356](https://github.com/coolname01/Devops-final/actions/runs/49784284356) | `dbc1d78 fix(test): add project root to pytest pythonpath` → [run 49784573233](https://github.com/coolname01/Devops-final/actions/runs/49784573233) |

Pull Requests `demo/broken-test → dev` и `demo/ruff-violation → dev` содержат красный и зелёный коммиты, статусы проверок видны в истории PR. Список PR: https://github.com/coolname01/Devops-final/pulls?q=is%3Apr

**Статический анализ (Ruff)**: конфигурация в [pyproject.toml](pyproject.toml), включены наборы правил `E, W, F, I, B, UP, S, SIM, N`. Текущий результат: `ruff check .` → `All checks passed!`, `ruff format --check .` → `3 files already formatted`.

Оставленные замечания (1 шт., подавлены осознанно):

- `S104 Possible binding to all interfaces` в `app/main.py`, функция `run()`, значение по умолчанию `APP_HOST=0.0.0.0`. Это необходимо внутри контейнера, иначе сервис будет недоступен извне. Адрес переопределяется переменной `APP_HOST`. Подавлено через `# noqa: S104` с комментарием. Проверить можно командой `ruff check . --ignore-noqa`, она покажет ровно это замечание.
- Для тестов отключено правило `S101` (использование `assert`): это стандартная практика pytest.

### 7. Docker Compose

```bash
docker compose up -d --build
docker compose ps
# todo-app          Up (healthy)   0.0.0.0:8000->8000/tcp
# todo-grafana      Up             0.0.0.0:3000->3000/tcp
# todo-prometheus   Up             0.0.0.0:9090->9090/tcp
```

- Prometheus стартует после того, как app получил статус `healthy` (`depends_on: condition: service_healthy`).
- Конфигурация передаётся через переменные окружения (`APP_VERSION`, `LOG_LEVEL`, `GRAFANA_ADMIN_*`, `PROMETHEUS_RETENTION`, `APP_IMAGE`), значения по умолчанию заданы в compose, а `.env` необязателен.
- Данные Prometheus и Grafana хранятся в именованных томах.

### 8. Версионирование и публикация в GHCR

- Используется SemVer через аннотированные git-теги `vX.Y.Z`.
- [release.yml](.github/workflows/release.yml) запускается на push тега `v*.*.*`. Он прогоняет Ruff и pytest, собирает образ через Buildx и пушит его в `ghcr.io/coolname01/devops-final` (имя приводится к нижнему регистру через `${GITHUB_REPOSITORY,,}`) с тегами:
  - `v1.0.0` и `1.0.0` (версия), `1.0` (minor);
  - `latest` (только для стабильных тегов без `-rc` и подобных суффиксов);
  - `sha-<7 символов>` (связь с коммитом).
- Права workflow: `contents: read`, `packages: write`, аутентификация через `GITHUB_TOKEN`.
- После публикации workflow делает `docker pull` опубликованного образа и smoke-тест `/health` и `/version`.

Локальная проверка той же сборки:

```
$ docker build --build-arg APP_VERSION=1.0.0 -t ghcr.io/coolname01/devops-final:v1.0.0 ...
ghcr.io/coolname01/devops-final:1.0.0        ae1985ca5654
ghcr.io/coolname01/devops-final:latest       ae1985ca5654
ghcr.io/coolname01/devops-final:sha-0630940  ae1985ca5654
ghcr.io/coolname01/devops-final:v1.0.0       ae1985ca5654
$ curl localhost:8090/version
{"version":"1.0.0"}
```

Проверка после публикации:

```bash
docker pull ghcr.io/coolname01/devops-final:v1.0.0
docker pull ghcr.io/coolname01/devops-final:latest
docker run -d --rm -p 8000:8000 ghcr.io/coolname01/devops-final:v1.0.0 && curl -s localhost:8000/version
```

### 9. Мониторинг

- [prometheus/prometheus.yml](prometheus/prometheus.yml): job `todo-app` с целью `app:8000`, `scrape_interval: 5s`.
- [grafana/provisioning/datasources/prometheus.yml](grafana/provisioning/datasources/prometheus.yml): datasource Prometheus создаётся автоматически.
- [grafana/provisioning/dashboards/dashboards.yml](grafana/provisioning/dashboards/dashboards.yml) и [grafana/dashboards/todo-service.json](grafana/dashboards/todo-service.json): дашборд «Todo Service» в папке «Todo Service» (8 панелей).

| Панель | PromQL |
|--------|--------|
| Up (доступность) | `up{job="todo-app"}` |
| RPS | `sum(rate(http_requests_total{job="todo-app"}[1m]))` |
| p95 времени ответа | `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{job="todo-app"}[1m])))` |
| Доля ошибок | `sum(rate(http_errors_total[1m])) / sum(rate(http_requests_total[1m]))` |
| RPS по эндпоинтам | `sum by (method, path) (rate(http_requests_total[1m]))` |
| p50 / p95 / p99 и p95 по эндпоинтам | `histogram_quantile(...)` |
| Ошибки 4xx/5xx по эндпоинтам и статусам | `sum by (path, status) (rate(http_errors_total[1m]))` |
| Up и количество задач | `up`, `todo_items` |

Проверено при выполнении проекта: Prometheus target `todo-app` в состоянии `up` с интервалом 5s, datasource Grafana отвечает «Successfully queried the Prometheus API», дашборд загружен (`provisioned: true`), все 14 запросов панелей возвращают данные.

### 10. Нагрузочное тестирование

**Сценарий** ([loadtest/loadtest.jmx](loadtest/loadtest.jmx)):

- Thread Group: 50 потоков, ramp-up 10 секунд, длительность 120 секунд (scheduler, бесконечный цикл);
- каждый поток выполняет `GET /health` → `GET /items?limit=50` → `POST /items` (JSON с уникальным title), затем пауза Uniform Random Timer 50–150 мс;
- assertions: `/health` возвращает `"status":"ok"`, `GET /items` возвращает 200, `POST /items` возвращает 201;
- параметры переопределяются через `-J`: `host`, `port`, `threads`, `rampup`, `duration`.

**Запуск**. JMeter на машине не установлен, поэтому использовался Docker-образ `alpine/jmeter:5.6.3`. JMeter запускался в сети compose (цель `app:8000`) с требуемой командой:

```bash
jmeter -n -t loadtest/loadtest.jmx -l loadtest/results/results.jtl -e -o loadtest/results/report -Jhost=app -Jport=8000
```

Скрипты-обёртки: [loadtest/run-docker.sh](loadtest/run-docker.sh) и [loadtest/run-docker.ps1](loadtest/run-docker.ps1).

**Окружение**: Windows 11, Docker Desktop (WSL2), все контейнеры на одной машине. Время теста: 2026-12-16 11:41:38–11:43:40 UTC.

**Результаты** (из [loadtest/results/report/statistics.json](loadtest/results/report/statistics.json), время в мс):

| Запрос | Кол-во | Среднее | Медиана | p90 | p95 | p99 | Макс | Ошибки, % | Throughput, req/s |
|--------|-------:|--------:|--------:|----:|----:|----:|-----:|----------:|------------------:|
| GET /health | 18 086 | 5.87 | 4 | 11 | 15 | 36 | 84 | 0.00 | 150.97 |
| GET /items | 18 066 | 6.15 | 4 | 11 | 15 | 37 | 87 | 0.00 | 150.99 |
| POST /items | 18 051 | 7.54 | 5 | 14 | 19 | 43 | 101 | 0.00 | 151.03 |
| **Итого** | **54 203** | **6.52** | **5** | **12** | **16** | **45** | **101** | **0.00** | **452.45** |

**Сопоставление с Prometheus** (окно 2 минуты на момент окончания теста):

| Показатель | JMeter | Prometheus / Grafana |
|------------|--------|----------------------|
| Запросов за тест | 54 203 | 53 821 (`increase(http_requests_total[2m])`) |
| Средний RPS | 452.45 | 448.5; пик по `rate[1m]` — 471 |
| p95 времени ответа | 16 мс | 18 мс (по бакетам гистограммы 5/10/25 мс, поэтому значение интерполировано) |
| Ошибки | 0 % | `http_errors_total` не вырос, доля ошибок 0 |
| Доступность | — | `min_over_time(up[2m]) = 1` |

Небольшая разница в количестве запросов объясняется тем, что окно `increase[2m]` не полностью совпадает с периодом теста. Время в JMeter включает сеть и клиент, а в Prometheus измеряется только обработка внутри приложения.

**Анализ**:

- При 50 одновременных пользователях сервис стабильно держит около 450 RPS без ошибок. Пропускная способность ограничена think time (50–150 мс) в сценарии, а не сервером.
- Медиана 4–5 мс, p95 15–19 мс, p99 до 45 мс. Самый медленный запрос — `POST /items`: валидация pydantic плюс блокировка хранилища.
- Хвосты p99 растут во время ramp-up и на плато; это видно на панели «Время ответа: p50 / p95 / p99». Скорее всего, причина в одном процессе uvicorn и GIL. Для масштабирования можно добавить воркеры (`--workers`) или реплики.
- Хранилище в памяти растёт неограниченно (за тест создано около 18 тысяч задач). Поэтому `GET /items` ограничен параметром `limit` (по умолчанию 100, максимум 1000), иначе время ответа росло бы линейно.

---

## Ограничения и известные проблемы

1. **Bind-mount с диска F: в Docker Desktop зависает** на машине, где выполнялся проект: `docker run -v F:\...` не стартует, а с диска C: всё работает. Поэтому конфиги Prometheus и Grafana встраиваются в образы через `build`, а JMeter получает файлы через `docker cp`. Побочный эффект: после правки `prometheus.yml` или дашборда нужен `docker compose up -d --build`.
2. **Данные хранятся в памяти** и теряются при перезапуске контейнера. Горизонтальное масштабирование без внешнего хранилища невозможно: у каждой реплики будет свой список.
3. **Один процесс uvicorn**, метрики prometheus_client работают в single-process режиме. Для нескольких воркеров нужен `PROMETHEUS_MULTIPROC_DIR`.
4. **Пароль Grafana по умолчанию `admin/admin`** и включён анонимный просмотр (роль Viewer). Это допустимо только для локального стенда, пароль меняется через `.env`.
5. **Нагрузочный тест** запускался на той же машине, где работает сервис, поэтому JMeter и приложение конкурируют за CPU. Абсолютные значения подходят для сравнения, но не для оценки продакшена.
6. Демонстрационные PR из веток `demo/*` открываются после того, как исправляющий коммит уже запушен. Красный статус виден на коммите в истории PR и по ссылкам на прогоны выше.

## Скриншоты, которые нужно сделать вручную

Сохраните в `docs/screenshots/` и закоммитьте:

1. `actions-green.png` — вкладка **Actions** с зелёными прогонами CI на `dev` и `main`.
2. `actions-red-pytest.png` — красный прогон [49784802942](https://github.com/coolname01/Devops-final/actions/runs/49784802942) с упавшим шагом «Run pytest».
3. `ruff-annotation.png` — аннотация Ruff `F401` в [run 49785632328](https://github.com/coolname01/Devops-final/actions/runs/49785632328) или во вкладке «Files changed» PR `demo/ruff-violation`.
4. `pr-broken-test.png` — PR `demo/broken-test → dev` с красным и зелёным статусом на коммитах.
5. `pr-dev-main-merged.png` — смёрженный PR `dev → main`.
6. `artifacts.png` — артефакты `test-reports` и `ruff-report` в зелёном прогоне.
7. `release-run.png` — успешный прогон Release для тега `v1.0.0`.
8. `ghcr-package.png` — страница пакета GHCR с тегами `v1.0.0`, `latest`, `sha-...`.
9. `docker-pull.png` — терминал с `docker pull ghcr.io/coolname01/devops-final:v1.0.0` и `docker images`.
10. `secrets-settings.png` — Settings → Secrets and variables → Actions (без значений; ожидается, что пользовательских секретов нет).
11. `compose-ps.png` — терминал с `docker compose ps` (app в статусе healthy) и `curl /health`.
12. `prometheus-targets.png` — http://localhost:9090/targets, `todo-app` в состоянии UP.
13. `grafana-dashboard.png` — дашборд «Todo Service» во время или сразу после нагрузочного теста.
14. `jmeter-report.png` — `loadtest/results/report/index.html` (Dashboard → Statistics).

## Что сделать вручную

См. одноимённый раздел в сообщении исполнителя или выполните шаги ниже.

```bash
# 1. PR demo/broken-test → dev и demo/ruff-violation → dev (демонстрация CI), затем merge или close
#    https://github.com/coolname01/Devops-final/compare/dev...demo/broken-test?expand=1
#    https://github.com/coolname01/Devops-final/compare/dev...demo/ruff-violation?expand=1
# 2. PR dev → main, дождаться зелёного CI, Merge
#    https://github.com/coolname01/Devops-final/compare/main...dev?expand=1
# 3. Релиз
git switch main && git pull
git tag -a v1.0.0 -m "Release 1.0.0"
git push origin v1.0.0
# 4. Сделать пакет публичным: Package settings → Change visibility → Public
# 5. Проверка
docker pull ghcr.io/coolname01/devops-final:v1.0.0
```
