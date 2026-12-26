from concurrent.futures import ThreadPoolExecutor
from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase
from . import engine
from .models import *
from .management.commands.worker import deliver_one

def new_doc(code="admission", kind="admission_package"):
    return engine.create(Config.objects.get(code=code), kind, "s-1", "Demo Applicant", "Demo package", {}, [])

def act(doc, username, action, **kw):
    task = doc.tasks.get(decision="")
    return engine.decide(task.id, User.objects.get(username=username), action, **kw)

class RouteTests(TestCase):
    def setUp(self):
        call_command("seed")

    def test_return_new_version_and_complete(self):
        d = act(new_doc(), "committee", "return", comment="Unreadable scan")
        self.assertEqual(d.status, "returned")
        d = engine.resubmit(d.id, {"fixed": True}, [])
        self.assertEqual((d.version, d.step.code), (2, "review"))
        d = act(d, "committee", "approve")
        d = act(d, "signer", "sign", password="demo-pass-123")
        d = act(d, "committee", "approve")
        self.assertEqual(d.status, "completed")
        self.assertEqual(d.versions.count(), 2)

    def test_rules(self):
        d = new_doc()
        for who, action, status in [("signer", "approve", 403), ("committee", "return", 400), ("committee", "sign", 400)]:
            with self.assertRaises(engine.Error) as e:
                act(d, who, action)
            self.assertEqual(e.exception.status, status)

    def test_office_route_uses_same_engine(self):
        d = act(new_doc("office", "memo"), "manager", "approve")
        self.assertEqual(act(d, "signer", "sign", password="demo-pass-123").status, "completed")

    def test_api_key_and_idempotency(self):
        post = lambda key: self.client.post("/api/v1/documents",
            {"type": "admission_package", "external_id": "s-9", "title": "T"},
            headers={"Authorization": f"Bearer {key}", "Idempotency-Key": "k1"})
        self.assertEqual(post("wrong").status_code, 401)
        self.assertEqual(post("demo-admission-key").json(), post("demo-admission-key").json())
        self.assertEqual(Document.objects.count(), 1)

    def test_failed_delivery_keeps_order(self):
        Config.objects.filter(code="admission").update(webhook_url="http://cabinet.invalid/hook")
        act(new_doc(), "committee", "approve")
        def down(*_):
            raise OSError
        self.assertTrue(deliver_one(down))
        self.assertFalse(deliver_one(down))  # second event waits for the first

class ConcurrencyTest(TransactionTestCase):
    def test_20_simultaneous_decisions_commit_once(self):
        call_command("seed")
        task = new_doc().tasks.get()
        user = User.objects.get(username="committee")
        def attempt(_):
            try:
                engine.decide(task.id, user, "approve")
                return 200
            except engine.Error as e:
                return e.status
            finally:
                connection.close()
        with ThreadPoolExecutor(20) as pool:
            results = list(pool.map(attempt, range(20)))
        print("\nresults:", {s: results.count(s) for s in set(results)})
        self.assertEqual((results.count(200), results.count(409)), (1, 19))
        self.assertEqual(Audit.objects.filter(action="approve").count(), 1)
        self.assertEqual(Event.objects.count(), 2)  # create + one decision
