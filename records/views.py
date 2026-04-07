import secrets
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts.decorators import doctor_required, patient_required
from accounts.models import Profile

from .forms import PatientRecordForm, ShareLinkForm, HealthProfileForm, DoctorNoteForm
from .models import AuditLog, MedicalRecord, PatientDoctorConsent, ShareAccessLink, HealthProfile, DoctorNote, TemporaryGlobalLink


def home_redirect(request):
    if not request.user.is_authenticated:
        return render(request, "records/landing_page.html")
        
    profile = getattr(request.user, "profile", None)
    if profile is None:
        messages.error(request, "Profile missing. Contact an administrator.")
        return redirect("accounts:login")
    if profile.role == Profile.Role.PATIENT:
        return redirect("records:patient_dashboard")
    if profile.role == Profile.Role.DOCTOR:
        return redirect("records:doctor_dashboard")
    return redirect("accounts:login")


@patient_required
def patient_dashboard(request):
    records = MedicalRecord.objects.filter(patient=request.user)
    search_query = request.GET.get("q", "").strip()
    record_type = request.GET.get("record_type", "").strip()
    status = request.GET.get("status", "").strip()

    if search_query:
        records = records.filter(title__icontains=search_query)
    if record_type:
        records = records.filter(record_type=record_type)
    if status:
        records = records.filter(status=status)

    doctors = Profile.objects.filter(role=Profile.Role.DOCTOR).select_related("user")
    consented_doctor_ids = set(
        PatientDoctorConsent.objects.filter(patient=request.user).values_list("doctor_id", flat=True)
    )
    root_records = MedicalRecord.objects.filter(patient=request.user, parent_record__isnull=True)
    total_records = root_records.count()
    total_versions = MedicalRecord.objects.filter(patient=request.user).count()
    verified_records = root_records.filter(status=MedicalRecord.Status.VERIFIED).count()
    unverified_records = root_records.filter(status=MedicalRecord.Status.UNVERIFIED).count()
    timeline_records = MedicalRecord.objects.filter(patient=request.user).order_by("-created_at")[:12]
    share_links = ShareAccessLink.objects.filter(patient=request.user).select_related("record", "doctor")[:10]

    share_links = ShareAccessLink.objects.filter(patient=request.user).select_related("record", "doctor")[:10]
    global_links = TemporaryGlobalLink.objects.filter(patient=request.user)[:10]

    health_profile, _ = HealthProfile.objects.get_or_create(user=request.user)

    if request.method == "POST" and "update_health" in request.POST:
        health_form = HealthProfileForm(request.POST, instance=health_profile)
        if health_form.is_valid():
            health_form.save()
            messages.success(request, "Health Profile updated.")
            return redirect("records:patient_dashboard")
    else:
        health_form = HealthProfileForm(instance=health_profile)

    share_form = ShareLinkForm(patient=request.user)
    return render(
        request,
        "records/patient_dashboard.html",
        {
            "records": records,
            "record_type_choices": MedicalRecord.RecordType.choices,
            "status_choices": MedicalRecord.Status.choices,
            "filters": {"q": search_query, "record_type": record_type, "status": status},
            "doctors": doctors,
            "consented_doctor_ids": consented_doctor_ids,
            "total_records": total_records,
            "total_versions": total_versions,
            "verified_records": verified_records,
            "unverified_records": unverified_records,
            "timeline_records": timeline_records,
            "timeline_records": timeline_records,
            "share_form": share_form,
            "share_links": share_links,
            "global_links": global_links,
            "health_form": health_form,
            "health_profile": health_profile,
        },
    )


@patient_required
@require_http_methods(["GET", "POST"])
def record_create(request):
    if request.method == "POST":
        form = PatientRecordForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            record = form.save()
            record.created_by = request.user
            record.save(update_fields=["created_by"])
            AuditLog.objects.create(
                actor=request.user,
                record=record,
                action=AuditLog.Action.CREATED,
                details=f"Record '{record.title}' created by patient.",
            )
            messages.success(request, "Medical record saved.")
            return redirect("records:patient_dashboard")
    else:
        form = PatientRecordForm(user=request.user)
    return render(request, "records/record_form.html", {"form": form})


