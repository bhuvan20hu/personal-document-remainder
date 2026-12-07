"""Database models for FamilyMember, Document, Notification, ReminderLog, and RenewalHistory."""

import os
import re
import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .expiry import (
    STATUS_META,
    compute_expiry_status,
    compute_remaining_days,
    format_remaining_days,
)
from .storage import PrivateDocumentStorage
from .validators import validate_document_file

private_document_storage = PrivateDocumentStorage()


def document_upload_path(instance, filename: str) -> str:
    """Store uploaded file under user-scoped directory with unguessable UUID prefix."""
    base, ext = os.path.splitext(os.path.basename(filename))
    safe_base = re.sub(r'[^A-Za-z0-9_.-]+', '_', base)[:60] or 'document'
    ext = ext.lower()
    user_part = f"user_{instance.user_id or 'unassigned'}"
    return f"{user_part}/{uuid.uuid4().hex}_{safe_base}{ext}"


class FamilyMember(models.Model):
    """Family member belonging to a user account for shared document tracking."""

    RELATIONSHIP_CHOICES = [
        ('self', 'Self'),
        ('spouse', 'Spouse'),
        ('father', 'Father'),
        ('mother', 'Mother'),
        ('child', 'Child'),
        ('sibling', 'Sibling'),
        ('other', 'Other'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='family_members',
    )
    name = models.CharField(max_length=120)
    relationship = models.CharField(
        max_length=30,
        choices=RELATIONSHIP_CHOICES,
        default='other',
    )
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['user', 'name']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'name', 'relationship'],
                name='unique_family_member_per_user',
            )
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_relationship_display()})"


class Document(models.Model):
    """Personal or family document with dynamic expiry tracking and private file storage."""

    CATEGORY_CHOICES = [
        ('driving_licence', 'Driving Licence'),
        ('vehicle_insurance', 'Vehicle Insurance'),
        ('vehicle_rc', 'Vehicle Registration Certificate (RC)'),
        ('passport', 'Passport'),
        ('aadhaar_card', 'Aadhaar Card'),
        ('pan_card', 'PAN Card'),
        ('educational_certificates', 'Educational Certificates'),
        ('other', 'Other Documents'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='documents',
    )
    family_member = models.ForeignKey(
        FamilyMember,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='documents',
    )
    title = models.CharField(max_length=180, verbose_name='Document Name')
    category = models.CharField(
        max_length=40,
        choices=CATEGORY_CHOICES,
        default='other',
        db_index=True,
    )
    document_number = models.CharField(max_length=100, blank=True)
    issue_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True, db_index=True)
    document_file = models.FileField(
        storage=private_document_storage,
        upload_to=document_upload_path,
        validators=[validate_document_file],
        blank=True,
        null=True,
    )
    original_filename = models.CharField(max_length=255, blank=True)
    file_size = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['expiry_date', '-created_at']
        indexes = [
            models.Index(fields=['user', 'expiry_date']),
            models.Index(fields=['user', 'category']),
            models.Index(fields=['user', '-created_at']),
        ]

    @property
    def remaining_days(self):
        return compute_remaining_days(self.expiry_date)

    @property
    def expiry_status(self) -> str:
        return compute_expiry_status(self.expiry_date)

    @property
    def expiry_status_label(self) -> str:
        return STATUS_META[self.expiry_status]['label']

    @property
    def expiry_badge_class(self) -> str:
        return STATUS_META[self.expiry_status]['css_class']

    @property
    def remaining_days_display(self) -> str:
        return format_remaining_days(self.remaining_days)

    @property
    def owner_display(self) -> str:
        if self.family_member:
            return f"{self.family_member.name} ({self.family_member.get_relationship_display()})"
        return f"{self.user.display_name} (Self)"

    @property
    def file_extension(self) -> str:
        name = self.original_filename or (self.document_file.name if self.document_file else '')
        return os.path.splitext(name)[1].lower()

    @property
    def is_image(self) -> bool:
        return self.file_extension in ('.jpg', '.jpeg', '.png')

    @property
    def is_pdf(self) -> bool:
        return self.file_extension == '.pdf'

    def __str__(self) -> str:
        return f"{self.title} ({self.get_category_display()})"


class Notification(models.Model):
    """In-app notification generated for reminders, urgent alerts, and expiry events."""

    TYPE_CHOICES = [
        ('upcoming', 'Upcoming Reminder'),
        ('urgent', 'Urgent Alert'),
        ('critical', 'Critical Alert'),
        ('expired', 'Expired Alert'),
        ('info', 'System Notification'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='notifications',
    )
    notification_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default='upcoming',
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    reminder_days_before = models.IntegerField(null=True, blank=True)
    scheduled_for_expiry_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'is_read', '-created_at']),
        ]

    def mark_as_read(self) -> None:
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=['is_read', 'read_at'])

    def __str__(self) -> str:
        return f"[{self.get_notification_type_display()}] {self.title}"


class ReminderLog(models.Model):
    """Audit log of automated expiry reminder emails to prevent duplicates and track failures."""

    STATUS_CHOICES = [
        ('sent', 'Sent'),
        ('failed', 'Failed'),
        ('skipped', 'Skipped'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reminder_logs',
    )
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='reminder_logs',
    )
    recipient_email = models.EmailField()
    reminder_days_before = models.IntegerField()
    scheduled_for_expiry_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='sent')
    error_message = models.TextField(blank=True)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-sent_at']
        indexes = [
            models.Index(fields=['document', 'reminder_days_before', 'scheduled_for_expiry_date']),
            models.Index(fields=['user', '-sent_at']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['document', 'reminder_days_before', 'scheduled_for_expiry_date'],
                condition=Q(status='sent'),
                name='unique_sent_reminder_per_expiry_cycle',
            )
        ]

    def __str__(self) -> str:
        return (
            f"{self.document.title} -> {self.recipient_email} "
            f"({self.reminder_days_before}d, {self.status})"
        )


class RenewalHistory(models.Model):
    """Historical record of document renewals with previous and new expiry dates."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='renewal_history',
    )
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='renewals',
    )
    previous_expiry_date = models.DateField(null=True, blank=True)
    new_expiry_date = models.DateField()
    renewal_date = models.DateField(default=timezone.localdate)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-renewal_date', '-created_at']
        verbose_name_plural = 'Renewal histories'
        indexes = [
            models.Index(fields=['user', '-renewal_date']),
            models.Index(fields=['document', '-renewal_date']),
        ]

    def __str__(self) -> str:
        return f"{self.document.title}: {self.previous_expiry_date} -> {self.new_expiry_date}"
