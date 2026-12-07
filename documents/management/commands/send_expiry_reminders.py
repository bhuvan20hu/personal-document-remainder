"""Daily scheduled management command to send document expiry email & in-app reminders."""

from datetime import date, timedelta
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError
from django.template.loader import render_to_string
from django.utils import timezone

from documents.models import Document, Notification, ReminderLog

REMINDER_SCHEDULE_DAYS = (30, 15, 7, 1, 0)


def _notification_type_for_days(days_left: int) -> str:
    if days_left < 0:
        return 'expired'
    if days_left <= 1:
        return 'critical'
    if days_left <= 7:
        return 'urgent'
    return 'upcoming'


def _remaining_phrase(days_left: int) -> str:
    if days_left == 0:
        return 'today'
    if days_left == 1:
        return 'in 1 day'
    return f'in {days_left} days'


def process_expiry_reminders(reference_date: date | None = None, dry_run: bool = False) -> dict:
    """
    Check all documents with expiry dates and send scheduled reminders for 30, 15, 7, 1, and 0 days.
    Returns summary counters for logging and tests.
    """
    today = reference_date or timezone.localdate()
    target_dates = [today + timedelta(days=offset) for offset in REMINDER_SCHEDULE_DAYS]
    yesterday = today - timedelta(days=1)

    stats = {
        'checked': 0,
        'emails_sent': 0,
        'emails_failed': 0,
        'emails_skipped_duplicate': 0,
        'emails_skipped_disabled': 0,
        'notifications_created': 0,
    }

    # 1. Process scheduled reminder dates (30, 15, 7, 1, 0 days before expiry)
    scheduled_docs = (
        Document.objects.filter(expiry_date__in=target_dates)
        .select_related('user', 'family_member')
        .order_by('expiry_date', 'id')
    )

    for doc in scheduled_docs:
        stats['checked'] += 1
        user = doc.user
        days_left = (doc.expiry_date - today).days

        # In-app notification (independent of email preference, honors in_app_notifications_enabled)
        if user.in_app_notifications_enabled:
            notif_exists = Notification.objects.filter(
                user=user,
                document=doc,
                reminder_days_before=days_left,
                scheduled_for_expiry_date=doc.expiry_date,
            ).exists()
            if not notif_exists and not dry_run:
                phrase = _remaining_phrase(days_left)
                Notification.objects.create(
                    user=user,
                    document=doc,
                    notification_type=_notification_type_for_days(days_left),
                    title=f"{doc.title} expires {phrase}",
                    message=(
                        f"{doc.title} ({doc.get_category_display()}) for {doc.owner_display} "
                        f"expires on {doc.expiry_date.strftime('%d %B %Y')} ({phrase}). "
                        f"Please renew it before expiry."
                    ),
                    reminder_days_before=days_left,
                    scheduled_for_expiry_date=doc.expiry_date,
                )
                stats['notifications_created'] += 1

        # Email reminder checks
        enabled_days = user.get_enabled_reminder_days()
        if not user.email or days_left not in enabled_days:
            stats['emails_skipped_disabled'] += 1
            continue

        already_sent = ReminderLog.objects.filter(
            document=doc,
            reminder_days_before=days_left,
            scheduled_for_expiry_date=doc.expiry_date,
            status='sent',
        ).exists()
        if already_sent:
            stats['emails_skipped_duplicate'] += 1
            continue

        if dry_run:
            stats['emails_sent'] += 1
            continue

        context = {
            'user_name': user.display_name,
            'document': doc,
            'category_name': doc.get_category_display(),
            'owner_name': doc.owner_display,
            'expiry_date_formatted': doc.expiry_date.strftime('%d %B %Y'),
            'remaining_days': days_left,
            'remaining_phrase': _remaining_phrase(days_left),
            'site_url': getattr(settings, 'SITE_URL', 'http://127.0.0.1:8000'),
        }

        subject = 'Important Document Expiry Reminder'
        text_body = render_to_string('emails/expiry_reminder.txt', context)
        html_body = render_to_string('emails/expiry_reminder.html', context)

        try:
            email_msg = EmailMultiAlternatives(
                subject=subject,
                body=text_body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[user.email],
            )
            email_msg.attach_alternative(html_body, 'text/html')
            email_msg.send(fail_silently=False)

            ReminderLog.objects.create(
                user=user,
                document=doc,
                recipient_email=user.email,
                reminder_days_before=days_left,
                scheduled_for_expiry_date=doc.expiry_date,
                status='sent',
            )
            stats['emails_sent'] += 1
        except (Exception, IntegrityError) as exc:
            ReminderLog.objects.create(
                user=user,
                document=doc,
                recipient_email=user.email,
                reminder_days_before=days_left,
                scheduled_for_expiry_date=doc.expiry_date,
                status='failed',
                error_message=str(exc),
            )
            stats['emails_failed'] += 1

    # 2. Generate in-app alert for newly expired documents (expired yesterday)
    newly_expired_docs = (
        Document.objects.filter(expiry_date=yesterday)
        .select_related('user', 'family_member')
    )
    for doc in newly_expired_docs:
        if not doc.user.in_app_notifications_enabled:
            continue
        exists = Notification.objects.filter(
            user=doc.user,
            document=doc,
            notification_type='expired',
            scheduled_for_expiry_date=doc.expiry_date,
        ).exists()
        if not exists and not dry_run:
            Notification.objects.create(
                user=doc.user,
                document=doc,
                notification_type='expired',
                title=f"{doc.title} has expired",
                message=(
                    f"{doc.title} ({doc.get_category_display()}) expired on "
                    f"{doc.expiry_date.strftime('%d %B %Y')}. Please renew and update its expiry date."
                ),
                reminder_days_before=-1,
                scheduled_for_expiry_date=doc.expiry_date,
            )
            stats['notifications_created'] += 1

    return stats


class Command(BaseCommand):
    help = 'Send scheduled document expiry email reminders (30, 15, 7, 1, and 0 days before expiry).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--date',
            type=str,
            help='Optional reference date in YYYY-MM-DD format (defaults to today).',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Evaluate matching documents without sending emails or writing logs.',
        )

    def handle(self, *args, **options):
        ref_date = None
        if options.get('date'):
            try:
                ref_date = date.fromisoformat(options['date'])
            except ValueError as exc:
                raise CommandError('Invalid --date format. Use YYYY-MM-DD.') from exc

        dry_run = bool(options.get('dry_run'))
        stats = process_expiry_reminders(reference_date=ref_date, dry_run=dry_run)

        prefix = '[DRY RUN] ' if dry_run else ''
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix}Expiry reminder check complete: "
                f"checked={stats['checked']}, "
                f"sent={stats['emails_sent']}, "
                f"failed={stats['emails_failed']}, "
                f"skipped_duplicate={stats['emails_skipped_duplicate']}, "
                f"skipped_disabled={stats['emails_skipped_disabled']}, "
                f"notifications_created={stats['notifications_created']}"
            )
        )
