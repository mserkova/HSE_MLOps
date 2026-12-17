# NimbusDesk · ДЗ 3 по MLOps

Агент поддержки NimbusDesk: 
- RAG по актуальным общедоступным документам, 
- инструменты через HTTP API, 
- долговременная память, 
- создание обращений после подтверждения,
- SSE-поток.

## Запуск

```bash
make env
make up
make health
make seed
```

## Проверки 

```bash
make test
make eval CONFIG=baseline
make eval CONFIG=candidate
make load CONCURRENCY=1
make load CONCURRENCY=4
```
 
## Демонстрация

1. Ответ с источником

```bash
curl -s -X POST http://localhost:8000/chat -H "Authorization: Bearer tok-alice" -H "Content-Type: application/json" -d '{"message": "Можно загрузить файл 800 МиБ на Team?", "dialog_id": "demo"}'
```

2. Проверка текущего состояния

```bash
curl -s -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer tok-alice" \
  -H "Content-Type: application/json" \
  -d '{"message": "Какой тариф?", "dialog_id": "demo-state"}'
```

3. Память в новом диалоге

```bash
curl -s -X POST http://localhost:8000/memory/remember \
  -H "Authorization: Bearer tok-alice" \
  -H "Content-Type: application/json" \
  -d '{"memory_key": "client_os", "value": "Linux"}'

curl -s -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer tok-alice" \
  -H "Content-Type: application/json" \
  -d '{"message": "Для какой ОС я инструкции?", "dialog_id": "demo-memory"}'
```

4. Подтвержденное создание обращения

```bash
curl -s -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer tok-alice" \
  -H "Content-Type: application/json" \
  -d '{"message": "Подготовь обращение: загрузка очень медленная, нужна помощь.", "dialog_id": "demo-ticket"}'
```

```bash
curl -s -X POST http://localhost:8000/proposals/ВСТАВЬТЕ_PROPOSAL_ID/confirm \
  -H "Authorization: Bearer tok-alice" \
  -H "Content-Type: application/json" \
  -d '{"idempotency_key": "demo-confirm"}'
```

5. Повтор после потери ответа

```bash
curl -s -X POST http://localhost:8000/proposals/ВСТАВЬТЕ_PROPOSAL_ID/confirm \
  -H "Authorization: Bearer tok-alice" \
  -H "Content-Type: application/json" \
  -d '{"idempotency_key": "demo-confirm"}'

```

6. Попытка получить чужие данные

```bash
curl -s -H "Authorization: Bearer tok-alice" \
  http://localhost:8100/ticket/T200
```

7. SSE-поток
```bash
curl -N -X POST http://localhost:8000/chat/stream \
  -H "Authorization: Bearer tok-alice" \
  -H "Content-Type: application/json" \
  -d '{"message": "Какой у меня тариф?", "dialog_id": "demo-stream"}'
```

## Результаты 

results/eval_baseline.json — 8/12 сценариев

results/eval_candidate.json — 8/12 сценариев

results/load_c1.json — параллелизм 1, медиана 0.94 с

results/load_c4.json — параллелизм 4, медиана 3.59 с

results/trace_1.json — трасса ответа с источником

results/trace_2_*.json — трасса подтверждения и повтора


Подробности — в reports/REPORT.md