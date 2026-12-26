"""Route engine. Every state change is one transaction: decision + audit + event."""
import hashlib, json, uuid
from pathlib import Path
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from .models import *

class Error(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message

MAGIC = {".pdf": b"%PDF", ".png": b"\x89PNG", ".jpg": b"\xff\xd8", ".jpeg": b"\xff\xd8"}

def store(uploads):
    checked = []
    for f in uploads:  # check all before writing any
        ext, body = Path(f.name).suffix.lower(), f.read()
        if ext not in MAGIC or not body.startswith(MAGIC[ext]) or len(body) > 10 * 1024 * 1024:
            raise Error(400, f"Only PDF/JPG/PNG up to 10 MB: {f.name}")
        checked.append((Path(f.name).name, ext, body))
    saved = []
    for name, ext, body in checked:
        path = Path(settings.MEDIA_ROOT) / f"{uuid.uuid4()}{ext}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        saved.append({"name": name, "path": str(path), "sha256": hashlib.sha256(body).hexdigest()})
    return saved

def add_version(doc, data, uploads):
    files = store(uploads)
    digest = hashlib.sha256(json.dumps([data, [f["sha256"] for f in files]], sort_keys=True).encode()).hexdigest()
    return Version.objects.create(document=doc, number=doc.version, data=data, files=files, sha256=digest)

def open_step(doc, version, step):
    doc.step, doc.status = step, "in_progress"
    doc.save()
    Task.objects.create(document=doc, version=version, step=step)

def record(doc, actor, action, comment="", role="", decision_step=None):
    Audit.objects.create(document=doc, actor=actor, action=action, version=doc.version)
    event = Event(document=doc, seq=Event.objects.filter(document=doc).count() + 1)
    event_step = decision_step if doc.status == "returned" else doc.step
    event.payload = {
        "event_id": str(event.id), "event_type": "document.status_changed",
        "occurred_at": timezone.now().isoformat(), "document_id": str(doc.id),
        "external_id": doc.external_id, "type": doc.doc_type.code, "status": doc.status,
        "step": event_step and {"code": event_step.code, "name": event_step.name},
        "version": doc.version, "decision": {"action": action, "comment": comment, "actor_role": role},
    }
    event.save()

@transaction.atomic
def create(config, type_code, external_id, initiator, title, data, uploads):
    doc_type = DocType.objects.filter(config=config, code=type_code).first()
    if not doc_type or not isinstance(external_id, str) or not external_id or not isinstance(title, str) or not 1 <= len(title) <= 120 or not isinstance(data, dict):
        raise Error(400, "type, external_id, title (1-120) and data object are required")
    first = doc_type.steps.first()
    if not first:
        raise Error(400, "Document type has no route")
    doc = Document.objects.create(doc_type=doc_type, external_id=external_id, initiator=initiator, title=title)
    open_step(doc, add_version(doc, data, uploads), first)
    record(doc, initiator, "create")
    return doc

@transaction.atomic
def resubmit(doc_id, data, uploads):
    doc = Document.objects.select_for_update().get(id=doc_id)
    if doc.status != "returned":
        raise Error(409, "Document is not returned")
    if not isinstance(data, dict):
        raise Error(400, "data must be an object")
    doc.version += 1
    open_step(doc, add_version(doc, data, uploads), doc.doc_type.steps.first())
    record(doc, doc.initiator, "new_version")
    return doc

@transaction.atomic
def decide(task_id, user, action, comment="", password=""):
    task = Task.objects.get(id=task_id)
    # Row lock on the document: concurrent decisions queue up here.
    doc = Document.objects.select_for_update().get(id=task.document_id)
    task.refresh_from_db()
    step = task.step
    if not Membership.objects.filter(user=user, config=doc.doc_type.config, role=step.role).exists():
        raise Error(403, "You are not assigned to this step")
    if task.decision or doc.status != "in_progress" or doc.step_id != step.id or task.version.number != doc.version:
        raise Error(409, "Task is already decided or outdated")
    allowed = ("sign", "return") if step.kind == "sign" else ("approve", "return")
    if action not in allowed:
        raise Error(400, f"Allowed actions: {allowed}")
    if action == "return" and not comment.strip():
        raise Error(400, "Comment is required")
    if action == "sign" and not user.check_password(password):
        raise Error(400, "Wrong password")
    task.decision, task.comment, task.decided_by, task.decided_at = action, comment, user, timezone.now()
    task.save()
    if action == "sign":
        Signature.objects.create(task=task, signer=user, version_hash=task.version.sha256)
    following = doc.doc_type.steps.filter(order__gt=step.order).first()
    if action != "return" and following:
        open_step(doc, task.version, following)
    else:
        doc.status, doc.step = ("returned" if action == "return" else "completed"), None
        doc.save()
    record(doc, user.username, action, comment, step.role, step)
    return doc
