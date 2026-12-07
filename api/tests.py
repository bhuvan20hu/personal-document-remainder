"""Tests for Django REST Framework API endpoints and object-level security."""

from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from documents.models import Document, FamilyMember, Notification

User = get_user_model()


class RestAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.today = timezone.localdate()
        self.user_a = User.objects.create_user(
            username='apiusera',
            email='apiusera@example.com',
            password='Password123!',
        )
        self.user_b = User.objects.create_user(
            username='apiuserb',
            email='apiuserb@example.com',
            password='Password123!',
        )

    def test_unauthenticated_api_blocked(self):
        resp = self.client.get('/api/documents/')
        self.assertIn(resp.status_code, (401, 403))

    def test_document_crud_renew_and_isolation(self):
        self.client.force_authenticate(user=self.user_a)
        create_resp = self.client.post(
            '/api/documents/',
            {
                'title': 'API Passport',
                'category': 'passport',
                'expiry_date': (self.today + timedelta(days=5)).isoformat(),
            },
            format='json',
        )
        self.assertEqual(create_resp.status_code, 201)
        doc_id = create_resp.data['id']
        self.assertEqual(create_resp.data['expiry_status'], 'urgent')

        # Renew via API
        renew_resp = self.client.post(
            f'/api/documents/{doc_id}/renew/',
            {
                'new_expiry_date': (self.today + timedelta(days=365)).isoformat(),
                'notes': 'API renewal test',
            },
            format='json',
        )
        self.assertEqual(renew_resp.status_code, 200)
        self.assertEqual(renew_resp.data['document']['expiry_status'], 'active')

        # Dashboard stats API
        stats_resp = self.client.get('/api/dashboard/stats/')
        self.assertEqual(stats_resp.status_code, 200)
        self.assertEqual(stats_resp.data['total_documents'], 1)
        self.assertEqual(stats_resp.data['active_documents'], 1)

        # User B cannot read User A's document
        self.client.force_authenticate(user=self.user_b)
        other_resp = self.client.get(f'/api/documents/{doc_id}/')
        self.assertEqual(other_resp.status_code, 404)

    def test_family_notifications_renewals_and_settings_api(self):
        self.client.force_authenticate(user=self.user_a)

        fam_resp = self.client.post(
            '/api/family-members/',
            {'name': 'Rohan', 'relationship': 'child'},
            format='json',
        )
        self.assertEqual(fam_resp.status_code, 201)
        self.assertTrue(FamilyMember.objects.filter(user=self.user_a, name='Rohan').exists())

        notif = Notification.objects.create(
            user=self.user_a,
            notification_type='upcoming',
            title='Test Alert',
            message='Upcoming expiry',
        )
        mark_resp = self.client.post(f'/api/notifications/{notif.id}/mark-read/')
        self.assertEqual(mark_resp.status_code, 200)
        self.assertEqual(mark_resp.data['unread_count'], 0)

        settings_resp = self.client.patch(
            '/api/settings/',
            {'email_reminders_enabled': False},
            format='json',
        )
        self.assertEqual(settings_resp.status_code, 200)
        self.user_a.refresh_from_db()
        self.assertFalse(self.user_a.email_reminders_enabled)
