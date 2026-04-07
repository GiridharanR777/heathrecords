from django.contrib import admin

from .models import Profile, OTP


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "is_verified_doctor")
    list_filter = ("role", "is_verified_doctor")
    search_fields = ("user__username", "user__email")


admin.site.register(OTP)
