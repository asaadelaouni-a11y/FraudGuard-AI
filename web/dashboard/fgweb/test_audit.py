from unittest.mock import Mock, patch

import requests
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse


@override_settings(FRAUD_API_KEY="unit-test-key-not-a-real-secret")
class AuditTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="audit_test")

    def test_login_required(self):
        self.assertRedirects(self.client.get(reverse("audit")), "/login/?next=/audit/", fetch_redirect_response=False)

    def test_dashboard_link(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("dashboard")), 'href="/audit/"')

    @patch("fgweb.audit.requests.get")
    def test_audit_success(self, get):
        self.client.force_login(self.user)
        metric = dict(average_precision=.76, recall=.8, precision=.22, alerts=203)
        group = dict(count=20, fraud_count=2, recall=.5, false_positive_rate=.01, alert_rate=.1)
        get.return_value = Mock(status_code=200)
        get.return_value.json.return_value = {
            "active_model": "Logistic Regression", "active_model_version": "1",
            "model_audit": {"h2o": {"metrics": metric}, "interpretml": metric, "fairlearn": {
                "by_group": {k: group for k in ("Low", "Medium", "High")},
                "overall": {"recall": .8, "count": 60}, "group_disparities": {"recall": .2}}},
        }
        response = self.client.get(reverse("audit"))
        self.assertContains(response, "H2O AutoML")
        self.assertContains(response, "InterpretML")
        self.assertContains(response, "FAIRLEARN")
        self.assertNotContains(response, "unit-test-key-not-a-real-secret")
        self.assertEqual(get.call_args.kwargs["headers"]["X-API-Key"], "unit-test-key-not-a-real-secret")
        self.assertFalse(get.call_args.kwargs["allow_redirects"])

    @patch("fgweb.audit.requests.get", side_effect=requests.ConnectionError)
    def test_service_unavailable(self, get):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("audit")), "Service d'audit indisponible", status_code=503)

    @patch("fgweb.audit.requests.get")
    def test_invalid_report(self, get):
        self.client.force_login(self.user)
        get.return_value = Mock(status_code=200)
        get.return_value.json.return_value = {}
        self.assertEqual(self.client.get(reverse("audit")).status_code, 503)
