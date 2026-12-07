"""URL routes for documents, dashboard, family, notifications, and renewals."""

from django.urls import path
from . import views

urlpatterns = [
    path('', views.index_view, name='index'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('documents/', views.document_list_view, name='documents'),
    path('documents/add/', views.add_document_view, name='add_document'),
    path('documents/<int:pk>/', views.document_details_view, name='document_details'),
    path('documents/<int:pk>/edit/', views.edit_document_view, name='edit_document'),
    path('documents/<int:pk>/delete/', views.delete_document_view, name='delete_document'),
    path('documents/<int:pk>/renew/', views.renew_document_view, name='renew_document'),
    path('documents/<int:pk>/download/', views.download_document_view, name='download_document'),
    path('family/', views.family_view, name='family'),
    path('family/<int:pk>/delete/', views.delete_family_member_view, name='delete_family_member'),
    path('notifications/', views.notifications_view, name='notifications'),
    path(
        'notifications/<int:pk>/read/',
        views.mark_notification_read_view,
        name='mark_notification_read',
    ),
    path(
        'notifications/mark-all-read/',
        views.mark_all_notifications_read_view,
        name='mark_all_notifications_read',
    ),
    path(
        'notifications/<int:pk>/delete/',
        views.delete_notification_view,
        name='delete_notification',
    ),
    path('renewal-history/', views.renewal_history_view, name='renewal_history'),
]
