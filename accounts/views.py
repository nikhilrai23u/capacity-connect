
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from .models import UserProfile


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

    if profile.role == 'LEARNER':
        return redirect('learner_dashboard')

    elif profile.role == 'INSTRUCTOR':
        return redirect('instructor_dashboard')

    elif profile.role == 'ADMIN':
        return redirect('admin_analytics')

    return redirect('login')
