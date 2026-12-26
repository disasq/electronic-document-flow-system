import uuid
from django.contrib.auth.models import User
from django.db import models as m
from django.utils import timezone

def fk(to, **kw):
    return m.ForeignKey(to, m.PROTECT, **kw)

class Config(m.Model):
    code = m.SlugField(unique=True)
    api_key_hash = m.CharField(max_length=64, unique=True)
    webhook_url = m.URLField(blank=True)
    webhook_secret = m.CharField(max_length=100, blank=True)

class Membership(m.Model):
    config, user, role = fk(Config), fk(User), m.CharField(max_length=40)

class DocType(m.Model):
    config, code = fk(Config), m.SlugField()
    class Meta:
        constraints = [m.UniqueConstraint(fields=["config", "code"], name="type_code")]

class Step(m.Model):
    doc_type = fk(DocType, related_name="steps")
    order = m.PositiveIntegerField()
    code, name, role = m.SlugField(), m.CharField(max_length=80), m.CharField(max_length=40)
    kind = m.CharField(max_length=10, default="approve")  # approve | sign
    class Meta:
        ordering = ["order"]
        constraints = [m.UniqueConstraint(fields=["doc_type", "order"], name="step_order")]

class Document(m.Model):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4)
    doc_type, external_id = fk(DocType), m.CharField(max_length=100)
    initiator, title = m.CharField(max_length=200), m.CharField(max_length=120)
    status = m.CharField(max_length=20, default="in_progress")
    step = fk(Step, null=True)
    version = m.PositiveIntegerField(default=1)

class Version(m.Model):
    document = fk(Document, related_name="versions")
    number, data, sha256 = m.PositiveIntegerField(), m.JSONField(), m.CharField(max_length=64)
    files = m.JSONField(default=list)  # [{name, path, sha256}]
    class Meta:
        constraints = [m.UniqueConstraint(fields=["document", "number"], name="version_number")]

class Task(m.Model):
    document, version, step = fk(Document, related_name="tasks"), fk(Version), fk(Step)
    decision, comment = m.CharField(max_length=10, blank=True), m.TextField(blank=True)
    decided_by = fk(User, null=True)
    decided_at = m.DateTimeField(null=True)

class Signature(m.Model):
    task = m.OneToOneField(Task, m.PROTECT)
    signer, version_hash = fk(User), m.CharField(max_length=64)
    signed_at = m.DateTimeField(auto_now_add=True)

class Audit(m.Model):
    document, actor, action = fk(Document), m.CharField(max_length=200), m.CharField(max_length=40)
    version, at = m.PositiveIntegerField(), m.DateTimeField(auto_now_add=True)

class Event(m.Model):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4)
    seq = m.BigIntegerField(default=0)
    document, payload = fk(Document), m.JSONField()
    state = m.CharField(max_length=10, default="pending")
    attempts = m.PositiveIntegerField(default=0)
    created = m.DateTimeField(default=timezone.now)
    next_at = m.DateTimeField(default=timezone.now)

class IdemKey(m.Model):
    config, key, response = fk(Config), m.CharField(max_length=100), m.JSONField()
    class Meta:
        constraints = [m.UniqueConstraint(fields=["config", "key"], name="idem_key")]
