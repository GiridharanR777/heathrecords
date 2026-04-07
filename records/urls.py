from django.urls import path

from . import views

app_name = "records"

urlpatterns = [
    path("", views.home_redirect, name="home"),
    path("patient/", views.patient_dashboard, name="patient_dashboard"),
    path("patient/records/new/", views.record_create, name="record_create"),
    path("patient/records/<int:pk>/edit/", views.record_edit, name="record_edit"),
    path("patient/consent/grant/<int:doctor_id>/", views.grant_consent, name="grant_consent"),
    path("patient/consent/revoke/<int:doctor_id>/", views.revoke_consent, name="revoke_consent"),
    path("patient/share-link/create/", views.create_share_link, name="create_share_link"),
    path("doctor/", views.doctor_dashboard, name="doctor_dashboard"),
    path("doctor/records/<int:pk>/verify/", views.record_verify, name="record_verify"),
    path("share/<str:token>/", views.access_share_link, name="access_share_link"),
    path("timeline/", views.timeline_view, name="timeline_view"),
    path("records/<int:pk>/", views.record_detail, name="record_detail"),
    path("emergency/<str:username>/", views.emergency_access, name="emergency_access"),
    path("global-share/create/", views.create_global_link, name="create_global_link"),
    path("global-share/<str:token>/", views.access_global_link, name="access_global_link"),
]
