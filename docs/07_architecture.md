# EDFS and AITU Cabinet architecture

## Target container view

The approved design described for this task has two independent services. The container view is shown in [EDFS_C4_clean.png](../diagrams/EDFS_C4_clean.png). The PlantUML source is based on the existing [team C4 source](../diagrams/EDFS_AITU_Team_C4_Diagram.puml). Redis is proposed for applicant-scoped status caching.

| Service | Container | Responsibility |
|---|---|---|
| EDFS | Web UI | Reviewer and administrator screens |
| EDFS | Backend API | Document routes, versions, decisions, signatures, audit and integration |
| EDFS | PostgreSQL | EDFS-owned workflow data |
| AITU Cabinet | Web UI | Applicant submission and status screens |
| AITU Cabinet | Backend API | Cabinet accounts and submissions, EDFS client and webhook receiver |
| AITU Cabinet | PostgreSQL | Cabinet-owned data |
| AITU Cabinet | Redis | Cabinet cache or transient state, exact use to be confirmed |

Each UI calls its own backend. The Cabinet backend calls EDFS over HTTP and EDFS sends signed status webhooks to the Cabinet backend. The services do not share database tables or credentials. The EDFS Office route is intended to work with Cabinet stopped.

## Local implementation and evidence

The EDFS implementation is in `services/docflow/`. Compose starts `ui`, `api`, `db` (PostgreSQL) and `worker` for webhook delivery. The UI calls the API; the worker reads the EDFS event table. The API implements admission and Office route configurations, version resubmission after return, reviewer decisions, demo password signing and completed-document ZIP export. The API contract is in [openapi.yaml](api/openapi.yaml).

On 2026-12-26, `docker compose up --build -d` built the images and started the containers. `docker compose run --rm api python manage.py test core` returned `Ran 6 tests in 2.273s`, `OK` and `results: {200: 1, 409: 19}` for the concurrent decision test. The full output is in [POC_CRITERION.md](../services/docflow/POC_CRITERION.md).

A prior local HTTP walkthrough used the staff UI forms for return, approval, signing and enrolment. The API created the document and its second version. The result was `completed` with history `[(1, review, return), (2, review, approve), (2, sign, sign), (2, enrol, approve)]`. Archive download returned 200 with `history.json`, `v1/data.json` and `v2/data.json`. A temporary local receiver verified the raw-body HMAC in `X-EDFS-Signature` and returned 202; an invalid signature returned 401. These checks were performed on the source prototype before copying it into this repository.

## Planned or unverified

- The Cabinet, its UI/API, database and Redis were not inspected or tested. A real Cabinet round trip and service independence with Cabinet stopped remain unverified.
- The current webhook signs the raw JSON body with a hexadecimal HMAC-SHA256. Timestamp validation and the target Cabinet receiver contract are not implemented by the inspected EDFS code. The local receiver is only a test receiver.
- The prototype uses demo credentials and development servers. Production authentication, legal signature validity, malware scanning, backup/restore, performance and full security acceptance remain unverified.
- Full compliance with the root technical specification has not been established by these prototype tests.

## Contract update

The API accepts JSON for document creation and revision, and multipart forms for file uploads. Document responses include demo signature metadata and decision actors and timestamps. Completed ZIP files include per-version hashes and history. The webhook includes the role of the deciding actor. These changes passed the eight local core tests on 2026-12-26. Type-specific required fields, production signing and a live Cabinet round trip remain unverified.
