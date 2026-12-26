# EDFS: document workflow service (prototype)

Containers: `ui` (Web UI), `api` (Backend API), `worker` (webhooks), `db` (PostgreSQL).

## Run
    docker compose up --build
    docker compose run --rm api python manage.py test core

UI: http://localhost:8001 . Demo users: `committee`, `signer`, `manager`, password `demo-pass-123`.

## Create a demo package
    curl -X POST http://localhost:8000/api/v1/documents \
      -H "Authorization: Bearer demo-admission-key" -H "Idempotency-Key: k1" \
      -F type=admission_package -F external_id=s-1 -F title="Demo package" -F initiator="Demo Applicant"

To attach a synthetic PDF, add `-F files=@synthetic.pdf`. Office memo: key `demo-office-key`, type `memo`.

## API contract for the cabinet
| Call | Body (multipart) | Result |
|---|---|---|
| POST /api/v1/documents | type, external_id, title, initiator, data (JSON), files | 201 document |
| GET /api/v1/documents/{id} | | status, step, version, history |
| POST /api/v1/documents/{id}/versions | data, files | 201; 409 if not returned |
| GET /api/v1/documents/{id}/archive | | ZIP; 409 if not completed |

All calls: `Authorization: Bearer <key>`. POSTs need `Idempotency-Key`.
Webhook: JSON `document.status_changed`, header `X-EDFS-Signature` = hex HMAC-SHA256 of the raw body. Demo secret `demo-webhook-secret`. Set `CABINET_WEBHOOK_URL` before start.

## Not done yet
Production server and HTTPS, per-field type schema, signatures and user roles in the status response, document download in the UI, memo creation and archive screens, configuration admin.
