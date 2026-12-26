import hashlib, hmac, json, time, urllib.request
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from core.models import Event

DELAYS = [10, 60, 300, 1800]

def send(url, body, signature):
    req = urllib.request.Request(url, body, {"Content-Type": "application/json", "X-EDFS-Signature": signature})
    with urllib.request.urlopen(req, timeout=10):
        pass

@transaction.atomic
def deliver_one(sender=send):
    due = Event.objects.select_for_update(skip_locked=True, of=("self",)).filter(
        state="pending", next_at__lte=timezone.now()
    ).exclude(document__doc_type__config__webhook_url="").order_by("created")
    for e in due:
        if Event.objects.filter(document=e.document, state="pending", seq__lt=e.seq).exists():
            continue  # keep per-document order
        config = e.document.doc_type.config
        body = json.dumps(e.payload, ensure_ascii=False).encode()
        e.attempts += 1
        try:
            sender(config.webhook_url, body, hmac.new(config.webhook_secret.encode(), body, hashlib.sha256).hexdigest())
            e.state = "sent"
        except OSError:
            delay = DELAYS[e.attempts - 1] if e.attempts <= len(DELAYS) else 3600
            e.next_at = timezone.now() + timedelta(seconds=delay)
            if timezone.now() - e.created > timedelta(hours=24):
                e.state = "failed"
        e.save()
        return True
    return False

class Command(BaseCommand):
    def handle(self, **_):
        while True:
            if not deliver_one():
                time.sleep(2)
