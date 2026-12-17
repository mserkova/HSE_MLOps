.PHONY: env up down health clean seed

env:
	@test -f .env || cp .env.example .env

up:
	docker compose up -d --build
	@sleep 5

down:
	docker compose down

clean:
	docker compose down -v

health:
	@docker compose ps
	@curl -s http://localhost:8100/health || echo "домен недоступен"
	@curl -s http://localhost:8000/health || echo "агент недоступен"

seed:
	docker compose exec agent python -m nimbus.seed

eval:
	docker compose exec -e CONFIG=$(CONFIG) agent python -m nimbus.evaluate

load:
	docker compose exec agent python -m nimbus.load_test $(CONCURRENCY)

test:
	docker compose exec agent python -m unittest discover -s tests -v

release-check: test