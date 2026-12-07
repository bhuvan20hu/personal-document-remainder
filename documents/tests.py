"""Tests for documents, uploads, expiry logic, reminders, notifications, family, and renewals."""

import shutil
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from documents.expiry import compute_expiry_status, compute_remaining_days
from documents.models import Document, FamilyMember, Notification, ReminderLog, RenewalHistory

User = get_user_model()


class DocumentSystemTests(TestCase):
    def setUp(self):
        self.tmp_media = tempfile.mkdtemp()
        self.settings_override = override_settings(
            PRIVATE_MEDIA_ROOT=self.tmp_media,
            EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        )
        self.settings_override.enable()

        self.today = timezone.localdate()
        self.user_a = User.objects.create_user(
            username='usera',
            email='usera@example.com',
            password='Password123!',
            first_name='User',
            last_name='A',
        )
        self.user_b = User.objects.create_user(
            username='userb',
            email='userb@example.com',
            password='Password123!',
            first_name='User',
            last_name='B',
        )

    def tearDown(self):
        self.settings_override.disable()
        shutil.rmtree(self.tmp_media, ignore_errors=True)

    def _valid_pdf(self, name='doc.pdf'):
        return SimpleUploadedFile(name, b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\n', content_type='application/pdf')

    def _valid_png(self, name='scan.png'):
        return SimpleUploadedFile(name, b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR', content_type='image/png')

    def test_expiry_status_rules(self):
        self.assertEqual(compute_expiry_status(None, today=self.today), 'no_expiry')
        self.assertEqual(compute_expiry_status(self.today + timedelta(days=45), today=self.today), 'active')
        self.assertEqual(compute_expiry_status(self.today + timedelta(days=30), today=self.today), 'expiring_soon')
        self.assertEqual(compute_expiry_status(self.today + timedelta(days=8), today=self.today), 'expiring_soon')
        self.assertEqual(compute_expiry_status(self.today + timedelta(days=7), today=self.today), 'urgent')
        self.assertEqual(compute_expiry_status(self.today + timedelta(days=2), today=self.today), 'urgent')
        self.assertEqual(compute_expiry_status(self.today + timedelta(days=1), today=self.today), 'critical')
        self.assertEqual(compute_expiry_status(self.today, today=self.today), 'critical')
        self.assertEqual(compute_expiry_status(self.today - timedelta(days=1), today=self.today), 'expired')
        self.assertEqual(compute_remaining_days(self.today + timedelta(days=7), today=self.today), 7)

    def test_document_crud_and_secure_file_upload_download(self):
        self.client.force_login(self.user_a)
        resp = self.client.post(
            reverse('add_document'),
            {
                'title': 'Car Insurance',
                'category': 'vehicle_insurance',
                'document_number': 'INS-1234',
                'issue_date': (self.today - timedelta(days=300)).isoformat(),
                'expiry_date': (self.today + timedelta(days=7)).isoformat(),
                'document_file': self._valid_pdf('policy.pdf'),
                'description': 'Annual car insurance',
            },
        )
        doc = Document.objects.get(title='Car Insurance')
        self.assertRedirects(resp, reverse('document_details', args=[doc.id]))
        self.assertEqual(doc.expiry_status, 'urgent')
        # Adding a document must NOT immediately send emails or notifications
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(Notification.objects.count(), 0)

        # Owner can download
        dl_resp = self.client.get(reverse('download_document', args=[doc.id]))
        self.assertEqual(dl_resp.status_code, 200)
        self.assertEqual(dl_resp['X-Content-Type-Options'], 'nosniff')
        downloaded_bytes = b''.join(dl_resp.streaming_content)
        dl_resp.close()
        self.assertTrue(downloaded_bytes.startswith(b'%PDF-1.4'))

        # Other user cannot access details, edit, delete, or download
        self.client.force_login(self.user_b)
        self.assertEqual(self.client.get(reverse('document_details', args=[doc.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse('edit_document', args=[doc.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse('download_document', args=[doc.id])).status_code, 404)
        self.assertEqual(self.client.post(reverse('delete_document', args=[doc.id])).status_code, 404)
        self.assertTrue(Document.objects.filter(pk=doc.id).exists())

        # Owner can edit & delete
        self.client.force_login(self.user_a)
        edit_resp = self.client.post(
            reverse('edit_document', args=[doc.id]),
            {
                'title': 'Car Insurance Updated',
                'category': 'vehicle_insurance',
                'document_number': 'INS-1234',
                'expiry_date': (self.today + timedelta(days=20)).isoformat(),
                'description': 'Updated description',
            },
        )
        self.assertRedirects(edit_resp, reverse('document_details', args=[doc.id]))
        doc.refresh_from_db()
        self.assertEqual(doc.title, 'Car Insurance Updated')

        del_resp = self.client.post(reverse('delete_document', args=[doc.id]))
        self.assertRedirects(del_resp, reverse('documents'))
        self.assertFalse(Document.objects.filter(pk=doc.id).exists())

    def test_file_upload_validation_rejects_bad_files(self):
        self.client.force_login(self.user_a)
        # Disallowed extension
        bad_ext = SimpleUploadedFile('malware.exe', b'MZ\x90\x00', content_type='application/octet-stream')
        resp = self.client.post(
            reverse('add_document'),
            {'title': 'Bad Ext', 'category': 'other', 'document_file': bad_ext},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Document.objects.filter(title='Bad Ext').exists())

        # Spoofed PDF magic bytes
        spoofed_pdf = SimpleUploadedFile('fake.pdf', b'NOT_A_PDF_HEADER', content_type='application/pdf')
        resp2 = self.client.post(
            reverse('add_document'),
            {'title': 'Spoofed PDF', 'category': 'other', 'document_file': spoofed_pdf},
        )
        self.assertEqual(resp2.status_code, 200)
        self.assertFalse(Document.objects.filter(title='Spoofed PDF').exists())

        # Oversized file (>5MB)
        big_png = SimpleUploadedFile(
            'big.png',
            b'\x89PNG\r\n\x1a\n' + b'0' * (5 * 1024 * 1024 + 100),
            content_type='image/png',
        )
        resp3 = self.client.post(
            reverse('add_document'),
            {'title': 'Big PNG', 'category': 'other', 'document_file': big_png},
        )
        self.assertEqual(resp3.status_code, 200)
        self.assertFalse(Document.objects.filter(title='Big PNG').exists())

    def test_scheduled_email_reminders_and_duplicate_prevention(self):
        # Create docs at exact reminder intervals (30, 15, 7, 1, 0) and non-interval (10)
        for days in (30, 15, 7, 1, 0, 10):
            Document.objects.create(
                user=self.user_a,
                title=f'Doc {days}d',
                category='vehicle_insurance',
                expiry_date=self.today + timedelta(days=days),
            )
        # Another user's document at 7 days
        Document.objects.create(
            user=self.user_b,
            title='UserB Passport',
            category='passport',
            expiry_date=self.today + timedelta(days=7),
        )

        call_command('send_expiry_reminders', date=self.today.isoformat())

        # 5 emails for user_a + 1 email for user_b = 6 emails
        self.assertEqual(len(mail.outbox), 6)
        user_a_emails = [m for m in mail.outbox if m.to == ['usera@example.com']]
        user_b_emails = [m for m in mail.outbox if m.to == ['userb@example.com']]
        self.assertEqual(len(user_a_emails), 5)
        self.assertEqual(len(user_b_emails), 1)
        self.assertEqual(user_a_emails[0].subject, 'Important Document Expiry Reminder')
        self.assertIn('Personal Document Reminder System', user_a_emails[0].body)
        self.assertIn('User A', user_a_emails[0].body)
        self.assertIn('User B', user_b_emails[0].body)

        # Re-running on same date must send ZERO duplicates
        mail.outbox.clear()
        call_command('send_expiry_reminders', date=self.today.isoformat())
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(ReminderLog.objects.filter(status='sent').count(), 6)

    def test_reminder_respects_user_preferences_and_logs_failures(self):
        Document.objects.create(
            user=self.user_a,
            title='Passport',
            category='passport',
            expiry_date=self.today + timedelta(days=7),
        )
        self.user_a.email_reminders_enabled = False
        self.user_a.save()

        call_command('send_expiry_reminders', date=self.today.isoformat())
        self.assertEqual(len(mail.outbox), 0)
        # In-app notification still created when in_app_notifications_enabled=True
        self.assertEqual(Notification.objects.filter(user=self.user_a).count(), 1)

        # Re-enable emails and simulate SMTP failure
        self.user_a.email_reminders_enabled = True
        self.user_a.save()
        with patch('django.core.mail.EmailMultiAlternatives.send', side_effect=RuntimeError('SMTP timeout')):
            call_command('send_expiry_reminders', date=self.today.isoformat())
        failed_log = ReminderLog.objects.filter(user=self.user_a, status='failed').first()
        self.assertIsNotNone(failed_log)
        self.assertIn('SMTP timeout', failed_log.error_message)

    def test_family_management_and_document_assignment(self):
        self.client.force_login(self.user_a)
        resp = self.client.post(
            reverse('family'),
            {
                'action': 'create',
                'name': 'Maya',
                'relationship': 'spouse',
                'email': 'maya@example.com',
            },
        )
        self.assertRedirects(resp, reverse('family'))
        member = FamilyMember.objects.get(user=self.user_a, name='Maya')

        # Assign document to Maya
        self.client.post(
            reverse('add_document'),
            {
                'title': 'Maya Driving Licence',
                'category': 'driving_licence',
                'family_member': member.id,
                'expiry_date': (self.today + timedelta(days=40)).isoformat(),
            },
        )
        doc = Document.objects.get(title='Maya Driving Licence')
        self.assertEqual(doc.family_member, member)

        # User B cannot assign User A's family member
        self.client.force_login(self.user_b)
        resp_b = self.client.post(
            reverse('add_document'),
            {
                'title': 'Cross User Attempt',
                'category': 'passport',
                'family_member': member.id,
            },
        )
        self.assertEqual(resp_b.status_code, 200)
        self.assertFalse(Document.objects.filter(title='Cross User Attempt').exists())

    def test_renewal_history_and_status_update(self):
        self.client.force_login(self.user_a)
        old_expiry = self.today - timedelta(days=2)
        new_expiry = self.today + timedelta(days=365)
        doc = Document.objects.create(
            user=self.user_a,
            title='Health Insurance',
            category='other',
            expiry_date=old_expiry,
        )
        self.assertEqual(doc.expiry_status, 'expired')

        resp = self.client.post(
            reverse('renew_document', args=[doc.id]),
            {
                'new_expiry_date': new_expiry.isoformat(),
                'renewal_date': self.today.isoformat(),
                'notes': 'Renewed for 1 year',
            },
        )
        self.assertRedirects(resp, reverse('document_details', args=[doc.id]))
        doc.refresh_from_db()
        self.assertEqual(doc.expiry_date, new_expiry)
        self.assertEqual(doc.expiry_status, 'active')

        renewal = RenewalHistory.objects.get(document=doc)
        self.assertEqual(renewal.previous_expiry_date, old_expiry)
        self.assertEqual(renewal.new_expiry_date, new_expiry)

    def test_dashboard_stats_reflect_real_database_records(self):
        self.client.force_login(self.user_a)
        Document.objects.create(user=self.user_a, title='Active Doc', expiry_date=self.today + timedelta(days=90))
        Document.objects.create(user=self.user_a, title='Soon Doc', expiry_date=self.today + timedelta(days=15))
        Document.objects.create(user=self.user_a, title='Urgent Doc', expiry_date=self.today + timedelta(days=5))
        Document.objects.create(user=self.user_a, title='Expired Doc', expiry_date=self.today - timedelta(days=3))
        Document.objects.create(user=self.user_a, title='Permanent Doc', expiry_date=None)

        resp = self.client.get(reverse('dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['total_documents'], 5)
        self.assertEqual(resp.context['active_documents'], 1)
        self.assertEqual(resp.context['expiring_soon_documents'], 1)
        self.assertEqual(resp.context['urgent_documents'], 1)
        self.assertEqual(resp.context['expired_documents'], 1)
        self.assertEqual(resp.context['no_expiry_documents'], 1)

    def test_notifications_mark_read_and_delete(self):
        self.client.force_login(self.user_a)
        notif = Notification.objects.create(
            user=self.user_a,
            notification_type='urgent',
            title='Passport Expiring',
            message='Expires in 5 days',
        )
        self.client.post(reverse('mark_notification_read', args=[notif.id]))
        notif.refresh_from_db()
        self.assertTrue(notif.is_read)

        self.client.post(reverse('delete_notification', args=[notif.id]))
        self.assertFalse(Notification.objects.filter(pk=notif.id).exists())

    def test_all_authenticated_pages_render_cleanly(self):
        self.client.force_login(self.user_a)
        doc = Document.objects.create(
            user=self.user_a,
            title='Render Check Doc',
            category='passport',
            expiry_date=self.today + timedelta(days=10),
        )
        urls_to_check = [
            reverse('dashboard'),
            reverse('documents'),
            reverse('add_document'),
            reverse('edit_document', args=[doc.id]),
            reverse('document_details', args=[doc.id]),
            reverse('family'),
            reverse('notifications'),
            reverse('renewal_history'),
            reverse('settings'),
        ]
        for url in urls_to_check:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'Failed to render {url}')
