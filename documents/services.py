"""Shared business logic for dashboard statistics, document filtering, and renewals."""

from datetime import date, timedelta
from typing import Optional

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from .expiry import (
    STATUS_ACTIVE,
    STATUS_CRITICAL,
    STATUS_EXPIRED,
    STATUS_EXPIRING_SOON,
    STATUS_NO_EXPIRY,
    STATUS_URGENT,
)
from .models import Document, FamilyMember, Notification, RenewalHistory


def status_q_filter(status_code: str, today: Optional[date] = None) -> Q:
    """Build a database-level Q filter matching dynamic expiry status rules."""
    ref = today or timezone.localdate()
    if status_code == STATUS_NO_EXPIRY:
        return Q(expiry_date__isnull=True)
    if status_code == STATUS_EXPIRED:
        return Q(expiry_date__lt=ref)
    if status_code == STATUS_CRITICAL:
        return Q(expiry_date__gte=ref, expiry_date__lte=ref + timedelta(days=1))
    if status_code == STATUS_URGENT:
        return Q(
            expiry_date__gte=ref + timedelta(days=2),
            expiry_date__lte=ref + timedelta(days=7),
        )
    if status_code == STATUS_EXPIRING_SOON:
        return Q(
            expiry_date__gte=ref + timedelta(days=8),
            expiry_date__lte=ref + timedelta(days=30),
        )
    if status_code == STATUS_ACTIVE:
        return Q(expiry_date__gt=ref + timedelta(days=30))
    return Q()


def filter_and_sort_documents(user, params: dict):
    """Apply search, category, status, family member filter, and sort order."""
    qs = Document.objects.filter(user=user).select_related('family_member')
    today = timezone.localdate()

    query = (params.get('q') or '').strip()
    if query:
        qs = qs.filter(
            Q(title__icontains=query)
            | Q(document_number__icontains=query)
            | Q(description__icontains=query)
            | Q(family_member__name__icontains=query)
        )

    category = (params.get('category') or '').strip()
    if category:
        qs = qs.filter(category=category)

    status_code = (params.get('status') or '').strip()
    if status_code in (
        STATUS_ACTIVE,
        STATUS_EXPIRING_SOON,
        STATUS_URGENT,
        STATUS_CRITICAL,
        STATUS_EXPIRED,
        STATUS_NO_EXPIRY,
    ):
        qs = qs.filter(status_q_filter(status_code, today=today))

    family_filter = (params.get('family_member') or '').strip()
    if family_filter == 'self':
        qs = qs.filter(family_member__isnull=True)
    elif family_filter.isdigit():
        qs = qs.filter(family_member_id=int(family_filter))

    sort_by = (params.get('sort') or 'expiry_asc').strip()
    if sort_by == 'expiry_desc':
        qs = qs.order_by(F('expiry_date').desc(nulls_last=True), '-created_at')
    elif sort_by == 'newest':
        qs = qs.order_by('-created_at')
    elif sort_by == 'oldest':
        qs = qs.order_by('created_at')
    elif sort_by == 'name_asc':
        qs = qs.order_by('title')
    else:
        qs = qs.order_by(F('expiry_date').asc(nulls_last=True), '-created_at')

    return qs