@patient_required
@require_http_methods(["GET", "POST"])
def record_edit(request, pk):
    record = get_object_or_404(MedicalRecord, pk=pk, patient=request.user)
    if record.status == MedicalRecord.Status.VERIFIED:
        messages.error(request, "Verified records cannot be edited.")
        return redirect("records:patient_dashboard")
    if request.method == "POST":
        form = PatientRecordForm(request.POST, request.FILES, instance=record, user=request.user)
        if form.is_valid():
            updated = form.save(commit=False)
            # Phase 3 versioning: preserve existing record and append a new version.
            updated.pk = None
            updated.parent_record = record.parent_record or record
            updated.version_number = record.version_number + 1
            updated.status = MedicalRecord.Status.UNVERIFIED
            updated.verified_by = None
            updated.verified_at = None
            updated.created_by = request.user
            updated.save()
            AuditLog.objects.create(
                actor=request.user,
                record=updated,
                action=AuditLog.Action.UPDATED,
                details=f"Record '{updated.title}' updated by patient as version {updated.version_number}.",
            )
            messages.success(request, f"New version created (v{updated.version_number}).")
            return redirect("records:patient_dashboard")
    else:
        form = PatientRecordForm(instance=record, user=request.user)
    return render(request, "records/record_form.html", {"form": form, "edit_mode": True})


@patient_required
@require_http_methods(["POST"])
def grant_consent(request, doctor_id):
    doctor = get_object_or_404(Profile, user_id=doctor_id, role=Profile.Role.DOCTOR)
    consent, created = PatientDoctorConsent.objects.get_or_create(
        patient=request.user,
        doctor=doctor.user,
    )
    if created:
        AuditLog.objects.create(
            actor=request.user,
            action=AuditLog.Action.CONSENT_GRANTED,
            details=f"Consent granted to doctor '{doctor.user.username}'.",
        )
        messages.success(request, f"Access granted to Dr. {doctor.user.username}.")
    else:
        messages.info(request, f"Dr. {doctor.user.username} already has access.")
    return redirect("records:patient_dashboard")


@patient_required
@require_http_methods(["POST"])
def revoke_consent(request, doctor_id):
    doctor = get_object_or_404(Profile, user_id=doctor_id, role=Profile.Role.DOCTOR)
    deleted, _ = PatientDoctorConsent.objects.filter(
        patient=request.user, doctor=doctor.user
    ).delete()
    if deleted:
        AuditLog.objects.create(
            actor=request.user,
            action=AuditLog.Action.CONSENT_REVOKED,
            details=f"Consent revoked for doctor '{doctor.user.username}'.",
        )
        messages.success(request, f"Access revoked from Dr. {doctor.user.username}.")
    else:
        messages.info(request, f"No active access found for Dr. {doctor.user.username}.")
    return redirect("records:patient_dashboard")


@patient_required
@require_http_methods(["POST"])
def create_share_link(request):
    form = ShareLinkForm(request.POST, patient=request.user)
    if not form.is_valid():
        messages.error(request, "Could not create share link. Check the inputs.")
        return redirect("records:patient_dashboard")

    record = form.cleaned_data["record"]
    doctor = form.cleaned_data["doctor"]
    expires_in_hours = form.cleaned_data["expires_in_hours"]

    if not PatientDoctorConsent.objects.filter(patient=request.user, doctor=doctor).exists():
        messages.error(request, "Doctor must be consented before creating a secure link.")
        return redirect("records:patient_dashboard")

    link = ShareAccessLink.objects.create(
        record=record,
        patient=request.user,
        doctor=doctor,
        token=secrets.token_urlsafe(24),
        expires_at=timezone.now() + timedelta(hours=expires_in_hours),
    )
    AuditLog.objects.create(
        actor=request.user,
        record=record,
        action=AuditLog.Action.UPDATED,
        details=f"Temporary access link created for doctor '{doctor.username}'.",
    )
    absolute_url = request.build_absolute_uri(
        reverse("records:access_share_link", kwargs={"token": link.token})
    )
    messages.success(request, f"Secure link created: {absolute_url}")
    return redirect("records:patient_dashboard")


@doctor_required
def doctor_dashboard(request):
    allowed_patient_ids = PatientDoctorConsent.objects.filter(doctor=request.user).values_list(
        "patient_id", flat=True
    )
    records = MedicalRecord.objects.select_related("patient").filter(patient_id__in=allowed_patient_ids)
    search_query = request.GET.get("q", "").strip()
    record_type = request.GET.get("record_type", "").strip()
    status = request.GET.get("status", "").strip()
    if search_query:
        records = records.filter(
            Q(title__icontains=search_query) | 
            Q(patient__username__icontains=search_query) |
            Q(patient__first_name__icontains=search_query) |
            Q(patient__last_name__icontains=search_query)
        )
    if record_type:
        records = records.filter(record_type=record_type)
    if status:
        records = records.filter(status=status)
    total_records = records.count()
    verified_records = records.filter(status=MedicalRecord.Status.VERIFIED).count()
    unverified_records = records.filter(status=MedicalRecord.Status.UNVERIFIED).count()
    timeline_records = records.order_by("-created_at")[:12]
    return render(
        request,
        "records/doctor_dashboard.html",
        {
            "records": records,
            "record_type_choices": MedicalRecord.RecordType.choices,
            "status_choices": MedicalRecord.Status.choices,
            "filters": {"q": search_query, "record_type": record_type, "status": status},
            "total_records": total_records,
            "verified_records": verified_records,
            "unverified_records": unverified_records,
            "timeline_records": timeline_records,
        },
    )


