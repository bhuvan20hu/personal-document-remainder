"""DRF Serializers for Documents, Family Members, Notifications, Renewals, and Settings."""

from django.contrib.auth import get_user_model
from rest_framework import serializers

from documents.models import Document, FamilyMember, Notification, RenewalHistory
from documents.validators import validate_document_file

User = get_user_model()


class FamilyMemberSerializer(serializers.ModelSerializer):
    document_count = serializers.SerializerMethodField()

    class Meta:
        model = FamilyMember
        fields = (
            'id',
            'name',
            'relationship',
            'email',
            'phone_number',
            'date_of_birth',
            'notes',
            'document_count',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'document_count', 'created_at', 'updated_at')

    def get_document_count(self, obj):
        return obj.documents.count()

    def validate(self, attrs):
        user = self.context['request'].user
        name = attrs.get('name', getattr(self.instance, 'name', '')).strip()
        relationship = attrs.get('relationship', getattr(self.instance, 'relationship', ''))
        qs = FamilyMember.objects.filter(user=user, name__iexact=name, relationship=relationship)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                'A family member with this name and relationship already exists.'
            )
        return attrs


class DocumentSerializer(serializers.ModelSerializer):
    remaining_days = serializers.IntegerField(read_only=True)
    expiry_status = serializers.CharField(read_only=True)
    expiry_status_label = serializers.CharField(read_only=True)
    remaining_days_display = serializers.CharField(read_only=True)
    owner_display = serializers.CharField(read_only=True)
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = (
            'id',
            'title',
            'category',
            'category_display',
            'family_member',
            'owner_display',
            'document_number',
            'issue_date',
            'expiry_date',
            'remaining_days',
            'expiry_status',
            'expiry_status_label',
            'remaining_days_display',
            'document_file',
            'original_filename',
            'file_size',
            'download_url',
            'description',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id',
            'original_filename',
            'file_size',
            'created_at',
            'updated_at',
        )

    def get_download_url(self, obj):
        if not obj.document_file:
            return None
        return f'/api/documents/{obj.id}/download/'

    def validate_family_member(self, value):
        if value and value.user_id != self.context['request'].user.id:
            raise serializers.ValidationError('Family member does not belong to your account.')
        return value

    def validate_document_file(self, value):
        if value:
            validate_document_file(value)
        return value

    def validate(self, attrs):
        issue_date = attrs.get('issue_date', getattr(self.instance, 'issue_date', None))
        expiry_date = attrs.get('expiry_date', getattr(self.instance, 'expiry_date', None))
        if issue_date and expiry_date and expiry_date < issue_date:
            raise serializers.ValidationError(
                {'expiry_date': 'Expiry date cannot be earlier than issue date.'}
            )
        return attrs

    def create(self, validated_data):
        uploaded = validated_data.get('document_file')
        if uploaded:
            validated_data['original_filename'] = uploaded.name
            validated_data['file_size'] = uploaded.size
        return super().create(validated_data)

    def update(self, instance, validated_data):
        uploaded = validated_data.get('document_file')
        if uploaded:
            if instance.document_file and instance.document_file.name:
                if instance.document_file.storage.exists(instance.document_file.name):
                    instance.document_file.storage.delete(instance.document_file.name)
            validated_data['original_filename'] = uploaded.name
            validated_data['file_size'] = uploaded.size
        return super().update(instance, validated_data)


class DocumentRenewSerializer(serializers.Serializer):
    new_expiry_date = serializers.DateField()
    renewal_date = serializers.DateField(required=False)
    new_document_number = serializers.CharField(required=False, allow_blank=True, max_length=100)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate_new_expiry_date(self, value):
        document = self.context.get('document')
        if document and document.expiry_date and value <= document.expiry_date:
            raise serializers.ValidationError(
                'New expiry date must be later than the current expiry date.'
            )
        return value


class NotificationSerializer(serializers.ModelSerializer):
    document_title = serializers.CharField(source='document.title', read_only=True, default=None)
    notification_type_display = serializers.CharField(
        source='get_notification_type_display',
        read_only=True,
    )

    class Meta:
        model = Notification
        fields = (
            'id',
            'document',
            'document_title',
            'notification_type',
            'notification_type_display',
            'title',
            'message',
            'is_read',
            'read_at',
            'reminder_days_before',
            'scheduled_for_expiry_date',
            'created_at',
        )
        read_only_fields = fields


class RenewalHistorySerializer(serializers.ModelSerializer):
    document_title = serializers.CharField(source='document.title', read_only=True)
    document_category = serializers.CharField(
        source='document.get_category_display',
        read_only=True,
    )

    class Meta:
        model = RenewalHistory
        fields = (
            'id',
            'document',
            'document_title',
            'document_category',
            'previous_expiry_date',
            'new_expiry_date',
            'renewal_date',
            'notes',
            'created_at',
        )
        read_only_fields = fields


class UserSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'phone_number',
            'email_reminders_enabled',
            'in_app_notifications_enabled',
            'remind_30_days',
            'remind_15_days',
            'remind_7_days',
            'remind_1_day',
            'remind_on_expiry',
        )
        read_only_fields = ('id', 'username')

    def validate_email(self, value):
        email = value.strip().lower()
        user = self.instance
        qs = User.objects.filter(email__iexact=email)
        if user:
            qs = qs.exclude(pk=user.pk)
        if qs.exists():
            raise serializers.ValidationError('This email address is already registered.')
        return email