def get_dashboard_summary(user, today: Optional[date] = None) -> dict:
    """Compute real-time dashboard statistics and summaries from the database."""
    ref = today or timezone.localdate()
    docs = list(Document.objects.filter(user=user).select_related('family_member'))

    counts = {
        'total_documents': len(docs),
        'active_documents': 0,
        'expiring_soon_documents': 0,
        'urgent_documents': 0,
        'critical_documents': 0,
        'expired_documents': 0,
        'no_expiry_documents': 0,
    }

    category_labels = dict(Document.CATEGORY_CHOICES)
    category_counts = {key: 0 for key, _ in Document.CATEGORY_CHOICES}

    family_members = list(FamilyMember.objects.filter(user=user))
    family_map = {
        None: {
            'id': 'self',
            'name': f"{user.display_name} (Self)",
            'relationship': 'Self',
            'total': 0,
            'active': 0,
            'expiring_soon': 0,
            'urgent': 0,
            'critical': 0,
            'expired': 0,
            'no_expiry': 0,
        }
    }
    for member in family_members:
        family_map[member.id] = {
            'id': str(member.id),
            'name': member.name,
            'relationship': member.get_relationship_display(),
            'total': 0,
            'active': 0,
            'expiring_soon': 0,
            'urgent': 0,
            'critical': 0,
            'expired': 0,
            'no_expiry': 0,
        }

    upcoming_list = []

    for doc in docs:
        status_code = doc.expiry_status
        category_counts[doc.category] = category_counts.get(doc.category, 0) + 1

        if status_code == STATUS_ACTIVE:
            counts['active_documents'] += 1
        elif status_code == STATUS_EXPIRING_SOON:
            counts['expiring_soon_documents'] += 1
        elif status_code == STATUS_URGENT:
            counts['urgent_documents'] += 1
        elif status_code == STATUS_CRITICAL:
            counts['critical_documents'] += 1
        elif status_code == STATUS_EXPIRED:
            counts['expired_documents'] += 1
        else:
            counts['no_expiry_documents'] += 1

        bucket = family_map.get(doc.family_member_id) or family_map[None]
        bucket['total'] += 1
        bucket[status_code] += 1

        if doc.expiry_date is not None:
            days_left = (doc.expiry_date - ref).days
            if days_left <= 60:
                upcoming_list.append(doc)

    upcoming_list.sort(key=lambda d: (d.expiry_date, d.title))

    recent_documents = sorted(docs, key=lambda d: d.created_at, reverse=True)[:5]
    recent_notifications = list(
        Notification.objects.filter(user=user).select_related('document')[:5]
    )
    unread_notifications_count = Notification.objects.filter(user=user, is_read=False).count()

    category_summary = [
        {
            'key': key,
            'label': category_labels[key],
            'count': category_counts.get(key, 0),
        }
        for key, _ in Document.CATEGORY_CHOICES
    ]

    family_summary = [
        entry
        for entry in family_map.values()
        if entry['total'] > 0 or entry['id'] != 'self'
    ]
    if not family_summary:
        family_summary = [family_map[None]]

    return {
        **counts,
        'urgent_attention_count': counts['urgent_documents'] + counts['critical_documents'],
        'upcoming_expirations': upcoming_list[:8],
        'recent_documents': recent_documents,
        'recent_notifications': recent_notifications,
        'unread_notifications_count': unread_notifications_count,
        'category_summary': category_summary,
        'family_summary': family_summary,
    }


@transaction.atomic
def renew_document(
    document: Document,
    new_expiry_date: date,
    renewal_date: Optional[date] = None,
    new_document_number: str = '',
    notes: str = '',
) -> RenewalHistory:
    """Record a document renewal and update its expiry date."""
    previous_expiry = document.expiry_date
    effective_renewal_date = renewal_date or timezone.localdate()

    renewal = RenewalHistory.objects.create(
        user=document.user,
        document=document,
        previous_expiry_date=previous_expiry,
        new_expiry_date=new_expiry_date,
        renewal_date=effective_renewal_date,
        notes=notes.strip(),
    )

    document.expiry_date = new_expiry_date
    update_fields = ['expiry_date', 'updated_at']
    if new_document_number.strip():
        document.document_number = new_document_number.strip()
        update_fields.append('document_number')
    document.save(update_fields=update_fields)

    return renewal


def delete_document_file_from_storage(document: Document) -> None:
    """Remove uploaded file bytes from private storage if present."""
    if document.document_file and document.document_file.name:
        storage = document.document_file.storage
        name = document.document_file.name
        try:
            document.document_file.close()
        except Exception:
            pass
        if storage.exists(name):
            storage.delete(name)
