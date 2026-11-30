
from django.shortcuts import redirect, render
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout
from django.contrib import messages

from .models import UserProfile
from .forms import SignupForm


def home(request):
    if request.user.is_authenticated:
        return dashboard(request)

    return redirect('login')


@login_required
def dashboard(request):
    default_role = 'ADMIN' if request.user.is_staff else 'LEARNER'

    profile, created = UserProfile.objects.get_or_create(
        user=request.user,
        defaults={'role': default_role}
    )

    if profile.role == 'INSTRUCTOR' and not profile.is_approved:
        logout(request)
        messages.error(
            request,
            'Your instructor account is awaiting admin approval.'
        )
        return redirect('login')

    if profile.role == 'LEARNER':
        return redirect('learner_dashboard')

    elif profile.role == 'INSTRUCTOR':
        return redirect('instructor_dashboard')

    elif profile.role == 'ADMIN':
        return redirect('admin_analytics')

    return redirect('login')


def signup(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = SignupForm(request.POST)

        if form.is_valid():
            user = form.save()
            role = form.cleaned_data['role']

            UserProfile.objects.create(
                user=user,
                role=role,
                is_approved=(role == 'LEARNER')
            )

            if role == 'LEARNER':
                login(request, user)
                messages.success(
                    request,
                    'Account created successfully!'
                )
                return redirect('home')

            messages.success(
                request,
                'Registration submitted! Please wait for admin approval.'
            )
            return redirect('login')

    else:
        form = SignupForm()

    return render(
        request,
        'registration/signup.html',
        {'form': form}
    )
