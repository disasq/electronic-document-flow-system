# PoC: concurrent decisions

Commit this file BEFORE running the test yourself.

- Question: can PostgreSQL row locking guarantee one decision per task?
- Success: 20 simultaneous decisions on one task give exactly 1 success and 19 conflicts (409), one audit record, one event for the decision.
- Command: `docker compose run --rm api python manage.py test core`
- Actual result (date, commit, output): ______
