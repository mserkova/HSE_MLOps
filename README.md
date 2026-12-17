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

## Проверки
make test
make eval CONFIG=baseline
make eval CONFIG=candidate
make load CONCURRENCY=1
make load CONCURRENCY=4
 
## Демонстрация
curl -s -X POST http://localhost:8000/chat -H "Authorization: Bearer tok-alice" -H "Content-Type: application/json" -d '{"message": "Можно загрузить файл 800 МиБ на Team?", "dialog_id": "demo"}'

Подробности — в reports/REPORT.md