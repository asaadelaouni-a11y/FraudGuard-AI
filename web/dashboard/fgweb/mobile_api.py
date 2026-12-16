"""Read-only mobile API for the local FraudGuard demo."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from functools import wraps

import requests
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.core import signing
from django.core.cache import cache
from django.http import JsonResponse
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

SALT = "fraudguard.mobile.v1"
TOKEN_LIFETIME = 3600


def error(message, status):
    return JsonResponse({"error": message}, status=status)


@csrf_exempt
@never_cache
@require_POST
def login_mobile(request):
    # Explicit JSON credentials; does not create or consume a cookie session.
    if request.content_type != "application/json":
        return error("JSON required", 415)
    if len(request.body) > 4096:
        return error("Request too large", 413)
    try:
        body = json.loads(request.body)
        username, password = body["username"], body["password"]
        if not isinstance(username, str) or not isinstance(password, str):
            raise ValueError
        if not username or not password or len(username) > 150 or len(password) > 256:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return error("Invalid credentials format", 400)

    # Local, per-process throttling. Use shared rate limits for real deployment.
    key = "fg-mobile-login:" + request.META.get("REMOTE_ADDR", "unknown")
    if cache.add(key, 1, timeout=60):
        attempts = 1
    else:
        try:
            attempts = cache.incr(key)
        except ValueError:
            cache.add(key, 1, timeout=60)
            attempts = 1
    if attempts > 10:
        return error("Too many login attempts", 429)

    user = authenticate(request, username=username, password=password)
    if user is None or not user.is_active or not user.is_staff:
        return error("Invalid credentials or access denied", 401)
    token = signing.dumps({"uid": str(user.pk), "auth": user.get_session_auth_hash()}, salt=SALT)
    return JsonResponse({"token": token, "expires_in": TOKEN_LIFETIME, "username": user.get_username()})


def mobile_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token or len(token) > 4096:
            return error("Authentication required", 401)
        try:
            payload = signing.loads(token, salt=SALT, max_age=TOKEN_LIFETIME)
            user = get_user_model().objects.get(pk=payload["uid"], is_active=True, is_staff=True)
            if not constant_time_compare(user.get_session_auth_hash(), payload["auth"]):
                return error("Invalid token", 401)
        except (signing.BadSignature, get_user_model().DoesNotExist, KeyError, ValueError, TypeError):
            return error("Invalid or expired token", 401)
        return view(request, *args, **kwargs)
    return wrapped


def fetch_json(base, path):
    response = requests.get(base + path, headers={"X-API-Key": settings.FRAUD_API_KEY},
                            timeout=(2, 4), allow_redirects=False)
    if response.status_code != 200:
        raise requests.HTTPError("Upstream unavailable")
    return response.json()


@never_cache
@require_GET
@mobile_required
def dashboard_mobile(request):
    paths = {"health": "/health", "statistics": "/v1/statistics", "budget": "/v1/budget",
             "transactions": "/v1/transactions?limit=100", "model": "/v1/model-info"}
    data, errors = {}, []
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {name: executor.submit(fetch_json, settings.FRAUD_API_URL, path)
                   for name, path in paths.items()}
        for name, future in futures.items():
            try:
                data[name] = future.result()
            except (requests.RequestException, ValueError):
                errors.append(name)
    return JsonResponse({"data": data, "errors": errors}, status=503 if len(errors) == len(paths) else 200)


@never_cache
@require_GET
@mobile_required
def audit_mobile(request):
    try:
        data = fetch_json(os.getenv("FRAUD_AUDIT_URL", "http://127.0.0.1:5001").rstrip("/"), "/v1/audit")
        if not isinstance(data, dict) or "model_audit" not in data:
            raise ValueError("Invalid audit")
    except (requests.RequestException, ValueError):
        return error("Audit service unavailable", 503)
    return JsonResponse(data)


@never_cache
@require_GET
@mobile_required
def sparkov_audit_mobile(request):
    try:
        data = fetch_json(
            os.getenv(
                "FRAUD_AUDIT_URL",
                "http://127.0.0.1:5001"
            ).rstrip("/"),
            "/v2/audit"
        )

        if (
            not isinstance(data, dict)
            or len(data.get("features", [])) != 6
            or data.get("model_name") !=
                "FraudGuard-Sparkov-LightGBM-6inputs"
        ):
            raise ValueError("Invalid audit")

    except (requests.RequestException, ValueError):
        return error("Audit service unavailable", 503)

    return JsonResponse(data)


@csrf_exempt
@never_cache
@require_POST
@mobile_required
def predict_mobile(request):
    if request.content_type != "application/json":
        return error("JSON required", 415)

    if len(request.body) > 4096:
        return error("Request too large", 413)

    fields = {
        "amount", "category", "hour",
        "day_of_week", "customer_age", "distance_band"
    }

    try:
        body = json.loads(request.body)

        if not isinstance(body, dict) or set(body) != fields:
            return error("Six inputs required", 400)

        response = requests.post(
            settings.FRAUD_API_URL.rstrip("/")
            + "/v3/predict?explain=true",
            headers={"X-API-Key": settings.FRAUD_API_KEY},
            json=body,
            timeout=(2, 8),
            allow_redirects=False
        )

        if response.status_code in (400, 422):
            return error("Invalid transaction", 422)

        if response.status_code != 200:
            return error("Prediction unavailable", 503)

        result = response.json()

        if not isinstance(result, dict):
            return error("Invalid prediction", 503)

        return JsonResponse(result)

    except ValueError:
        return error("Invalid JSON or response", 400)

    except requests.RequestException:
        return error("Prediction unavailable", 503)
