from asgiref.sync import sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import path

from .consumers import CallConsumer
from .models import CallLog, Contact

URL = "/api/incoming/?token=change-me&number="


class WebhookTests(TestCase):
    def test_rejects_bad_token(self):
        self.assertEqual(self.client.get("/api/incoming/?token=x&number=9876543210").status_code, 403)

    def test_rejects_short_number(self):
        self.assertEqual(self.client.get(URL + "123").status_code, 400)

    def test_logs_new_caller(self):
        self.client.get(URL + "%2B919876543210")
        self.assertEqual(CallLog.objects.get().contact, None)

    def test_links_known_contact(self):
        contact = Contact.objects.create(name="Anu Nair", phone="09876543210")
        self.client.get(URL + "9876543210")
        self.assertEqual(CallLog.objects.get().contact, contact)

    def test_ignores_repeat_within_window(self):
        self.client.get(URL + "9876543210")
        self.assertEqual(self.client.get(URL + "9876543210").json()["status"], "duplicate")
        self.assertEqual(CallLog.objects.count(), 1)


class SaveCallTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user("asha", password="pw", is_staff=True)
        self.call = CallLog.objects.create(phone="9876543210")

    def test_requires_staff(self):
        response = self.client.post(f"/api/calls/{self.call.pk}/save/", "{}", content_type="application/json")
        self.assertEqual(response.status_code, 403)

    def test_creates_contact_and_notes(self):
        self.client.force_login(self.staff)
        body = {"name": "Anu Nair", "interest": "2BHK flat", "stage": "Contacted", "notes": "Asked about price"}
        response = self.client.post(f"/api/calls/{self.call.pk}/save/", body, content_type="application/json")
        self.call.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.call.handled_by, "asha")
        self.assertEqual(Contact.objects.get().stage, "Contacted")


class PopupSocketTests(TransactionTestCase):
    async def test_staff_receives_popup(self):
        staff = await sync_to_async(get_user_model().objects.create_user)("asha", password="pw", is_staff=True)
        socket = WebsocketCommunicator(URLRouter([path("ws/calls/", CallConsumer.as_asgi())]), "/ws/calls/")
        socket.scope["user"] = staff
        connected, _ = await socket.connect()
        self.assertTrue(connected)
        await sync_to_async(self.client.get)(URL + "9876543210")
        message = await socket.receive_json_from()
        self.assertTrue(message["is_new"])
        await socket.disconnect()

    async def test_anonymous_is_rejected(self):
        from django.contrib.auth.models import AnonymousUser
        socket = WebsocketCommunicator(URLRouter([path("ws/calls/", CallConsumer.as_asgi())]), "/ws/calls/")
        socket.scope["user"] = AnonymousUser()
        connected, _ = await socket.connect()
        self.assertFalse(connected)


class AccessTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff = user_model.objects.create_user("asha", password="pw12345", is_staff=True)
        self.visitor = user_model.objects.create_user("guest", password="pw12345")

    def test_pages_redirect_when_logged_out(self):
        for url in ["/", "/contacts/", "/contacts/new/"]:
            self.assertEqual(self.client.get(url).status_code, 302)

    def test_staff_can_sign_in_and_see_pages(self):
        response = self.client.post("/login/", {"username": "asha", "password": "pw12345"})
        self.assertRedirects(response, "/")
        for url in ["/", "/contacts/", "/contacts/new/"]:
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_non_staff_cannot_sign_in(self):
        response = self.client.post("/login/", {"username": "guest", "password": "pw12345"})
        self.assertContains(response, "staff access")

    def test_logout(self):
        self.client.force_login(self.staff)
        self.client.post("/logout/")
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_new_contact_adopts_earlier_calls(self):
        CallLog.objects.create(phone="9876543210")
        self.client.force_login(self.staff)
        self.client.post("/contacts/new/", {"name": "Anu Nair", "phone": "98765 43210", "stage": "Enquiry"})
        self.assertEqual(CallLog.objects.get().contact.name, "Anu Nair")

    def test_popup_history_shows_who_handled(self):
        from .services import build_popup
        CallLog.objects.create(phone="9876543210", handled_by="Asha", notes="Wants a demo")
        popup = build_popup(CallLog.objects.create(phone="9876543210"))
        self.assertEqual(popup["history"][0]["by"], "Asha")
        self.assertEqual(popup["total_calls"], 2)
