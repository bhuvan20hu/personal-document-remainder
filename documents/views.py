"""Views for landing page, dashboard, documents, family, notifications, and renewals."""

import json
import mimetypes
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import DocumentForm, DocumentRenewalForm, FamilyMemberForm
from .models import Document, FamilyMember, Notification, RenewalHistory
from .services import (
    delete_document_file_from_storage,
    filter_and_sort_documents,
    get_dashboard_summary,
    renew_document,
)


def index_view(request):
    """Public landing page."""
    categories = [
        {'title': label, 'key': key}
        for key, label in Document.CATEGORY_CHOICES
    ]
    return render(request, 'index.html', {'categories': categories})


@login_required
def dashboard_view(request):
    """Main SaaS dashboard populated strictly from live database data."""
    summary = get_dashboard_summary(request.user)

    chart_status_data = {
        'labels': ['Active', 'Expiring Soon', 'Urgent', 'Critical', 'Expired', 'No Expiry'],
        'values': [
            summary['active_documents'],
            summary['expiring_soon_documents'],
            summary['urgent_documents'],
            summary['critical_documents'],
            summary['expired_documents'],
            summary['no_expiry_documents'],
        ],
        'colors': ['#10B981', '#F59E0B', '#EA580C', '#EF4444', '#991B1B', '#64748B'],
    }
    chart_category_data = {
        'labels': [item['label'] for item in summary['category_summary']],
        'values': [item['count'] for item in summary['category_summary']],
    }

    context = {
        **summary,
        'chart_status_json': json.dumps(chart_status_data),
        'chart_category_json': json.dumps(chart_category_data),
    }
    return render(request, 'dashboard.html', context)


