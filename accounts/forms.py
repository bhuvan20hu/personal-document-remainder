"""Forms for user registration, login, profile, and notification preferences."""

from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm

User = get_user_model()


class RegisterForm(UserCreationForm):
    """User registration form with email uniqueness check and styled inputs."""

    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=True)
    phone_number = forms.CharField(max_length=20, required=False)

    class Meta:
        model = User
        fields = (
            'username',
            'first_name',
            'last_name',
            'email',
            'phone_number',
            'password1',
            'password2',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        placeholders = {
            'username': 'Choose a username',
            'first_name': 'First name',
            'last_name': 'Last name',
            'email': 'you@example.com',
            'phone_number': '+91 98765 43210 (optional)',
            'password1': 'Create a strong password',
            'password2': 'Confirm your password',
        }
        for name, field in self.fields.items():
            field.widget.attrs['class'] = 'form-control'
            if name in placeholders:
                field.widget.attrs['placeholder'] = placeholders[name]

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email


class LoginForm(AuthenticationForm):
    """Login form accepting either username or email."""

    username = forms.CharField(
        label='Username or Email',
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': 'Enter username or email', 'autofocus': True}
        ),
    )
    password = forms.CharField(
        label='Password',
        strip=False,
        widget=forms.PasswordInput(
            attrs={'class': 'form-control', 'placeholder': 'Enter your password'}
        ),
    )

    def clean(self):
        username_or_email = self.cleaned_data.get('username', '').strip()
        password = self.cleaned_data.get('password')

        if username_or_email and password:
            lookup_username = username_or_email
            if '@' in username_or_email:
                matched_user = User.objects.filter(email__iexact=username_or_email).first()
                if matched_user:
                    lookup_username = matched_user.username

            self.user_cache = authenticate(
                self.request,
                username=lookup_username,
                password=password,
            )
            if self.user_cache is None:
                raise self.get_invalid_login_error()
            self.confirm_login_allowed(self.user_cache)

        return self.cleaned_data


class ProfileUpdateForm(forms.ModelForm):
    """Form to update user profile details."""

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'phone_number')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        qs = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('This email address is already in use by another account.')
        return email


class NotificationPreferencesForm(forms.ModelForm):
    """Form to configure email reminder schedule and notification toggles."""

    class Meta:
        model = User
        fields = (
            'email_reminders_enabled',
            'in_app_notifications_enabled',
            'remind_30_days',
            'remind_15_days',
            'remind_7_days',
            'remind_1_day',
            'remind_on_expiry',
        )


class StyledPasswordChangeForm(PasswordChangeForm):
    """Password change form with consistent UI styling."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'
