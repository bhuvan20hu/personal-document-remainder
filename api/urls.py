"""URL routing for REST API endpoints."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    DashboardStatsAPIView,
    DocumentViewSet,
    ExpiryTrackingAPIView,
    FamilyMemberViewSet,
    NotificationViewSet,
    RenewalHistoryListAPIView,
    UserSettingsAPIView,
)

router = DefaultRouter()
router.register(r'documents', DocumentViewSet, basename='api-document')
router.register(r'family-members', FamilyMemberViewSet, basename='api-family-member')
router.register(r'notifications', NotificationViewSet, basename='api-notification')

urlpatterns = [
    path('', include(router.urls)),
    path('dashboard/stats/', DashboardStatsAPIView.as_view(), name='api-dashboard-stats'),
    path('expiry-tracking/', ExpiryTrackingAPIView.as_view(), name='api-expiry-tracking'),
    path('renewals/', RenewalHistoryListAPIView.as_view(), name='api-renewals'),
    path('settings/', UserSettingsAPIView.as_view(), name='api-settings'),
]
