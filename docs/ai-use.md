# AI use

## User prompt

```text
Контекст: дипломный проект из двух сервисов: документооборот (EDFS, мой)
и кабинет AITU (делает напарник). Основа требований: ТЗ .docx в корне.
Утверждённая C4-схема: diagrams/EDFS_C4_clean.puml. Она отличается от ТЗ:
у каждого сервиса отдельные Web UI и Backend API, в кабинете есть Redis.
Прототип EDFS лежит в services/docflow. Дедлайн 27 декабря, делай минимум.
Задачи по порядку:
1. Прочитай ТЗ, схему и services/docflow.
2. Запусти docker compose up --build и тесты:
   docker compose run --rm api python manage.py test core
   Исправь только то, что не запускается или противоречит разделам 6–10 ТЗ.
3. Пройди вручную: создание, возврат, новая версия, принятие, подпись,
   зачисление, скачивание ZIP.
4. Проверь доставку webhook на простой локальный приёмник и подпись
   X-EDFS-Signature.
5. Добавь services/docflow/openapi.yaml по реальному коду.
6. Обнови docs/07_architecture.md под C4-схему и отдели реализованное
   от запланированного.
7. Сохрани этот промпт в docs/ai-use.md и кратко опиши, что сделано ИИ.

Правила:
- Не меняй кабинет и не переписывай рабочий код без причины.
- Не выдумывай результаты: записывай только то, что сам запустил,
  с командой и выводом. Если что-то не проверено, так и напиши.
- Не коммить секреты, .env и тестовые файлы.
- Ничего не коммить и не пушить без моего разрешения.
В конце дай список изменённых файлов, что не проверено и что осталось.
```

## Work and actual output

Codex inspected the source prototype, transferred it into `services/docflow/`, added the OpenAPI contract, and updated the README and architecture notes. The available team PlantUML source was copied as `EDFS_C4_clean.puml`; the PNG was supplied separately. The original corrected PlantUML file was unavailable.

In `services/docflow/`, `docker compose up --build -d` built and started the containers. `docker compose run --rm api python manage.py test core` returned `Ran 6 tests in 2.273s`, `OK`, `results: {200: 1, 409: 19}`. Full output is recorded in [POC_CRITERION.md](../services/docflow/POC_CRITERION.md).

A prior HTTP walkthrough on the source prototype exercised creation, return, revision, approval, demo signing, enrolment and ZIP download. A temporary receiver verified HMAC signatures and rejected an invalid signature with 401. Cabinet integration was not tested.

## Tool attribution and review

The team reports that Claude authored the initial EDFS prototype. The original generation date and prompt were not supplied. Codex transferred the prototype and prepared documentation in the earlier PR. On 2026-12-26, Codex updated JSON handling, signature/history responses, archive hashes, webhook decision metadata, OpenAPI and the architecture section of the specification. The team remains responsible for reviewing the code and explaining its behavior.

Verification used `docker compose up --build -d` and `docker compose run --rm api python manage.py test core` in `services/docflow`. The latter returned `Ran 8 tests in 3.011s`, `OK` and `results: {200: 1, 409: 19}`. Cabinet integration and production security remain unverified.
