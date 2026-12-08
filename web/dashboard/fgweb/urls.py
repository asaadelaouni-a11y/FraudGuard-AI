from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path
from . import views, audit
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("data/", views.dashboard_data, name="dashboard_data"),
    path("audit/", audit.audit_page, name="audit"),
    path("login/", auth.LoginView.as_view(), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
]
