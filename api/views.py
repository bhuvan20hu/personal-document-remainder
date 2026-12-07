"""Django REST Framework ViewSets and APIViews."""

import mimetypes
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from documents.models import Document, FamilyMember, Notification, RenewalHistory
from documents.services import (
    delete_document_file_from_storage,
    filter_and_sort_documents,
    get_dashboard_summary,
    renew_document,
)
from .permissions import IsOwner
from .serializers import (
    DocumentRenewSerializer,
    DocumentSerializer,
    FamilyMemberSerializer,
    NotificationSerializer,
    RenewalHistorySerializer,
    UserSettingsSerializer,
)


class DocumentViewSet(viewsets.ModelViewSet):
    """REST API for Document CRUD, renewal, and secure file download."""

    serializer_class = DocumentSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwner]

    def get_queryset(self):
        return filter_and_sort_documents(self.request.user, self.request.query_params)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def perform_destroy(self, instance):
        delete_document_file_from_storage(instance)
        instance.delete()

    @action(detail=True, methods=['post'], url_path='renew')
    def renew(self, request, pk=None):
        document = self.get_object()
        serializer = DocumentRenewSerializer(
            data=request.data,
            context={'document': document},
        )
        serializer.is_valid(raise_exception=True)
        renewal = renew_document(
            document=document,
            new_expiry_date=serializer.validated_data['new_expiry_date'],
            renewal_date=serializer.validated_data.get('renewal_date'),
            new_document_number=serializer.validated_data.get('new_document_number', ''),
            notes=serializer.validated_data.get('notes', ''),
        )
        return Response(
            {
                'message': 'Document renewed successfully.',
                'document': DocumentSerializer(document, context={'request': request}).data,
                'renewal': RenewalHistorySerializer(renewal).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=['get'], url_path='download')
    def download(self, request, pk=None):
        document = self.get_object()
        if not document.document_file or not document.document_file.name:
            raise Http404('No file attached to this document.')
        storage = document.document_file.storage
        if not storage.exists(document.document_file.name):
            raise Http404('File not found.')

        filename = document.original_filename or document.document_file.name.split('/')[-1]
        content_type, _ = mimetypes.guess_type(filename)
        response = FileResponse(
            storage.open(document.document_file.name, 'rb'),
            as_attachment=True,
            filename=filename,
            content_type=content_type or 'application/octet-stream',
        )
        response['X-Content-Type-Options'] = 'nosniff'
        return response


class FamilyMemberViewSet(viewsets.ModelViewSet):
    """REST API for FamilyMember CRUD."""

    serializer_class = FamilyMemberSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwner]

    def get_queryset(self):
        return FamilyMember.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class DashboardStatsAPIView(APIView):
    """Return real-time dashboard counts and summaries from the database."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        summary = get_dashboard_summary(request.user)
        return Response(
            {
                'total_documents': summary['total_documents'],
                'active_documents': summary['active_documents'],
                'expiring_soon_documents': summary['expiring_soon_documents'],
                'urgent_documents': summary['urgent_documents'],
                'critical_documents': summary['critical_documents'],
                'expired_documents': summary['expired_documents'],
                'no_expiry_documents': summary['no_expiry_documents'],
                'unread_notifications_count': summary['unread_notifications_count'],
                'category_summary': summary['category_summary'],
                'family_summary': summary['family_summary'],
                'upcoming_expirations': DocumentSerializer(
                    summary['upcoming_expirations'],
                    many=True,
                    context={'request': request},
                ).data,
            }
        )


class ExpiryTrackingAPIView(APIView):
    """Return live expiry tracking breakdown for the authenticated user."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        docs = Document.objects.filter(
            user=request.user,
            expiry_date__isnull=False,
        ).select_related('family_member').order_by('expiry_date')
        serializer = DocumentSerializer(docs, many=True, context={'request': request})
        return Response({'count': docs.count(), 'results': serializer.data})


class NotificationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """REST API for viewing, marking as read, and deleting notifications."""

    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwner]

    def get_queryset(self):
        qs = Notification.objects.filter(user=self.request.user).select_related('document')
        is_read = self.request.query_params.get('is_read')
        if is_read == 'true':
            qs = qs.filter(is_read=True)
        elif is_read == 'false':
            qs = qs.filter(is_read=False)
        return qs

    @action(detail=True, methods=['post'], url_path='mark-read')
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.mark_as_read()
        unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
        return Response(
            {
                'notification': NotificationSerializer(notification).data,
                'unread_count': unread_count,
            }
        )

    @action(detail=False, methods=['post'], url_path='mark-all-read')
    def mark_all_read(self, request):
        now = timezone.now()
        updated = Notification.objects.filter(user=request.user, is_read=False).update(
            is_read=True,
            read_at=now,
        )
        return Response({'marked_read': updated, 'unread_count': 0})


class RenewalHistoryListAPIView(generics.ListAPIView):
    """REST API listing renewal history records for the authenticated user."""

    serializer_class = RenewalHistorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = RenewalHistory.objects.filter(user=self.request.user).select_related('document')
        doc_id = self.request.query_params.get('document')
        if doc_id and doc_id.isdigit():
            qs = qs.filter(document_id=int(doc_id))
        return qs


class UserSettingsAPIView(generics.RetrieveUpdateAPIView):
    """REST API for viewing and updating user profile and reminder preferences."""

    serializer_class = UserSettingsSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user
