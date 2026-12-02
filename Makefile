.PHONY: up migrate api worker test bench-smoke experiments gate

up:            ## start postgres/redis/prometheus/grafana
	docker compose up -d postgres redis prometheus grafana

migrate:
	ALEMBIC_DATABASE_URL=postgresql+psycopg2://slaforge:slaforge@localhost:5432/slaforge alembic upgrade head

api:
	gunicorn -c gunicorn.conf.py app.main:app

worker:
	python -m app.persistence

test:          ## needs postgres + redis (docker compose up -d postgres redis) and DB slaforge_test
	python -m pytest tests -q --timeout 300

bench-smoke:
	python benchmarks/run_bench.py --target v2 --label smoke --rate realtime=20 --rate standard=50 --rate batch=30 --duration 20

experiments:   ## E=A|R|B|C|D  (see docs/BENCHMARK_RESULTS.md)
	benchmarks/experiments.sh $(E)

gate:          ## make gate BASE=results/<run> CAND=results/<run>
	python benchmarks/regression_gate.py $(BASE) $(CAND)
