"""Management command to seed realistic sample data for local demonstration and manual testing."""

from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from documents.models import Document, FamilyMember, Notification, RenewalHistory

User = get_user_model()


class Command(BaseCommand):
    help = 'Create a demo user and realistic sample documents across all expiry states.'

    def handle(self, *args, **options):
        today = timezone.localdate()
        user, created = User.objects.get_or_create(
            username='demo',
            defaults={
                'email': 'demo@docvault.local',
                'first_name': 'Aarav',
                'last_name': 'Sharma',
                'phone_number': '+91 98765 43210',
            },
        )
        if created:
            user.set_password('DemoPass123!')
            user.save()
            self.stdout.write(self.style.SUCCESS('Created demo user: demo / DemoPass123!'))
        else:
            self.stdout.write('Demo user "demo" already exists.')

        spouse, _ = FamilyMember.objects.get_or_create(
            user=user,
            name='Priya Sharma',
            relationship='spouse',
            defaults={'email': 'priya@docvault.local'},
        )
        father, _ = FamilyMember.objects.get_or_create(
            user=user,
            name='Rajesh Sharma',
            relationship='father',
        )

        sample_docs = [
            {
                'title': 'Honda City Comprehensive Insurance',
                'category': 'vehicle_insurance',
                'family_member': None,
                'document_number': 'POL-9948210',
                'issue_date': today - timedelta(days=358),
                'expiry_date': today + timedelta(days=7),
                'description': 'Annual comprehensive car insurance policy.',
            },
            {
                'title': 'Indian Passport - Aarav Sharma',
                'category': 'passport',
                'family_member': None,
                'document_number': 'Z4829103',
                'issue_date': today - timedelta(days=3000),
                'expiry_date': today + timedelta(days=650),
                'description': 'International travel passport.',
            },
            {
                'title': 'Driving Licence - Priya Sharma',
                'category': 'driving_licence',
                'family_member': spouse,
                'document_number': 'MH12-20190048112',
                'issue_date': today - timedelta(days=364),
                'expiry_date': today + timedelta(days=1),
                'description': 'LMV + MCWG driving licence.',
            },
            {
                'title': 'Vehicle RC - Hyundai i20',
                'category': 'vehicle_rc',
                'family_member': spouse,
                'document_number': 'MH12PQ4821',
                'issue_date': today - timedelta(days=1400),
                'expiry_date': today + timedelta(days=18),
                'description': 'Registration certificate valid for 15 years.',
            },
            {
                'title': 'Senior Citizen Health & Driving Permit',
                'category': 'driving_licence',
                'family_member': father,
                'document_number': 'MH12-20040011902',
                'issue_date': today - timedelta(days=1830),
                'expiry_date': today - timedelta(days=4),
                'description': 'Needs immediate renewal at RTO.',
            },
            {
                'title': 'Aadhaar Card - Aarav Sharma',
                'category': 'aadhaar_card',
                'family_member': None,
                'document_number': 'XXXX-XXXX-4821',
                'issue_date': today - timedelta(days=2500),
                'expiry_date': None,
                'description': 'Permanent national identity document.',
            },
            {
                'title': 'PAN Card - Priya Sharma',
                'category': 'pan_card',
                'family_member': spouse,
                'document_number': 'ABCDE1234F',
                'issue_date': today - timedelta(days=2000),
                'expiry_date': None,
                'description': 'Permanent Account Number card.',
            },
            {
                'title': 'B.Tech Degree Certificate',
                'category': 'educational_certificates',
                'family_member': None,
                'document_number': 'UNI-2018-7741',
                'issue_date': today - timedelta(days=2200),
                'expiry_date': None,
                'description': 'University graduation degree certificate.',
            },
        ]

        created_docs = []
        for item in sample_docs:
            doc, was_created = Document.objects.get_or_create(
                user=user,
                title=item['title'],
                defaults=item,
            )
            created_docs.append(doc)
            if was_created:
                self.stdout.write(f'  + Added document: {doc.title}')

        # Add a sample renewal history entry on the first doc if none exists
        first_doc = created_docs[0]
        if not first_doc.renewals.exists():
            RenewalHistory.objects.create(
                user=user,
                document=first_doc,
                previous_expiry_date=today - timedelta(days=358),
                new_expiry_date=first_doc.expiry_date,
                renewal_date=today - timedelta(days=358),
                notes='Previous annual insurance renewal.',
            )

        # Add sample in-app notifications if none exist
        if not Notification.objects.filter(user=user).exists():
            Notification.objects.create(
                user=user,
                document=created_docs[2],
                notification_type='critical',
                title='Driving Licence - Priya Sharma expires in 1 day',
                message='Urgent action required: Driving Licence expires tomorrow.',
                reminder_days_before=1,
                scheduled_for_expiry_date=created_docs[2].expiry_date,
            )
            Notification.objects.create(
                user=user,
                document=created_docs[0],
                notification_type='urgent',
                title='Honda City Comprehensive Insurance expires in 7 days',
                message='Your Vehicle Insurance is going to expire in 7 days.',
                reminder_days_before=7,
                scheduled_for_expiry_date=created_docs[0].expiry_date,
            )
            Notification.objects.create(
                user=user,
                document=created_docs[4],
                notification_type='expired',
                title='Senior Citizen Health & Driving Permit has expired',
                message='Document expired 4 days ago. Renew and update expiry date.',
                reminder_days_before=-1,
                scheduled_for_expiry_date=created_docs[4].expiry_date,
            )

        self.stdout.write(self.style.SUCCESS('Demo data ready!'))
