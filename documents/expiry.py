"""Dynamic expiry calculation helpers based on current date."""

from datetime import date
from typing import Optional
from django.utils import timezone


STATUS_ACTIVE = 'active'
STATUS_EXPIRING_SOON = 'expiring_soon'
STATUS_URGENT = 'urgent'
STATUS_CRITICAL = 'critical'
STATUS_EXPIRED = 'expired'
STATUS_NO_EXPIRY = 'no_expiry'

STATUS_META = {
    STATUS_ACTIVE: {
        'label': 'Active',
        'css_class': 'badge-success',
        'priority': 4,
    },
    STATUS_EXPIRING_SOON: {
        'label': 'Expiring Soon',
        'css_class': 'badge-warning',
        'priority': 3,
    },
    STATUS_URGENT: {
        'label': 'Urgent',
        'css_class': 'badge-orange',
        'priority': 2,
    },
    STATUS_CRITICAL: {
        'label': 'Critical',
        'css_class': 'badge-danger',
        'priority': 1,
    },
    STATUS_EXPIRED: {
        'label': 'Expired',
        'css_class': 'badge-danger-dark',
        'priority': 0,
    },
    STATUS_NO_EXPIRY: {
        'label': 'No Expiry Date',
        'css_class': 'badge-neutral',
        'priority': 5,
    },
}


def compute_remaining_days(expiry_date: Optional[date], today: Optional[date] = None) -> Optional[int]:
    """Return signed day delta between expiry_date and today, or None if no expiry_date."""
    if expiry_date is None:
        return None
    ref_date = today or timezone.localdate()
    return (expiry_date - ref_date).days


def compute_expiry_status(expiry_date: Optional[date], today: Optional[date] = None) -> str:
    """
    Compute live status code from expiry_date and current date:
    - None: 'no_expiry'
    - < 0 days: 'expired'
    - 0-1 days: 'critical'
    - 2-7 days: 'urgent'
    - 8-30 days: 'expiring_soon'
    - > 30 days: 'active'
    """
    days = compute_remaining_days(expiry_date, today=today)
    if days is None:
        return STATUS_NO_EXPIRY
    if days < 0:
        return STATUS_EXPIRED
    if days <= 1:
        return STATUS_CRITICAL
    if days <= 7:
        return STATUS_URGENT
    if days <= 30:
        return STATUS_EXPIRING_SOON
    return STATUS_ACTIVE


def format_remaining_days(days: Optional[int]) -> str:
    """Human-readable remaining days string."""
    if days is None:
        return 'No Expiry Date'
    if days < 0:
        overdue = abs(days)
        unit = 'day' if overdue == 1 else 'days'
        return f'Expired {overdue} {unit} ago'
    if days == 0:
        return 'Expires today'
    if days == 1:
        return '1 day left'
    return f'{days} days left'
