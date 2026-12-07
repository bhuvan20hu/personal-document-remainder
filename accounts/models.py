"""Custom User model for Personal Document Reminder System."""

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Application user with personal contact info and reminder preferences."""

    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=20, blank=True)

    # Notification & reminder preferences
    email_reminders_enabled = models.BooleanField(default=True)
    in_app_notifications_enabled = models.BooleanField(default=True)
    remind_30_days = models.BooleanField(default=True)
    remind_15_days = models.BooleanField(default=True)
    remind_7_days = models.BooleanField(default=True)
    remind_1_day = models.BooleanField(default=True)
    remind_on_expiry = models.BooleanField(default=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['username']

    @property
    def display_name(self) -> str:
        full_name = self.get_full_name().strip()
        return full_name if full_name else self.username

    def get_enabled_reminder_days(self) -> list[int]:
        """Return the list of reminder offsets (in days before expiry) enabled by the user."""
        if not self.email_reminders_enabled:
            return []
        days = []
        if self.remind_30_days:
            days.append(30)
        if self.remind_15_days:
            days.append(15)
        if self.remind_7_days:
            days.append(7)
        if self.remind_1_day:
            days.append(1)
        if self.remind_on_expiry:
            days.append(0)
        return days

    def __str__(self) -> str:
        return f"{self.display_name} ({self.email})"
