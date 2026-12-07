"""Admin configuration for documents app."""

from django.contrib import admin
from .models import Document, FamilyMember, Notification, ReminderLog, RenewalHistory


@admin.register(FamilyMember)
class FamilyMemberAdmin(admin.ModelAdmin):
    list_display = ('name', 'relationship', 'user', 'email', 'created_at')
    list_filter = ('relationship',)
    search_fields = ('name', 'email', 'user__username')


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'user', 'family_member', 'expiry_date', 'created_at')
    list_filter = ('category',)
    search_fields = ('title', 'document_number', 'user__username')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'notification_type', 'user', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read')
    search_fields = ('title', 'message', 'user__username')


@admin.register(ReminderLog)
class ReminderLogAdmin(admin.ModelAdmin):
    list_display = (
        'document',
        'recipient_email',
        'reminder_days_before',
        'scheduled_for_expiry_date',
        'status',
        'sent_at',
    )
    list_filter = ('status', 'reminder_days_before')


@admin.register(RenewalHistory)
class RenewalHistoryAdmin(admin.ModelAdmin):
    list_display = ('document', 'user', 'previous_expiry_date', 'new_expiry_date', 'renewal_date')
    list_filter = ('renewal_date',)
