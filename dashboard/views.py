"""Dashboard app reserved for future routing; main dashboards live in ``records``."""

from django.shortcuts import redirect


def home(request):
    return redirect("records:home")
