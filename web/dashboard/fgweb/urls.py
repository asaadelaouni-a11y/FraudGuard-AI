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

# FraudGuard mobile API
from . import mobile_api
urlpatterns = [
    path("mobile/api/login/", mobile_api.login_mobile, name="mobile_login"),
    path("mobile/api/dashboard/", mobile_api.dashboard_mobile, name="mobile_dashboard"),
    path("mobile/api/audit/", mobile_api.audit_mobile, name="mobile_audit"),
] + urlpatterns

from .sparkov_demo import sparkov_demo

urlpatterns += [
    path("test-transaction/", sparkov_demo, name="sparkov_demo"),
]


from .audit import sparkov_audit_page

urlpatterns += [
    path(
        "audit/sparkov/",
        sparkov_audit_page,
        name="audit_sparkov"
    ),
]


urlpatterns += [
    path(
        "mobile/api/audit/sparkov/",
        mobile_api.sparkov_audit_mobile,
        name="mobile_sparkov_audit"
    ),
]


urlpatterns += [
    path(
        "mobile/api/predict/",
        mobile_api.predict_mobile,
        name="mobile_predict"
    ),
]
