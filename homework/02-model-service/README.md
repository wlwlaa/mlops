# ДЗ-2. Сервис описания изображений

SmolVLM-256M-Instruct генерирует подпись к изображению на английском. Один Docker-образ запускает HTTP-сервис на порту 8000 или gRPC-сервис на порту 50051.

HTTP принимает поле `image_base64` в JSON через `POST /predict`. gRPC принимает исходные байты в поле `image` через `course.Predictor/Predict`. Оба обработчика используют общий валидатор и модель. [Реализация сервиса](starter/service.py) · [Схема Protobuf](starter/proto/predict.proto)

| Параметр | Контракт |
|---|---|
| Изображение | JPEG или PNG, до 1 048 576 байт и 1 048 576 пикселей включительно |
| `max_new_tokens` | От 1 до 48. Если поле пропущено, модель использует 24. Явный ноль отклоняется |
| Успешный ответ | `caption`, `model_version`, `image_sha256` исходных байтов, уникальный `request_id` |
| Неверный вход | HTTP 422 или gRPC `INVALID_ARGUMENT` |

## 1. Подготовьте модель и запустите тесты

Из корня каталога задания перейдите в `starter/`. Для запуска нужен работающий Docker. При первом запуске будут загружены зависимости и веса модели. `run_tools.sh` создаёт сеть `hw2-network`, а `download_model.py` сверяет хеши файлов с манифестом.

```bash
cd starter
bash run_tools.sh python download_model.py
bash run_tools.sh pytest -q tests/test_given.py
bash run_tools.sh python -m grpc_tools.protoc -Iproto \
  --python_out=. --grpc_python_out=. proto/predict.proto
bash run_tools.sh pytest -q
```

Фактические итоговые строки базового и полного прогона pytest.

![alt text](image.png)

Starlette выдал предупреждение об устаревшем использовании `httpx` в `TestClient`.

Доп тесты навайбкожены в [test_image_contract.py](starter/tests/test_image_contract.py).

## 2. Запустите оба сервиса

Команды выполняются из `starter/`. Оба контейнера подключают `../assets` в `/models` только для чтения. Общий том `hw2-logs` хранит журнал между запусками контейнеров.

```bash
docker build -t hw2:model .
docker volume create hw2-logs

docker run -d --name hw2-http --network hw2-network -p 127.0.0.1:8000:8000 \
  --mount type=bind,source="$PWD/../assets",target=/models,readonly \
  --mount type=volume,source=hw2-logs,target=/logs \
  hw2:model http

docker run -d --name hw2-grpc --network hw2-network -p 127.0.0.1:50051:50051 \
  --mount type=bind,source="$PWD/../assets",target=/models,readonly \
  --mount type=volume,source=hw2-logs,target=/logs \
  hw2:model grpc
```

![alt text](image-1.png)

Дождитесь загрузки модели и проверьте готовность.

```bash
curl -fsS http://127.0.0.1:8000/health
docker logs hw2-grpc
```

HTTP возвращает `ready: true` и `model_version`. В журнале gRPC появляется строка `gRPC ready` с той же версией модели.

![alt text](image-2.png)


## 3. Проверьте результат

### Сравнение Python, HTTP и gRPC

`check.py` сравнивает подпись, версию модели и SHA-256 для четырёх запросов. Он также проверяет уникальность сетевых ID и отклонение неверных входов.

```bash
bash run_tools.sh python check.py \
  --http http://hw2-http:8000 --grpc hw2-grpc:50051 --report state/responses.json
```

Фактический вывод.

![alt text](image-3.png)

### Запись в каталог модели

```bash
docker exec hw2-http python -c \
  'from pathlib import Path; Path("/models/write-probe").write_text("x")'
```

Контейнер вернул ожидаемую ошибку.

![alt text](image-4.png)

### Общий журнал и сохранность после замены контейнеров

Выберите gRPC `request_id` из отчёта и найдите его в журнале, прочитанном из HTTP-контейнера. Выполните оба блока в одной оболочке, чтобы сохранить переменные `request_id` и `before`.

```bash
request_id=$(bash run_tools.sh python -c \
  'import json; from pathlib import Path; print(next(r["request_id"] for r in json.loads(Path("state/responses.json").read_text()) if r["protocol"] == "grpc"))')
before=$(docker exec hw2-http cat /logs/requests.jsonl | grep -F "$request_id")
printf '%s\n' "$before"
```

Строка журнала до удаления контейнеров.

```json
{"time": 1795734033.6863956, "protocol": "grpc", "max_new_tokens": 24, "caption": "In this image we can see two cats on the couch.", "model_version": "smolvlm-256m-7e3e67edbbed-caption-v1", "request_id": "acfac109d9a74cecb529b7fecd7fc7a8", "image_sha256": "03e3947df1ec190bbcc1f3cf47e56a5b60f9415be1ba072d1837d49380538b5c"}
```

Удалите оба контейнера и создайте HTTP-контейнер заново с тем же томом.

```bash
docker rm -f hw2-http hw2-grpc
docker run -d --name hw2-http --network hw2-network -p 127.0.0.1:8000:8000 \
  --mount type=bind,source="$PWD/../assets",target=/models,readonly \
  --mount type=volume,source=hw2-logs,target=/logs \
  hw2:model http
after=$(docker exec hw2-http cat /logs/requests.jsonl | grep -F "$request_id")
printf '%s\n' "$after"
test -n "$before" && test "$before" = "$after"
```

Строка журнала после запуска нового HTTP-контейнера. Совпадают `request_id` и вся запись.

```json
{"time": 1795734033.6863956, "protocol": "grpc", "max_new_tokens": 24, "caption": "In this image we can see two cats on the couch.", "model_version": "smolvlm-256m-7e3e67edbbed-caption-v1", "request_id": "acfac109d9a74cecb529b7fecd7fc7a8", "image_sha256": "03e3947df1ec190bbcc1f3cf47e56a5b60f9415be1ba072d1837d49380538b5c"}
```

Освободите имя контейнера. Том `hw2-logs` продолжит хранить журнал.

```bash
docker rm -f hw2-http
```

### Запуск с пустым каталогом модели

```bash
empty_dir=$(mktemp -d "$PWD/state/empty-model.XXXXXX")
docker run --rm --mount type=bind,source="$empty_dir",target=/models,readonly hw2:model http
rmdir "$empty_dir"
```

Сервис завершился с ожидаемой ошибкой.

![alt text](image-5.png)

## Использование ИИ и выводы

Положа руку на сердце, я с чистой уверенностью могу сказать, что с диким удовольствием и параллельным просмотром ютуба использовал codex для выполнения этого дз. Моя роль заключалась в том, отвалидировал agents.md (задача из readme просто идеально в него ложится), после проверил работоспособность сервиса (скрины выше), расспросил чат о том, что вообще и как было сделано, чтобы лучше понять контекст работы.  
  
По результатам всего вышесказанного и вышесделанного можно сделать вывод: действительно, при вызове модели через http или через gRPC ее вывод *не меняется*
  
Файл [АГЕНТС.мд](AGENTS.md) прилагаю.
