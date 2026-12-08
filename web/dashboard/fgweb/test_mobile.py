import json
from unittest.mock import Mock, patch
import requests
from django.contrib.auth import get_user_model
from django.core import cache, signing
from django.test import Client, TestCase, override_settings
from .mobile_api import SALT


@override_settings(FRAUD_API_KEY="test-only-upstream-key")
class MobileTests(TestCase):
    def setUp(self):
        cache.cache.clear()
        self.user = get_user_model().objects.create_user(username="mobile_test", password="test-password-123", is_staff=True)
        self.client = Client(enforce_csrf_checks=True)

    def login(self, password="test-password-123"):
        return self.client.post("/mobile/api/login/", json.dumps({"username": "mobile_test", "password": password}), content_type="application/json")

    def auth(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        return {"HTTP_AUTHORIZATION": "Bearer " + response.json()["token"]}

    def test_login(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["expires_in"], 3600)
        self.assertNotContains(response, "test-only-upstream-key")
        self.assertNotContains(response, "test-password-123")

    def test_wrong_password(self):
        self.assertEqual(self.login("wrong").status_code, 401)

    def test_non_staff(self):
        self.user.is_staff = False
        self.user.save()
        self.assertEqual(self.login().status_code, 401)

    def test_missing_token(self):
        self.assertEqual(self.client.get("/mobile/api/dashboard/").status_code, 401)
        self.assertEqual(self.client.get("/mobile/api/audit/").status_code, 401)

    def test_invalid_token(self):
        self.assertEqual(self.client.get("/mobile/api/dashboard/", HTTP_AUTHORIZATION="Bearer invalid").status_code, 401)

    def test_expired_token(self):
        with patch("django.core.signing.time.time", return_value=1):
            token = signing.dumps({"uid": str(self.user.pk), "auth": self.user.get_session_auth_hash()}, salt=SALT)
        self.assertEqual(self.client.get("/mobile/api/dashboard/", HTTP_AUTHORIZATION="Bearer " + token).status_code, 401)

    def test_password_change_invalidates_token(self):
        auth = self.auth()
        self.user.set_password("other-password-123")
        self.user.save()
        self.assertEqual(self.client.get("/mobile/api/dashboard/", **auth).status_code, 401)

    @patch("fgweb.mobile_api.requests.get")
    def test_dashboard(self, get):
        get.return_value = Mock(status_code=200)
        get.return_value.json.return_value = {"ok": True}
        response = self.client.get("/mobile/api/dashboard/", **self.auth())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()["data"]), {"health", "statistics", "budget", "transactions", "model"})
        self.assertEqual(get.call_count, 5)
        for call in get.call_args_list:
            self.assertEqual(call.kwargs["headers"]["X-API-Key"], "test-only-upstream-key")
            self.assertFalse(call.kwargs["allow_redirects"])
        self.assertNotContains(response, "test-only-upstream-key")

    @patch("fgweb.mobile_api.requests.get")
    def test_audit(self, get):
        get.return_value = Mock(status_code=200)
        get.return_value.json.return_value = {"model_audit": {}}
        response = self.client.get("/mobile/api/audit/", **self.auth())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(get.call_args.kwargs["headers"]["X-API-Key"], "test-only-upstream-key")

    @patch("fgweb.mobile_api.requests.get", side_effect=requests.ConnectionError)
    def test_unavailable(self, get):
        auth = self.auth()
        self.assertEqual(self.client.get("/mobile/api/dashboard/", **auth).status_code, 503)
        self.assertEqual(self.client.get("/mobile/api/audit/", **auth).status_code, 503)
