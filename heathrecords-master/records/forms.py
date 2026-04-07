from django import forms
from django.contrib.auth import get_user_model

from accounts.models import Profile

from .models import DoctorNote, FamilyLink, HealthProfile, MedicalRecord


class PatientRecordForm(forms.ModelForm):
    """Collects structured fields; stored in description for the MVP model."""

    disease = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))
    medications = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))
    allergies = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))
    notes = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}))

    class Meta:
        model = MedicalRecord
        fields = ("title", "hospital_name", "record_type", "file")
        widgets = {
            "title": forms.TextInput(attrs={"class": "input-wide"}),
            "hospital_name": forms.TextInput(attrs={"placeholder": "Hospital / Clinic name"}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.description:
            section_map = {
                "Disease:": "disease",
                "Medications:": "medications",
                "Allergies:": "allergies",
                "Notes:": "notes",
            }
            for chunk in self.instance.description.split("\n\n"):
                for label, field_name in section_map.items():
                    if chunk.startswith(label):
                        self.fields[field_name].initial = chunk.replace(label, "", 1).strip()
        if self.instance and self.instance.pk and self.instance.status == MedicalRecord.Status.VERIFIED:
            for field in self.fields.values():
                field.disabled = True

    def clean(self):
        cleaned_data = super().clean()
        if self.instance and self.instance.pk and self.instance.status == MedicalRecord.Status.VERIFIED:
            raise forms.ValidationError("Verified records cannot be edited.")
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        parts = []
        if self.cleaned_data.get("disease"):
            parts.append(f"Disease:\n{self.cleaned_data['disease'].strip()}")
        if self.cleaned_data.get("medications"):
            parts.append(f"Medications:\n{self.cleaned_data['medications'].strip()}")
        if self.cleaned_data.get("allergies"):
            parts.append(f"Allergies:\n{self.cleaned_data['allergies'].strip()}")
        if self.cleaned_data.get("notes"):
            parts.append(f"Notes:\n{self.cleaned_data['notes'].strip()}")
        instance.description = "\n\n".join(parts)
        instance.patient = self.user
        instance.source = (
            MedicalRecord.Source.UPLOAD
            if self.cleaned_data.get("file")
            else MedicalRecord.Source.SELF
        )
        if commit:
            instance.save()
        return instance


class ShareLinkForm(forms.Form):
    record = forms.ModelChoiceField(queryset=MedicalRecord.objects.none())
    doctor = forms.ModelChoiceField(queryset=get_user_model().objects.none())
    expires_in_hours = forms.IntegerField(min_value=1, max_value=168, initial=24)

    def __init__(self, *args, **kwargs):
        patient = kwargs.pop("patient")
        super().__init__(*args, **kwargs)
        self.fields["record"].queryset = MedicalRecord.objects.filter(patient=patient)
        self.fields["doctor"].queryset = get_user_model().objects.filter(
            profile__role=Profile.Role.DOCTOR
        )


class HealthProfileForm(forms.ModelForm):
    class Meta:
        model = HealthProfile
        fields = ("blood_group", "allergies", "critical_conditions")
        widgets = {
            "allergies": forms.Textarea(attrs={"rows": 3}),
            "critical_conditions": forms.Textarea(attrs={"rows": 3}),
        }


class DoctorNoteForm(forms.ModelForm):
    class Meta:
        model = DoctorNote
        fields = ("note",)
        widgets = {
            "note": forms.Textarea(attrs={"rows": 3, "placeholder": "Add your note here..."}),
        }


class FamilyLinkForm(forms.ModelForm):
    class Meta:
        model = FamilyLink
        fields = ("related_user", "relation")

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user")
        super().__init__(*args, **kwargs)
        self.fields["related_user"].queryset = get_user_model().objects.filter(
            profile__role=Profile.Role.PATIENT
        ).exclude(pk=user.pk)