@login_required
def document_list_view(request):
    """List, search, filter, sort, and paginate user documents."""
    filtered_qs = filter_and_sort_documents(request.user, request.GET)
    paginator = Paginator(filtered_qs, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    family_members = FamilyMember.objects.filter(user=request.user)
    context = {
        'page_obj': page_obj,
        'documents': page_obj.object_list,
        'total_matching': paginator.count,
        'categories': Document.CATEGORY_CHOICES,
        'family_members': family_members,
        'filters': {
            'q': request.GET.get('q', ''),
            'category': request.GET.get('category', ''),
            'status': request.GET.get('status', ''),
            'family_member': request.GET.get('family_member', ''),
            'sort': request.GET.get('sort', 'expiry_asc'),
        },
    }
    return render(request, 'documents.html', context)


@login_required
def add_document_view(request):
    """Create a new personal or family document."""
    initial = {}
    member_id = request.GET.get('family_member')
    if member_id and member_id.isdigit():
        if FamilyMember.objects.filter(pk=int(member_id), user=request.user).exists():
            initial['family_member'] = int(member_id)

    if request.method == 'POST':
        form = DocumentForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.user = request.user
            if doc.document_file:
                doc.original_filename = doc.document_file.name
                doc.file_size = doc.document_file.size
            doc.save()
            messages.success(request, f'"{doc.title}" has been added to your vault.')
            return redirect('document_details', pk=doc.pk)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = DocumentForm(user=request.user, initial=initial)

    return render(request, 'add_document.html', {'form': form})


@login_required
def edit_document_view(request, pk):
    """Edit an existing document owned by the authenticated user."""
    doc = get_object_or_404(Document, pk=pk, user=request.user)
    old_file_name = doc.document_file.name if doc.document_file else ''

    if request.method == 'POST':
        form = DocumentForm(request.POST, request.FILES, instance=doc, user=request.user)
        if form.is_valid():
            updated = form.save(commit=False)
            remove_file = form.cleaned_data.get('remove_file')
            new_upload = request.FILES.get('document_file')

            if remove_file and not new_upload:
                if old_file_name and updated.document_file.storage.exists(old_file_name):
                    updated.document_file.storage.delete(old_file_name)
                updated.document_file = None
                updated.original_filename = ''
                updated.file_size = 0
            elif new_upload:
                if old_file_name and updated.document_file.storage.exists(old_file_name):
                    updated.document_file.storage.delete(old_file_name)
                updated.original_filename = new_upload.name
                updated.file_size = new_upload.size

            updated.save()
            messages.success(request, f'"{updated.title}" updated successfully.')
            return redirect('document_details', pk=updated.pk)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = DocumentForm(instance=doc, user=request.user)

    return render(request, 'edit_document.html', {'form': form, 'document': doc})


@login_required
def document_details_view(request, pk):
    """View full document metadata, expiry status, renewal form, and renewal history."""
    doc = get_object_or_404(
        Document.objects.select_related('family_member'),
        pk=pk,
        user=request.user,
    )
    renewals = doc.renewals.all()
    reminder_logs = doc.reminder_logs.all()[:10]
    renewal_form = DocumentRenewalForm(document=doc)

    return render(
        request,
        'document_details.html',
        {
            'document': doc,
            'renewals': renewals,
            'reminder_logs': reminder_logs,
            'renewal_form': renewal_form,
        },
    )


@login_required
@require_POST
def delete_document_view(request, pk):
    """Securely delete a document and its private file."""
    doc = get_object_or_404(Document, pk=pk, user=request.user)
    title = doc.title
    delete_document_file_from_storage(doc)
    doc.delete()
    messages.success(request, f'"{title}" was deleted permanently.')
    return redirect('documents')


@login_required
@require_POST
def renew_document_view(request, pk):
    """Renew a document's expiry date and log the renewal history."""
    doc = get_object_or_404(Document, pk=pk, user=request.user)
    form = DocumentRenewalForm(request.POST, document=doc)
    if form.is_valid():
        renew_document(
            document=doc,
            new_expiry_date=form.cleaned_data['new_expiry_date'],
            renewal_date=form.cleaned_data['renewal_date'],
            new_document_number=form.cleaned_data.get('new_document_number', ''),
            notes=form.cleaned_data.get('notes', ''),
        )
        messages.success(
            request,
            f'"{doc.title}" renewed until {doc.expiry_date.strftime("%d %B %Y")}.',
        )
    else:
        for field_errors in form.errors.values():
            for err in field_errors:
                messages.error(request, err)
    return redirect('document_details', pk=doc.pk)


@login_required
def download_document_view(request, pk):
    """Serve private document files only to the verified document owner."""
    doc = get_object_or_404(Document, pk=pk, user=request.user)
    if not doc.document_file or not doc.document_file.name:
        raise Http404('No file attached to this document.')

    storage = doc.document_file.storage
    if not storage.exists(doc.document_file.name):
        raise Http404('Document file could not be located.')

    file_handle = storage.open(doc.document_file.name, 'rb')
    filename = doc.original_filename or doc.document_file.name.split('/')[-1]
    content_type, _ = mimetypes.guess_type(filename)
    inline = request.GET.get('inline') == '1'

    response = FileResponse(
        file_handle,
        as_attachment=not inline,
        filename=filename,
        content_type=content_type or 'application/octet-stream',
    )
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@login_required
def family_view(request):
    """Manage family members and view family-wise document summaries."""
    user = request.user
    edit_id = request.GET.get('edit')
    editing_member = None
    if edit_id and edit_id.isdigit():
        editing_member = get_object_or_404(FamilyMember, pk=int(edit_id), user=user)

    if request.method == 'POST':
        action = request.POST.get('action', 'create')
        if action == 'update':
            member_id = request.POST.get('member_id')
            member = get_object_or_404(FamilyMember, pk=member_id, user=user)
            form = FamilyMemberForm(request.POST, instance=member, user=user)
            if form.is_valid():
                saved = form.save()
                messages.success(request, f'Updated family member "{saved.name}".')
                return redirect('family')
            editing_member = member
        else:
            form = FamilyMemberForm(request.POST, user=user)
            if form.is_valid():
                member = form.save(commit=False)
                member.user = user
                member.save()
                messages.success(request, f'Added "{member.name}" to your family vault.')
                return redirect('family')
        messages.error(request, 'Please correct the errors in the family member form.')
    else:
        form = FamilyMemberForm(instance=editing_member, user=user)

    members = FamilyMember.objects.filter(user=user).prefetch_related('documents')
    member_cards = []
    for member in members:
        docs = list(member.documents.all())
        urgent_or_expired = sum(
            1 for d in docs if d.expiry_status in ('urgent', 'critical', 'expired')
        )
        member_cards.append({
            'member': member,
            'documents': docs,
            'doc_count': len(docs),
            'attention_count': urgent_or_expired,
        })

    self_docs = list(Document.objects.filter(user=user, family_member__isnull=True))
    self_attention = sum(
        1 for d in self_docs if d.expiry_status in ('urgent', 'critical', 'expired')
    )

    return render(
        request,
        'family.html',
        {
            'form': form,
            'editing_member': editing_member,
            'member_cards': member_cards,
            'self_docs': self_docs,
            'self_attention': self_attention,
        },
    )


@login_required
@require_POST
def delete_family_member_view(request, pk):
    """Delete a family member (their documents remain under Self/owner)."""
    member = get_object_or_404(FamilyMember, pk=pk, user=request.user)
    name = member.name
    member.delete()
    messages.success(
        request,
        f'Removed "{name}" from family members. Any assigned documents were kept under your account.',
    )
    return redirect('family')


@login_required
def notifications_view(request):
    """In-app notification center with filtering, read/unread status, and history."""
    filter_mode = request.GET.get('filter', 'all')
    qs = Notification.objects.filter(user=request.user).select_related('document')
    if filter_mode == 'unread':
        qs = qs.filter(is_read=False)
    elif filter_mode in ('upcoming', 'urgent', 'critical', 'expired'):
        qs = qs.filter(notification_type=filter_mode)

    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'notifications.html',
        {
            'page_obj': page_obj,
            'notifications': page_obj.object_list,
            'filter_mode': filter_mode,
        },
    )


