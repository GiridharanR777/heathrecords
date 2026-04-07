from django.contrib import admin

from .models import (
    AuditLog,
    FamilyLink,
    MedicalRecord,
    PatientDoctorConsent,
    RecordAccessLog,
    ShareAccessLink,
)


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


@admin.register(RecordAccessLog)
class RecordAccessLogAdmin(admin.ModelAdmin):
    list_display = ("doctor", "patient", "accessed_at")
    list_filter = ("accessed_at",)
    search_fields = ("doctor__username", "patient__username")
    readonly_fields = ("accessed_at",)


@admin.register(ShareAccessLink)
class ShareAccessLinkAdmin(admin.ModelAdmin):
    list_display = ("record", "patient", "doctor", "expires_at", "is_active", "created_at")
    list_filter = ("is_active",)


@admin.register(FamilyLink)
class FamilyLinkAdmin(admin.ModelAdmin):
    list_display = ("user", "related_user", "relation", "created_at")
    search_fields = ("user__username", "related_user__username", "relation")
