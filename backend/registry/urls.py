"""Routes under /api/."""
from django.urls import path

from registry import views

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="health"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/me/", views.MeView.as_view(), name="me"),
    path("properties/", views.PropertyListView.as_view(), name="property-list"),
    path("properties/<int:property_id>/", views.PropertyDetailView.as_view(), name="property-detail"),
    path("properties/<int:property_id>/units/", views.PropertyUnitsView.as_view(), name="property-units"),
    path("fee-schedule/", views.FeeScheduleView.as_view(), name="fee-schedule"),
    path("fees/<int:fee_id>/payments/", views.FeePaymentView.as_view(), name="fee-payments"),
    path("import/", views.ImportView.as_view(), name="import"),
]
