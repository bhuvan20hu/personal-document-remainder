"""Template context processor exposing unread notifications to navbar."""

from .models import Notification


def notification_context(request):
    """Provide unread notification count and latest notifications for authenticated users."""
    if not getattr(request, 'user', None) or not request.user.is_authenticated:
        return {
            'unread_notification_count': 0,
            'navbar_notifications': [],
        }

    qs = Notification.objects.filter(user=request.user).select_related('document')
    return {
        'unread_notification_count': qs.filter(is_read=False).count(),
        'navbar_notifications': list(qs[:5]),
    }
