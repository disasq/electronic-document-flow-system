import hashlib, io, json, zipfile
from functools import wraps
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.urls import path
from . import engine
from .engine import Error
from .models import *

def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()

def api(method, staff=False):
    def wrap(view):
        @wraps(view)
        def inner(request, **kw):
            try:
                if request.method != method:
                    raise Error(405, "Method not allowed")
                token = request.headers.get("Authorization", "").removeprefix("Bearer ")
                if staff:
                    try:
                        who = User.objects.get(id=signing.loads(token, max_age=3600), is_active=True)
                    except (signing.BadSignature, User.DoesNotExist):
                        raise Error(401, "Login required")
                else:
                    who = Config.objects.filter(api_key_hash=sha(token)).first()
                    if not who:
                        raise Error(401, "Bad API key")
                return view(request, who, **kw)
            except Error as e:
                return JsonResponse({"code": e.status, "message": e.message}, status=e.status)
            except (ValueError, ValidationError):
                return JsonResponse({"code": 400, "message": "Bad input"}, status=400)
            except (Document.DoesNotExist, Task.DoesNotExist):
                return JsonResponse({"code": 404, "message": "Not found"}, status=404)
        return inner
    return wrap

def form_data(request):
    if request.content_type == "application/json":
        body = json.loads(request.body)
        if not isinstance(body, dict):
            raise Error(400, "Request body must be an object")
        return body
    return request.POST


def document_data(params):
    data = params.get("data", {})
    return json.loads(data) if isinstance(data, str) else data


def view_doc(d):
    return {
        "id": str(d.id), "title": d.title, "status": d.status, "version": d.version,
        "step": d.step and d.step.code,
        "signatures": [{"signer": s.signer.username, "signed_at": s.signed_at.isoformat(), "method": "demo_password", "version_hash": s.version_hash}
                       for s in Signature.objects.filter(task__document=d).select_related("signer").order_by("signed_at")],
        "history": [{"version": t.version.number, "step": t.step.code, "decision": t.decision, "comment": t.comment,
                     "actor": t.decided_by.username if t.decided_by else None, "at": t.decided_at.isoformat() if t.decided_at else None}
                    for t in d.tasks.exclude(decision="").order_by("id")],
    }

def own(config, id):
    return Document.objects.get(id=id, doc_type__config=config)

def idempotent(request, config, action):
    key = request.headers.get("Idempotency-Key", "")
    if not 1 <= len(key) <= 100:
        raise Error(400, "Idempotency-Key header is required")
    key = sha(f"{request.path}:{key}")
    old = IdemKey.objects.filter(config=config, key=key).first()
    if old:
        return JsonResponse(old.response, status=201)
    try:
        with transaction.atomic():
            body = view_doc(action())
            IdemKey.objects.create(config=config, key=key, response=body)
    except IntegrityError:
        raise Error(409, "Duplicate request in progress, retry")
    return JsonResponse(body, status=201)

@api("POST")
def create(r, config):
    p = form_data(r)
    return idempotent(r, config, lambda: engine.create(
        config, p.get("type"), p.get("external_id", ""), p.get("initiator", ""), p.get("title", ""),
        document_data(p), r.FILES.getlist("files")))

@api("GET")
def status(r, config, id):
    return JsonResponse(view_doc(own(config, id)))

@api("POST")
def versions(r, config, id):
    own(config, id)
    return idempotent(r, config, lambda: engine.resubmit(
        id, document_data(form_data(r)), r.FILES.getlist("files")))

@api("GET")
def archive(r, config, id):
    d = own(config, id)
    if d.status != "completed":
        raise Error(409, "Document is not completed")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("history.json", json.dumps(view_doc(d), ensure_ascii=False, indent=2))
        for v in d.versions.all():
            z.writestr(f"v{v.number}/data.json", json.dumps(v.data, ensure_ascii=False))
            z.writestr(f"v{v.number}/hashes.json", json.dumps({"version_sha256": v.sha256, "files": [{"name": f["name"], "sha256": f["sha256"]} for f in v.files]}, ensure_ascii=False))
            for i, f in enumerate(v.files):
                z.write(f["path"], f"v{v.number}/{i}_{f['name']}")
    return HttpResponse(out.getvalue(), content_type="application/zip")


def login(r):
    if r.method != "POST":
        return JsonResponse({"message": "POST only"}, status=405)
    user = authenticate(username=r.POST.get("username"), password=r.POST.get("password"))
    if not user:
        return JsonResponse({"message": "Wrong login or password"}, status=401)
    return JsonResponse({"token": signing.dumps(user.id)})

@api("GET", staff=True)
def tasks(r, user):
    result = []
    for m in Membership.objects.filter(user=user):
        for t in Task.objects.filter(decision="", step__role=m.role, document__doc_type__config=m.config):
            result.append({"id": t.id, "title": t.document.title, "step": t.step.name, "kind": t.step.kind,
                           "version": t.version.number, "data": t.version.data,
                           "files": [f["name"] for f in t.version.files]})
    return JsonResponse({"tasks": result})

@api("POST", staff=True)
def decision(r, user, id):
    p = r.POST
    return JsonResponse(view_doc(engine.decide(id, user, p.get("action"), p.get("comment", ""), p.get("password", ""))))

urlpatterns = [
    path("api/v1/documents", create),
    path("api/v1/documents/<uuid:id>", status),
    path("api/v1/documents/<uuid:id>/versions", versions),
    path("api/v1/documents/<uuid:id>/archive", archive),
    path("staff/login", login),
    path("staff/tasks", tasks),
    path("staff/tasks/<int:id>/decision", decision),
]
