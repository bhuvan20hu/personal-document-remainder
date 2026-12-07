"""Views for user authentication, registration, and account settings."""

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import (
    LoginForm,
    NotificationPreferencesForm,
    ProfileUpdateForm,
    RegisterForm,
    StyledPasswordChangeForm,
)


def register_view(request):
    """Register a new user account and sign them in."""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                f"Welcome, {user.display_name}! Your Personal Document Vault is ready.",
            )
            return redirect('dashboard')
        messages.error(request, 'Please correct the errors below to create your account.')
    else:
        form = RegisterForm()

    return render(request, 'register.html', {'form': form})


def login_view(request):
    """Authenticate an existing user by username or email."""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            next_url = request.POST.get('next') or request.GET.get('next')
            messages.success(request, f"Welcome back, {user.display_name}!")
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            return redirect('dashboard')
        messages.error(request, 'Invalid username/email or password.')
    else:
        form = LoginForm(request)

    return render(request, 'login.html', {'form': form, 'next': request.GET.get('next', '')})


@require_POST
def logout_view(request):
    """Log out the current user via POST for CSRF safety."""
    logout(request)
    messages.info(request, 'You have been securely logged out.')
    return redirect('index')


@login_required
def settings_view(request):
    """Manage user profile, password, and email/in-app reminder preferences."""
    user = request.user
    active_tab = request.GET.get('tab', 'profile')

    profile_form = ProfileUpdateForm(instance=user)
    password_form = StyledPasswordChangeForm(user=user)
    preferences_form = NotificationPreferencesForm(instance=user)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'update_profile':
            active_tab = 'profile'
            profile_form = ProfileUpdateForm(request.POST, instance=user)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, 'Profile details updated successfully.')
                return redirect('settings')
            messages.error(request, 'Please fix the errors in your profile details.')

        elif action == 'change_password':
            active_tab = 'security'
            password_form = StyledPasswordChangeForm(user=user, data=request.POST)
            if password_form.is_valid():
                updated_user = password_form.save()
                update_session_auth_hash(request, updated_user)
                messages.success(request, 'Your password has been updated securely.')
                return redirect('/settings/?tab=security')
            messages.error(request, 'Could not update password. Please review the errors.')

        elif action == 'update_preferences':
            active_tab = 'notifications'
            preferences_form = NotificationPreferencesForm(request.POST, instance=user)
            if preferences_form.is_valid():
                preferences_form.save()
                messages.success(request, 'Notification and reminder preferences saved.')
                return redirect('/settings/?tab=notifications')
            messages.error(request, 'Could not save preferences.')

    context = {
        'profile_form': profile_form,
        'password_form': password_form,
        'preferences_form': preferences_form,
        'active_tab': active_tab,
        'recent_reminders': user.reminder_logs.select_related('document')[:10],
    }
    return render(request, 'settings.html', context)
