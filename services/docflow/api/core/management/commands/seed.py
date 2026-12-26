import hashlib, os
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from core.models import Config, DocType, Step, Membership

ROUTES = {
    "admission": ("admission_package", [("review", "Проверка", "committee", "approve"),
                  ("sign", "Подпись", "signer", "sign"), ("enrol", "Зачисление", "committee", "approve")]),
    "office": ("memo", [("approve", "Согласование", "manager", "approve"), ("sign", "Подпись", "signer", "sign")]),
}

class Command(BaseCommand):
    help = "Synthetic demo data"

    def handle(self, **_):
        password = os.environ.get("DEMO_PASSWORD", "demo-pass-123")
        for code, (type_code, steps) in ROUTES.items():
            config, _ = Config.objects.update_or_create(code=code, defaults={
                "api_key_hash": hashlib.sha256(f"demo-{code}-key".encode()).hexdigest(),
                "webhook_url": os.environ.get("CABINET_WEBHOOK_URL", "") if code == "admission" else "",
                "webhook_secret": "demo-webhook-secret"})
            doc_type, _ = DocType.objects.get_or_create(config=config, code=type_code)
            for order, (c, name, role, kind) in enumerate(steps, 1):
                Step.objects.get_or_create(doc_type=doc_type, order=order,
                    defaults={"code": c, "name": name, "role": role, "kind": kind})
                user, new = User.objects.get_or_create(username=role)
                if new:
                    user.set_password(password)
                    user.save()
                Membership.objects.get_or_create(config=config, user=user, role=role)