@doctor_required
@require_http_methods(["POST"])
def record_verify(request, pk):
    allowed_patient_ids = PatientDoctorConsent.objects.filter(doctor=request.user).values_list(
        "patient_id", flat=True
    )
    record = get_object_or_404(MedicalRecord, pk=pk, patient_id__in=allowed_patient_ids)
    if record.status == MedicalRecord.Status.UNVERIFIED:
        record.status = MedicalRecord.Status.VERIFIED
        record.verified_by = request.user
        record.verified_at = timezone.now()
        record.save(update_fields=["status", "verified_by", "verified_at"])
        AuditLog.objects.create(
            actor=request.user,
            record=record,
            action=AuditLog.Action.VERIFIED,
            details=f"Record '{record.title}' verified.",
        )
        messages.success(request, f"Verified: {record.title}")
    else:
        messages.info(request, "Record was already verified.")
    return redirect("records:doctor_dashboard")


@doctor_required
def access_share_link(request, token):
    link = get_object_or_404(
        ShareAccessLink.objects.select_related("record", "patient", "doctor"),
        token=token,
        doctor=request.user,
        is_active=True,
    )
    if link.is_expired():
        link.is_active = False
        link.save(update_fields=["is_active"])
        messages.error(request, "This secure link has expired.")
        return redirect("records:doctor_dashboard")

    record = link.record
    root_record = record.parent_record or record
    versions = MedicalRecord.objects.filter(
        patient=record.patient
    ).filter(Q(pk=root_record.pk) | Q(parent_record=root_record)).order_by(
        "-version_number", "-created_at"
    )
    return render(
        request,
        "records/shared_record.html",
        {"record": record, "link": link, "versions": versions},
    )


@login_required
def timeline_view(request):
    records = MedicalRecord.objects.filter(patient=request.user).order_by("-created_at")
    return render(request, "records/timeline.html", {"records": records})


def emergency_access(request, username):
    user = get_object_or_404(Profile.objects.filter(role=Profile.Role.PATIENT).select_related("user"), user__username=username).user
    health_profile, _ = HealthProfile.objects.get_or_create(user=user)
    return render(request, "records/emergency_access.html", {"health_profile": health_profile, "patient": user})


@patient_required
@require_http_methods(["POST"])
def create_global_link(request):
    expires_in_hours = int(request.POST.get("expires_in_hours", 24))
    link = TemporaryGlobalLink.objects.create(
        patient=request.user,
        token=secrets.token_urlsafe(24),
        expires_at=timezone.now() + timedelta(hours=expires_in_hours)
    )
    messages.success(request, f"Global access link created successfully.")
    return redirect("records:patient_dashboard")


@doctor_required
def access_global_link(request, token):
    link = get_object_or_404(TemporaryGlobalLink, token=token)
    if link.is_expired():
        messages.error(request, "This global access link has expired.")
        return redirect("records:doctor_dashboard")
        
    records = MedicalRecord.objects.filter(patient=link.patient).order_by("-created_at")
    health_profile, _ = HealthProfile.objects.get_or_create(user=link.patient)
    return render(request, "records/global_shared_records.html", {"records": records, "patient": link.patient, "health_profile": health_profile})


@login_required
def record_detail(request, pk):
    record = get_object_or_404(MedicalRecord, pk=pk)
    
    # Check access logic
    is_patient = request.user == record.patient
    is_authorized_doctor = False
    if hasattr(request.user, 'profile') and request.user.profile.role == Profile.Role.DOCTOR:
        is_authorized_doctor = PatientDoctorConsent.objects.filter(patient=record.patient, doctor=request.user).exists()
        
    if not (is_patient or is_authorized_doctor):
        messages.error(request, "You do not have access to this record.")
        return redirect("records:home")
        
    notes = record.doctor_notes.all()
    
    if request.method == "POST" and is_authorized_doctor:
        form = DoctorNoteForm(request.POST)
        if form.is_valid():
            note = form.save(commit=False)
            note.record = record
            note.doctor = request.user
            note.save()
            messages.success(request, "Note added successfully.")
            return redirect("records:record_detail", pk=record.pk)
    else:
        form = DoctorNoteForm()
        
    return render(request, "records/record_detail.html", {"record": record, "notes": notes, "form": form, "is_doctor": is_authorized_doctor})
