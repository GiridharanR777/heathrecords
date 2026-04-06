from django.contrib import admin

from .models import AuditLog, MedicalRecord, PatientDoctorConsent, ShareAccessLink


@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "patient",
        "record_type",
        "status",
        "source",
        "created_at",
        "verified_by",
        "verified_at",
        "version_number",
    )
    list_filter = ("record_type", "status", "source")


@admin.register(PatientDoctorConsent)
class PatientDoctorConsentAdmin(admin.ModelAdmin):
    list_display = ("patient", "doctor", "granted_at")
    search_fields = ("patient__username", "doctor__username")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "actor", "record", "created_at")
    list_filter = ("action",)


@admin.register(ShareAccessLink)
class ShareAccessLinkAdmin(admin.ModelAdmin):
    list_display = ("record", "patient", "doctor", "expires_at", "is_active", "created_at")
    list_filter = ("is_active",)
