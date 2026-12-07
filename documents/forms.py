"""Forms for Documents, Family Members, and Document Renewals."""

from django import forms
from django.utils import timezone
from .models import Document, FamilyMember


class DocumentForm(forms.ModelForm):
    """Form to create or edit a personal/family document."""

    remove_file = forms.BooleanField(
        required=False,
        label='Remove existing uploaded file',
    )

    class Meta:
        model = Document
        fields = (
            'title',
            'category',
            'family_member',
            'document_number',
            'issue_date',
            'expiry_date',
            'document_file',
            'description',
        )
        widgets = {
            'issue_date': forms.DateInput(attrs={'type': 'date'}),
            'expiry_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        if user is not None:
            self.fields['family_member'].queryset = FamilyMember.objects.filter(user=user)
        self.fields['family_member'].empty_label = 'Self (Account Owner)'
        self.fields['family_member'].required = False

        placeholders = {
            'title': 'e.g., Honda City Vehicle Insurance',
            'document_number': 'e.g., DL-1420210012345 (optional)',
            'description': 'Add policy details, issuing authority, or renewal notes...',
        }
        for name, field in self.fields.items():
            if name == 'remove_file':
                continue
            field.widget.attrs['class'] = 'form-control'
            if name in placeholders:
                field.widget.attrs['placeholder'] = placeholders[name]

        self.fields['document_file'].widget.attrs.update({
            'accept': '.pdf,.jpg,.jpeg,.png',
        })

    def clean_family_member(self):
        member = self.cleaned_data.get('family_member')
        if member and self.user and member.user_id != self.user.id:
            raise forms.ValidationError('Selected family member does not belong to your account.')
        return member

    def clean(self):
        cleaned_data = super().clean()
        issue_date = cleaned_data.get('issue_date')
        expiry_date = cleaned_data.get('expiry_date')
        if issue_date and expiry_date and expiry_date < issue_date:
            self.add_error('expiry_date', 'Expiry date cannot be earlier than the issue date.')
        return cleaned_data


class FamilyMemberForm(forms.ModelForm):
    """Form to create or edit a family member."""

    class Meta:
        model = FamilyMember
        fields = ('name', 'relationship', 'email', 'phone_number', 'date_of_birth', 'notes')
        widgets = {
            'date_of_birth': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        placeholders = {
            'name': 'Full name',
            'email': 'Optional email address',
            'phone_number': 'Optional phone number',
            'notes': 'Optional notes...',
        }
        for name, field in self.fields.items():
            field.widget.attrs['class'] = 'form-control'
            if name in placeholders:
                field.widget.attrs['placeholder'] = placeholders[name]

    def clean(self):
        cleaned_data = super().clean()
        name = (cleaned_data.get('name') or '').strip()
        relationship = cleaned_data.get('relationship')
        if self.user and name and relationship:
            qs = FamilyMember.objects.filter(
                user=self.user,
                name__iexact=name,
                relationship=relationship,
            )
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    'You already have a family member with this name and relationship.'
                )
        return cleaned_data


class DocumentRenewalForm(forms.Form):
    """Form to renew a document and log previous vs. new expiry dates."""

    new_expiry_date = forms.DateField(
        label='New Expiry Date',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
    )
    renewal_date = forms.DateField(
        label='Renewal Date',
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
    )
    new_document_number = forms.CharField(
        label='Updated Document Number (optional)',
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Leave blank to keep current'}),
    )
    notes = forms.CharField(
        label='Renewal Notes (optional)',
        required=False,
        widget=forms.Textarea(attrs={'rows': 2, 'class': 'form-control', 'placeholder': 'e.g., Renewed online for 5 years'}),
    )

    def __init__(self, *args, document=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.document = document

    def clean_new_expiry_date(self):
        new_expiry = self.cleaned_data['new_expiry_date']
        if self.document and self.document.expiry_date and new_expiry <= self.document.expiry_date:
            raise forms.ValidationError(
                'New expiry date must be later than the current expiry date.'
            )
        return new_expiry
