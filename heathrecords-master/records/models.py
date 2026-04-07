from django.conf import settings
from django.db import models
from django.utils import timezone


class MedicalRecord(models.Model):
    class RecordType(models.TextChoices):
        DISEASE = "disease", "Disease"
        REPORT = "report", "Report"
        PRESCRIPTION = "prescription", "Prescription"

    class Status(models.TextChoices):
        UNVERIFIED = "UNVERIFIED", "Unverified"
        VERIFIED = "VERIFIED", "Verified"

    class Source(models.TextChoices):
        SELF = "SELF", "Self-reported"
        UPLOAD = "UPLOAD", "File upload"
        DOCTOR = "DOCTOR", "Doctor"

    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="medical_records",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="created_medical_records",
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=200)
    hospital_name = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    record_type = models.CharField(max_length=20, choices=RecordType.choices)
    file = models.FileField(upload_to="records/%Y/%m/", blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UNVERIFIED,
    )
    source = models.CharField(max_length=20, choices=Source.choices)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="verified_medical_records",
        null=True,
        blank=True,
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    parent_record = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="versions",
    )
    version_number = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title


class PatientDoctorConsent(models.Model):
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="doctor_consents",
    )
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="patient_consents",
    )
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("patient", "doctor")
        ordering = ["-granted_at"]

    def __str__(self) -> str:
        return f"{self.patient} -> {self.doctor}"


class AuditLog(models.Model):
    class Action(models.TextChoices):
        CREATED = "CREATED", "Created"
        UPDATED = "UPDATED", "Updated"
        VERIFIED = "VERIFIED", "Verified"
        CONSENT_GRANTED = "CONSENT_GRANTED", "Consent granted"
        CONSENT_REVOKED = "CONSENT_REVOKED", "Consent revoked"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    record = models.ForeignKey(
        MedicalRecord,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=32, choices=Action.choices)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.action} by {self.actor_id}"


class ShareAccessLink(models.Model):
    record = models.ForeignKey(
        MedicalRecord,
        on_delete=models.CASCADE,
        related_name="share_links",
    )
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="generated_share_links",
    )
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_share_links",
    )
    token = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    def __str__(self) -> str:
        return f"Link {self.token[:8]}... for {self.record_id}"


class HealthProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="health_profile"
    )
    blood_group = models.CharField(max_length=10, blank=True)
    allergies = models.TextField(blank=True, help_text="List of known allergies")
    critical_conditions = models.TextField(blank=True, help_text="List of critical conditions")

    def __str__(self) -> str:
        return f"{self.user.get_username()}'s Health Profile"


class RecordAccessLog(models.Model):
    """Tracks when a doctor accessed a patient's records (views, shared links)."""

    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="record_access_logs_as_doctor",
    )
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="record_access_logs_as_patient",
    )
    accessed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-accessed_at"]
        indexes = [
            models.Index(fields=["patient", "-accessed_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.doctor_id} -> {self.patient_id} @ {self.accessed_at}"


class DoctorNote(models.Model):
    record = models.ForeignKey(
        MedicalRecord,
        on_delete=models.CASCADE,
        related_name="doctor_notes"
    )
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="authored_notes"
    )
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Note by {self.doctor.get_username()} on {self.record.title}"


class TemporaryGlobalLink(models.Model):
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="global_share_links"
    )
    token = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    def __str__(self) -> str:
        return f"Global Link for {self.patient.get_username()}"


class FamilyLink(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="family_links",
    )
    related_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="family_member",
    )
    relation = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = ("user", "related_user")

    def __str__(self) -> str:
        return f"{self.user_id} -> {self.related_user_id} ({self.relation})"
