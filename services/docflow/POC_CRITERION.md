# PoC: concurrent decisions

Commit this file BEFORE running the test yourself.

- Question: can PostgreSQL row locking guarantee one decision per task?
- Success: 20 simultaneous decisions on one task give exactly 1 success and 19 conflicts (409), one audit record, one event for the decision.
- Command: `docker compose run --rm api python manage.py test core`

## Actual result — 2026-12-26

Ran after criterion commit `f64854a`.

```text
$ docker compose run --rm api python manage.py test core
Container docflow-db-1 Running
 Container docflow-db-1 Waiting
 Container docflow-db-1 Healthy
 Container docflow-api-run-1e2e537a28f0 Creating
 Container docflow-api-run-1e2e537a28f0 Created
Creating test database for alias 'default'...
......
----------------------------------------------------------------------
Ran 6 tests in 2.273s

OK
Destroying test database for alias 'default'...
Found 6 test(s).
System check identified no issues (0 silenced).

results: {200: 1, 409: 19}
```

## Recheck — 2026-12-26

```text
$ docker compose run --rm api python manage.py test core
Container docflow-db-1 Running
 Container docflow-db-1 Waiting
 Container docflow-db-1 Healthy
 Container docflow-api-run-3746ba8fa5b0 Creating
 Container docflow-api-run-3746ba8fa5b0 Created
Creating test database for alias 'default'...
........
----------------------------------------------------------------------
Ran 8 tests in 3.011s

OK
Destroying test database for alias 'default'...
Found 8 test(s).
System check identified no issues (0 silenced).

results: {200: 1, 409: 19}
```
