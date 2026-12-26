"""EDFS Web UI: server-rendered pages that only talk to the Backend API."""
import json, os, sys, urllib.error, urllib.parse, urllib.request
from django.conf import settings

settings.configure(
    DEBUG=False, SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-ui"), ALLOWED_HOSTS=["*"],
    ROOT_URLCONF=__name__, SESSION_ENGINE="django.contrib.sessions.backends.signed_cookies",
    MIDDLEWARE=["django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.csrf.CsrfViewMiddleware"],
    TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates"}],
)
from django.http import HttpResponse
from django.shortcuts import redirect
from django.template import engines
from django.urls import path

API = os.environ.get("API_URL", "http://localhost:8000")
PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>EDFS</title><style>body{font:16px system-ui;max-width:640px;margin:24px auto;padding:0 12px}
article{border:1px solid #ccc;border-radius:8px;padding:12px;margin:12px 0}input,button{font:inherit;padding:6px;margin:4px 0}</style>
<h1>EDFS</h1><p>{{ error }}</p>
{% if not logged %}<form method=post action=/login>{% csrf_token %}
<input name=username placeholder=Логин required> <input name=password type=password placeholder=Пароль required> <button>Войти</button></form>
{% else %}<h2>Мои задачи</h2>{% for t in tasks %}<article><b>{{ t.title }}</b><br>{{ t.step }}, версия {{ t.version }}
<br>Файлы: {{ t.files|join:", "|default:"нет" }}<br>Данные: {{ t.data }}
<form method=post action=/decide/{{ t.id }}>{% csrf_token %}<input name=comment placeholder="Комментарий для возврата">
{% if t.kind == "sign" %}<input name=password type=password placeholder="Пароль для подписи">
<button name=action value=sign>Подписать (демо)</button>{% else %}<button name=action value=approve>Принять</button>{% endif %}
<button name=action value=return>Вернуть</button></form></article>{% empty %}<p>Задач нет.</p>{% endfor %}{% endif %}"""

def call(url, token="", data=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(API + url, body, {"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)

def render(request, error=""):
    token, tasks = request.session.get("token"), []
    if token:
        code, body = call("/staff/tasks", token)
        if code == 200:
            tasks = body["tasks"]
        else:
            token = None
            request.session.flush()
    html = engines["django"].from_string(PAGE).render({"logged": token, "tasks": tasks, "error": error}, request)
    return HttpResponse(html)

def home(request):
    return render(request)

def login(request):
    code, body = call("/staff/login", data=request.POST.dict())
    if code != 200:
        return render(request, body["message"])
    request.session["token"] = body["token"]
    return redirect("/")

def decide(request, task_id):
    code, body = call(f"/staff/tasks/{task_id}/decision", request.session.get("token", ""), request.POST.dict())
    return redirect("/") if code == 200 else render(request, body["message"])

urlpatterns = [path("", home), path("login", login), path("decide/<int:task_id>", decide)]

if __name__ == "__main__":
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