@login_required
@require_POST
def mark_notification_read_view(request, pk):
    """Mark a single notification as read (supports standard POST or AJAX)."""
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.mark_as_read()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        unread = Notification.objects.filter(user=request.user, is_read=False).count()
        return JsonResponse({'status': 'ok', 'unread_count': unread})
    messages.success(request, 'Notification marked as read.')
    return redirect(request.META.get('HTTP_REFERER') or 'notifications')


@login_required
@require_POST
def mark_all_notifications_read_view(request):
    """Mark all unread notifications for the user as read."""
    now = timezone.now()
    Notification.objects.filter(user=request.user, is_read=False).update(
        is_read=True,
        read_at=now,
    )
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'status': 'ok', 'unread_count': 0})
    messages.success(request, 'All notifications marked as read.')
    return redirect('notifications')


@login_required
@require_POST
def delete_notification_view(request, pk):
    """Delete a notification."""
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.delete()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        unread = Notification.objects.filter(user=request.user, is_read=False).count()
        return JsonResponse({'status': 'ok', 'unread_count': unread})
    messages.success(request, 'Notification deleted.')
    return redirect('notifications')


@login_required
def renewal_history_view(request):
    """Display full document renewal history for the authenticated user."""
    renewals_qs = RenewalHistory.objects.filter(user=request.user).select_related(
        'document',
        'document__family_member',
    )
    doc_filter = request.GET.get('document')
    if doc_filter and doc_filter.isdigit():
        renewals_qs = renewals_qs.filter(document_id=int(doc_filter))

    paginator = Paginator(renewals_qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    user_documents = Document.objects.filter(user=request.user).order_by('title')

    return render(
        request,
        'renewal_history.html',
        {
            'page_obj': page_obj,
            'renewals': page_obj.object_list,
            'user_documents': user_documents,
            'selected_document': doc_filter or '',
        },
    )
