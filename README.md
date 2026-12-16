# Todo Service — итоговый проект по DevOps

[![CI](https://github.com/coolname01/Devops-final/actions/workflows/ci.yml/badge.svg)](https://github.com/coolname01/Devops-final/actions/workflows/ci.yml)
[![Release](https://github.com/coolname01/Devops-final/actions/workflows/release.yml/badge.svg)](https://github.com/coolname01/Devops-final/actions/workflows/release.yml)

Простой REST-сервис задач (todo) на **Python 3.12 + FastAPI**. Данные хранятся в памяти, БД нет.
Вокруг сервиса построен DevOps-процесс: Git-ветки и PR → GitHub Actions (Ruff + pytest + Docker) →
версионированный образ в GHCR → Docker Compose (app + Prometheus + Grafana) → нагрузочный тест JMeter.

Отчёт о выполнении требований: [REPORT.md](REPORT.md).

## Содержание

- [Эндпоинты](#эндпоинты)
- [Конфигурация](#конфигурация)
- [Локальный запуск](#локальный-запуск)
- [Запуск в Docker Compose](#запуск-в-docker-compose)
- [Примеры curl](#примеры-curl)
- [Тесты и линтер](#тесты-и-линтер)
- [CI/CD](#cicd)
- [Образ в GHCR: docker pull и запуск](#образ-в-ghcr-docker-pull-и-запуск)
- [Мониторинг](#мониторинг)
- [Нагрузочное тестирование](#нагрузочное-тестирование)
- [Структура репозитория](#структура-репозитория)

## Эндпоинты

| Метод | Путь       | Описание                                                   |
|-------|------------|------------------------------------------------------------|
| GET   | `/health`  | Проверка работоспособности, возвращает `{"status":"ok"}`  |
| GET   | `/items`   | Список задач, параметры `limit` (1–1000, по умолчанию 100) и `offset` |
| POST  | `/items`   | Создать задачу: `{"title": "...", "done": false}` → `201` |
| GET   | `/metrics` | Метрики в формате Prometheus                              |
| GET   | `/version` | Версия приложения (из `APP_VERSION`)                      |

Метрики приложения:

- `http_requests_total{method,path,status}` — счётчик запросов;
- `http_request_duration_seconds{method,path}` — гистограмма времени ответа;
- `http_errors_total{method,path,status}` — счётчик ответов со статусом ≥ 400;
- `todo_items` — количество задач в памяти, `app_info{version}` — версия.

В метке `path` используется шаблон маршрута (а для неизвестных путей — `unmatched`), чтобы число временных рядов не росло бесконтрольно.

## Конфигурация

Вся конфигурация задаётся только переменными окружения (секретов в репозитории нет):

| Переменная               | По умолчанию | Назначение                       |
|--------------------------|--------------|----------------------------------|
| `APP_HOST`               | `0.0.0.0`    | Адрес, на котором слушает сервис |
| `APP_PORT`               | `8000`       | Порт сервиса                     |
| `APP_VERSION`            | `0.0.0-dev`  | Версия, видна в `/version` и метрике `app_info` |
| `LOG_LEVEL`              | `INFO`       | Уровень логирования              |
| `GRAFANA_ADMIN_USER`     | `admin`      | Логин Grafana (только compose)   |
| `GRAFANA_ADMIN_PASSWORD` | `admin`      | Пароль Grafana (только compose)  |

Пример лежит в [.env.example](.env.example). Скопируйте его в `.env`, и Docker Compose подхватит значения автоматически (`.env` в `.gitignore`).

## Локальный запуск

Нужен Python 3.12.

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .\.venv\Scripts\Activate.ps1

pip install -r requirements-dev.txt
python -m app.main               # или: uvicorn app.main:app --port 8000
```

Сервис будет доступен на http://localhost:8000, Swagger UI — на http://localhost:8000/docs.

## Запуск в Docker Compose

Нужны Docker и Docker Compose v2.

```bash
cp .env.example .env             # необязательно, есть значения по умолчанию
docker compose up -d --build
docker compose ps                # у app должен быть статус (healthy)
```

| Сервис     | URL                    | Примечание                                  |
|------------|------------------------|---------------------------------------------|
| app        | http://localhost:8000  | REST API                                    |
| prometheus | http://localhost:9090  | Status → Targets: `todo-app` в состоянии UP |
| grafana    | http://localhost:3000  | admin/admin (или из `.env`), дашборд «Todo Service» |

Остановка: `docker compose down` (с удалением данных Prometheus и Grafana: `docker compose down -v`).

Конфиги Prometheus и Grafana встраиваются в образы (`prometheus/Dockerfile`, `grafana/Dockerfile`), а не монтируются томами. Так стек одинаково запускается на любой машине, в том числе когда Docker Desktop не может смонтировать каталог проекта. После правки конфигов выполните `docker compose up -d --build`.

## Примеры curl

```bash
# Проверка работоспособности
curl -s http://localhost:8000/health
# {"status":"ok"}

# Создание задачи
curl -s -X POST http://localhost:8000/items \
     -H "Content-Type: application/json" \
     -d '{"title":"Написать отчёт"}'
# {"title":"Написать отчёт","done":false,"id":1}

# Список задач (с пагинацией)
curl -s "http://localhost:8000/items?limit=10&offset=0"
# [{"title":"Написать отчёт","done":false,"id":1}]

# Ошибочный запрос: пустой title → 422 Unprocessable Entity
curl -s -i -X POST http://localhost:8000/items -H "Content-Type: application/json" -d '{}'
# HTTP/1.1 422 Unprocessable Entity ... {"detail":[{"type":"missing","loc":["body","title"],...}]}

# Метрики Prometheus
curl -s http://localhost:8000/metrics | grep -E "^http_(requests|errors)_total"
# http_requests_total{method="GET",path="/health",status="200"} 1.0
# http_requests_total{method="POST",path="/items",status="201"} 1.0
# http_errors_total{method="POST",path="/items",status="422"} 1.0

# Версия
curl -s http://localhost:8000/version
# {"version":"1.0.0"}
```

В Windows PowerShell используйте `curl.exe`, а кавычки в JSON экранируйте так: `-d '{\"title\":\"demo\"}'`.

## Тесты и линтер

```bash
pytest                                   # 10 тестов
pytest --cov=app --cov-report=term       # с покрытием
ruff check .                             # статический анализ
ruff format --check .                    # проверка форматирования
ruff check . --fix && ruff format .      # автоисправление
```

Настройки Ruff и pytest лежат в [pyproject.toml](pyproject.toml).

## CI/CD

| Workflow | Когда запускается | Что делает |
|----------|-------------------|------------|
| [ci.yml](.github/workflows/ci.yml) | push в любую ветку, pull_request в `main`/`dev` | Ruff (lint + format, аннотации в PR) → pytest (JUnit + coverage) → сборка Docker-образа и smoke-тест (`/health`, `/items`, `/metrics`, HEALTHCHECK). Артефакты: `ruff-report`, `test-reports` |
| [release.yml](.github/workflows/release.yml) | push тега `v*.*.*` | Ruff + pytest → сборка и публикация образа в `ghcr.io/coolname01/devops-final` с тегами `v1.0.0`, `1.0.0`, `1.0`, `latest`, `sha-<short>` → `docker pull` и smoke-тест опубликованного образа |

Ветки: `main` (релизы), `dev` (разработка), `demo/*` (демонстрация падения CI). Изменения попадают в `main` через Pull Request.

### Выпуск версии

Используется SemVer: `vMAJOR.MINOR.PATCH`.

```bash
git switch main && git pull
git tag -a v1.0.0 -m "Release 1.0.0"
git push origin v1.0.0
```

Образ связан с исходным кодом через тег `sha-<short>` и OCI-метки `org.opencontainers.image.version` и `org.opencontainers.image.revision`.

## Образ в GHCR: docker pull и запуск

```bash
docker pull ghcr.io/coolname01/devops-final:v1.0.0
docker pull ghcr.io/coolname01/devops-final:latest

docker run -d --name todo -p 8000:8000 -e APP_VERSION=1.0.0 ghcr.io/coolname01/devops-final:v1.0.0
curl -s http://localhost:8000/health
docker inspect --format '{{.State.Health.Status}}' todo    # healthy
```

Запустить весь стек с опубликованным образом вместо локальной сборки:

```bash
APP_IMAGE=ghcr.io/coolname01/devops-final:v1.0.0 docker compose up -d --no-build
```

## Мониторинг

- [prometheus/prometheus.yml](prometheus/prometheus.yml): job `todo-app` снимает `app:8000/metrics` каждые 5 секунд.
- [grafana/provisioning/datasources](grafana/provisioning/datasources): datasource Prometheus (uid `prometheus`).
- [grafana/provisioning/dashboards](grafana/provisioning/dashboards) и [grafana/dashboards/todo-service.json](grafana/dashboards/todo-service.json): дашборд «Todo Service» загружается автоматически, без ручных действий в UI.

Панели дашборда: Up, RPS, p95 времени ответа, доля ошибок, RPS по эндпоинтам, p50/p95/p99, ошибки 4xx/5xx по эндпоинтам, Up и число задач в памяти.

Проверка:

```bash
curl -s http://localhost:9090/api/v1/targets | grep '"health":"up"'
curl -s 'http://localhost:9090/api/v1/query?query=sum(rate(http_requests_total[1m]))'
# Grafana: http://localhost:3000/d/todo-service/todo-service
```

## Нагрузочное тестирование

Сценарий: [loadtest/loadtest.jmx](loadtest/loadtest.jmx). 50 потоков, ramp-up 10 секунд, длительность 120 секунд. Каждый поток в цикле выполняет `GET /health` → `GET /items?limit=50` → `POST /items` с паузой 50–150 мс. Ответы проверяются assertions по коду и телу.

С установленным JMeter (стек должен быть запущен):

```bash
jmeter -n -t loadtest/loadtest.jmx -l loadtest/results/results.jtl -e -o loadtest/results/report
# параметры можно переопределить: -Jhost=localhost -Jport=8000 -Jthreads=50 -Jrampup=10 -Jduration=120
```

Без локального JMeter, через Docker-образ `alpine/jmeter:5.6.3` в сети compose:

```bash
./loadtest/run-docker.sh            # Linux/macOS/Git Bash
.\loadtest\run-docker.ps1           # Windows PowerShell
```

HTML-отчёт: `loadtest/results/report/index.html`. Итоги и анализ приведены в [REPORT.md](REPORT.md#10-нагрузочное-тестирование).

## Структура репозитория

```
.
├── app/                     # приложение FastAPI (main.py)
├── tests/                   # pytest
├── .github/workflows/       # ci.yml, release.yml
├── grafana/                 # Dockerfile, provisioning/, dashboards/
├── prometheus/              # Dockerfile, prometheus.yml
├── loadtest/                # loadtest.jmx, run-docker.*, results/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt, requirements-dev.txt
├── pyproject.toml           # настройки Ruff и pytest
├── .env.example, .gitignore, .gitattributes, .dockerignore
├── README.md
└── REPORT.md
```
