"""Tests for user registration, login, password management, and settings."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AuthenticationAndSettingsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='alice',
            email='alice@example.com',
            password='StrongPassword123!',
            first_name='Alice',
            last_name='Smith',
        )

    def test_landing_page_loads(self):
        resp = self.client.get(reverse('index'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Personal Document Reminder')
        self.assertContains(resp, 'Login')
        self.assertContains(resp, 'Register')

    def test_user_registration_and_password_hashing(self):
        resp = self.client.post(
            reverse('register'),
            {
                'username': 'bob',
                'first_name': 'Bob',
                'last_name': 'Jones',
                'email': 'bob@example.com',
                'phone_number': '+91 99999 00000',
                'password1': 'ComplexPass987!',
                'password2': 'ComplexPass987!',
            },
        )
        self.assertRedirects(resp, reverse('dashboard'))
        bob = User.objects.get(username='bob')
        self.assertNotEqual(bob.password, 'ComplexPass987!')
        self.assertTrue(bob.check_password('ComplexPass987!'))

    def test_duplicate_email_registration_blocked(self):
        resp = self.client.post(
            reverse('register'),
            {
                'username': 'alice2',
                'first_name': 'Alice',
                'email': 'ALICE@example.com',
                'password1': 'ComplexPass987!',
                'password2': 'ComplexPass987!',
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username='alice2').exists())

    def test_login_by_username_and_email(self):
        resp = self.client.post(
            reverse('login'),
            {'username': 'alice@example.com', 'password': 'StrongPassword123!'},
        )
        self.assertRedirects(resp, reverse('dashboard'))
        self.client.post(reverse('logout'))

        resp2 = self.client.post(
            reverse('login'),
            {'username': 'alice', 'password': 'StrongPassword123!'},
        )
        self.assertRedirects(resp2, reverse('dashboard'))

    def test_settings_profile_and_preferences_update(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse('settings'),
            {
                'action': 'update_preferences',
                'email_reminders_enabled': 'on',
                'in_app_notifications_enabled': 'on',
                'remind_30_days': 'on',
                'remind_7_days': 'on',
                'remind_on_expiry': 'on',
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.get_enabled_reminder_days(), [30, 7, 0])

    def test_password_reset_view_accessible(self):
        resp = self.client.get(reverse('password_reset'))
        self.assertEqual(resp.status_code, 200)
        post_resp = self.client.post(reverse('password_reset'), {'email': 'alice@example.com'})
        self.assertRedirects(post_resp, reverse('password_reset_done'))
