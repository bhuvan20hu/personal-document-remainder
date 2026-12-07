"""Admin configuration for accounts."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        'username',
        'email',
        'first_name',
        'last_name',
        'email_reminders_enabled',
        'is_staff',
    )
    fieldsets = BaseUserAdmin.fieldsets + (
        (
            'Contact & Notification Preferences',
            {
                'fields': (
                    'phone_number',
                    'email_reminders_enabled',
                    'in_app_notifications_enabled',
                    'remind_30_days',
                    'remind_15_days',
                    'remind_7_days',
                    'remind_1_day',
                    'remind_on_expiry',
                )
            },
        ),
    )
