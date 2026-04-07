from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect

from accounts.models import Profile


def role_required(*allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("accounts:login")
            profile = getattr(request.user, "profile", None)
            if profile is None or profile.role not in allowed_roles:
                messages.error(request, "You do not have access to this page.")
                return redirect("records:home")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


patient_required = role_required(Profile.Role.PATIENT)
doctor_required = role_required(Profile.Role.DOCTOR)
