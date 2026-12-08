from concurrent.futures import ThreadPoolExecutor
import requests
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

@login_required
@never_cache
def dashboard(request):
    return render(request, "dashboard.html")


def fetch(path):
    response = requests.get(settings.FRAUD_API_URL + path, headers={"X-API-Key": settings.FRAUD_API_KEY}, timeout=(2, 4))
    response.raise_for_status()
    return response.json()

@login_required
@never_cache
@require_GET
def dashboard_data(request):
    paths = {"health": "/health", "statistics": "/v1/statistics", "budget": "/v1/budget", "transactions": "/v1/transactions?limit=100", "model": "/v1/model-info"}
    data, errors = {}, []
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {name: executor.submit(fetch, path) for name, path in paths.items()}
        for name, future in futures.items():
            try:
                data[name] = future.result()
            except (requests.RequestException, ValueError):
                errors.append(name)
    return JsonResponse({"data": data, "errors": errors}, status=503 if len(errors) == len(paths) else 200)
