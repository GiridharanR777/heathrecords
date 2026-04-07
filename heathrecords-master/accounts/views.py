import random
from django.contrib import messages
from django.contrib.auth import login, get_user_model
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone

from .forms import RegisterForm
from .models import OTP, Profile


def register(request):
    if request.user.is_authenticated:
        return redirect("records:home")
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            
            # Generate OTP
            code = str(random.randint(100000, 999999))
            OTP.objects.create(
                user=user,
                code=code,
                expires_at=timezone.now() + timezone.timedelta(minutes=10)
            )
            
            # Send Email
            send_mail(
                "Your OTP Code",
                f"Your OTP code is: {code}. It will expire in 10 minutes.",
                "noreply@medicalcmr.com",
                [user.email],
                fail_silently=False,
            )
            
            messages.info(request, "An OTP has been sent to your email. Please verify.")
            return redirect("accounts:verify_otp", user_id=user.id)
    else:
        form = RegisterForm()
    return render(request, "accounts/register.html", {"form": form})


def verify_otp(request, user_id):
    User = get_user_model()
    user = get_object_or_404(User, id=user_id)
    
    if user.is_active:
        return redirect("records:home")
        
    if request.method == "POST":
        code = request.POST.get("otp")
        try:
            otp_obj = OTP.objects.get(user=user, code=code)
            if not otp_obj.is_expired():
                otp_obj.delete()
                
                if user.profile.role == Profile.Role.DOCTOR:
                    messages.success(request, "Email verified successfully! Please wait for an admin to verify your account before logging in.")
                    return redirect("accounts:login")
                else:
                    user.is_active = True
                    user.save()
                    login(request, user)
                    messages.success(request, "Account verified & activated successfully.")
                    return redirect("records:home")
            else:
                messages.error(request, "OTP has expired. Please contact support.")
        except OTP.DoesNotExist:
            messages.error(request, "Invalid OTP.")
            
    return render(request, "accounts/verify_otp.html", {"user_id": user_id})


class AppLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def form_valid(self, form):
        user = form.get_user()
        if hasattr(user, 'profile') and user.profile.role == Profile.Role.DOCTOR:
            if not user.profile.is_verified_doctor:
                messages.error(self.request, "Your doctor account is pending admin verification.")
                return redirect("accounts:login")
        return super().form_valid(form)


class AppLogoutView(LogoutView):
    next_page = reverse_lazy("accounts:login")


@login_required
def profile_view(request):
    from records.models import MedicalRecord
    from .forms import ProfileUpdateForm
    stats = {}
    if request.user.profile.role == Profile.Role.PATIENT:
        stats['total_records'] = MedicalRecord.objects.filter(patient=request.user).count()
        stats['verified_records'] = MedicalRecord.objects.filter(patient=request.user, status=MedicalRecord.Status.VERIFIED).count()
    elif request.user.profile.role == Profile.Role.DOCTOR:
        stats['verified_records'] = MedicalRecord.objects.filter(verified_by=request.user).count()
        
    if request.method == "POST":
        form = ProfileUpdateForm(request.POST, instance=request.user.profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("accounts:profile")
    else:
        form = ProfileUpdateForm(instance=request.user.profile)
        
    return render(request, "accounts/profile.html", {"stats": stats, "form": form})
