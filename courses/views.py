from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Avg
from django.http import FileResponse

from .models import (
    Enrollment, Course, Quiz, QuizAttempt, QuizAnswer,
    Certificate, LearningMaterial, Question
)
from accounts.models import UserProfile


# ── Learner: Dashboard ────────────────────────────────────────────────────────

@login_required
def learner_dashboard(request):
    profile = getattr(request.user, 'userprofile', None)
    if not profile or profile.role != 'LEARNER':
        return redirect('dashboard')

    enrollments = Enrollment.objects.filter(
        learner=request.user
    ).select_related('course').prefetch_related('course__quizzes', 'course__materials')

    return render(request, 'courses/learner_dashboard.html', {
        'enrollments': enrollments
    })


# ── Learner: Course Catalog ───────────────────────────────────────────────────

@login_required
def course_catalog(request):
    courses = Course.objects.filter(is_active=True).select_related('instructor')

    # Tag which courses the user is already enrolled in
    enrolled_ids = set(
        Enrollment.objects.filter(learner=request.user).values_list('course_id', flat=True)
    )

    return render(request, 'courses/course_catalog.html', {
        'courses': courses,
        'enrolled_ids': enrolled_ids,
    })


# ── Learner: Enroll in course ─────────────────────────────────────────────────

@login_required
def enroll_course(request, course_id):
    if request.method == 'POST':
        course = get_object_or_404(Course, id=course_id, is_active=True)
        _, created = Enrollment.objects.get_or_create(
            learner=request.user,
            course=course
        )
        if created:
            messages.success(request, f'You are now enrolled in "{course.title}"!')
        else:
            messages.info(request, 'You are already enrolled in this course.')
    return redirect('course_catalog')


# ── Learner: Take quiz ────────────────────────────────────────────────────────

@login_required
def take_quiz(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id)

    enrolled = Enrollment.objects.filter(
        learner=request.user,
        course=quiz.course
    ).exists()

    if not enrolled:
        messages.error(request, 'You must be enrolled to attempt this quiz.')
        return redirect('course_catalog')

    questions = quiz.questions.all()

    if request.method == 'POST':
        attempt = QuizAttempt.objects.create(learner=request.user, quiz=quiz)
        correct_count = 0

        for question in questions:
            answer = request.POST.get(f'question_{question.id}')
            if answer in ['A', 'B', 'C', 'D']:
                is_correct = answer == question.correct_answer
                if is_correct:
                    correct_count += 1
                QuizAnswer.objects.create(
                    attempt=attempt,
                    question=question,
                    selected_answer=answer,
                    is_correct=is_correct
                )

        total_questions = questions.count()
        attempt.score = (
            round(correct_count * quiz.total_marks / total_questions)
            if total_questions else 0
        )
        attempt.save()

        # Update enrollment progress (highest score so far)
        enrollment = Enrollment.objects.filter(
            learner=request.user, course=quiz.course
        ).first()
        if enrollment and total_questions > 0:
            score_pct = round(correct_count * 100 / total_questions)
            if score_pct > enrollment.progress:
                enrollment.progress = score_pct
                enrollment.save()

        return render(request, 'courses/quiz_result.html', {
            'attempt': attempt,
            'quiz': quiz,
            'correct_count': correct_count,
            'total_questions': total_questions,
        })

    return render(request, 'courses/take_quiz.html', {
        'quiz': quiz,
        'questions': questions,
    })


# ── Learner: Update progress manually ────────────────────────────────────────

@login_required
def update_progress(request, enrollment_id):
    if request.method == 'POST':
        enrollment = get_object_or_404(
            Enrollment,
            id=enrollment_id,
            learner=request.user
        )
        try:
            new_progress = int(request.POST.get('progress', 0))
            new_progress = max(0, min(100, new_progress))
        except (TypeError, ValueError):
            new_progress = enrollment.progress

        if new_progress > enrollment.progress:
            enrollment.progress = new_progress
            enrollment.save()
            if new_progress == 100:
                messages.success(request, '🎉 Course completed! Your certificate is ready.')
            else:
                messages.success(request, f'Progress updated to {new_progress}%.')
    return redirect('learner_dashboard')


# ── Learner: Certificates ─────────────────────────────────────────────────────

@login_required
def view_certificate(request, enrollment_id):
    enrollment = get_object_or_404(Enrollment, id=enrollment_id, learner=request.user)
    if enrollment.progress < 100:
        messages.error(request, 'Complete the course to earn your certificate.')
        return redirect('learner_dashboard')
    certificate, _ = Certificate.objects.get_or_create(enrollment=enrollment)
    return render(request, 'courses/certificate.html', {
        'certificate': certificate,
        'enrollment': enrollment
    })


@login_required
def my_certificates(request):
    certificates = Certificate.objects.filter(
        enrollment__learner=request.user
    ).select_related('enrollment__course')
    return render(request, 'courses/my_certificates.html', {
        'certificates': certificates
    })


# ── Admin Analytics ───────────────────────────────────────────────────────────

@login_required
def admin_analytics(request):
    profile = getattr(request.user, 'userprofile', None)
    if not (request.user.is_staff or (profile and profile.role == 'ADMIN')):
        return redirect('dashboard')

    profiles = UserProfile.objects.all()
    total_learners = profiles.filter(role='LEARNER').count()
    total_instructors = profiles.filter(role='INSTRUCTOR').count()
    total_courses = Course.objects.count()
    active_courses = Course.objects.filter(is_active=True).count()
    total_enrollments = Enrollment.objects.count()
    completed_courses = Enrollment.objects.filter(progress=100).count()
    average_progress = Enrollment.objects.aggregate(avg=Avg('progress'))['avg'] or 0
    recent_enrollments = Enrollment.objects.select_related(
        'learner', 'course'
    ).order_by('-enrolled_at')[:8]

    return render(request, 'courses/admin_analytics.html', {
        'total_learners': total_learners,
        'total_instructors': total_instructors,
        'total_courses': total_courses,
        'active_courses': active_courses,
        'total_enrollments': total_enrollments,
        'completed_courses': completed_courses,
        'average_progress': round(average_progress),
        'recent_enrollments': recent_enrollments,
    })


# ── Instructor: Dashboard ─────────────────────────────────────────────────────

@login_required
def instructor_dashboard(request):
    profile = getattr(request.user, 'userprofile', None)
    if not profile or profile.role != 'INSTRUCTOR':
        return redirect('dashboard')

    instructor_courses = Course.objects.filter(
        instructor=request.user
    ).prefetch_related('quizzes', 'enrollments').order_by('-created_at')

    total_students = Enrollment.objects.filter(
        course__instructor=request.user
    ).values('learner').distinct().count()

    return render(request, 'courses/instructor_dashboard.html', {
        'courses': instructor_courses,
        'total_students': total_students,
    })


# ── Instructor: Create Course ─────────────────────────────────────────────────

@login_required
def create_course(request):
    profile = getattr(request.user, 'userprofile', None)
    if not profile or profile.role != 'INSTRUCTOR':
        return redirect('dashboard')

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        duration = request.POST.get('duration')

        try:
            duration_hours = int(duration)
        except (TypeError, ValueError):
            duration_hours = 0

        if title and description and duration_hours > 0:
            Course.objects.create(
                title=title,
                description=description,
                duration=duration_hours,
                instructor=request.user
            )
            messages.success(request, 'Course created successfully!')
            return redirect('instructor_dashboard')

        messages.error(request, 'Please fill in all fields with valid values.')

    return render(request, 'courses/create_course.html')


# ── Instructor: Manage Course (quizzes + materials + students) ────────────────

@login_required
def manage_course(request, course_id):
    profile = getattr(request.user, 'userprofile', None)
    if not profile or profile.role != 'INSTRUCTOR':
        return redirect('dashboard')

    course = get_object_or_404(Course, id=course_id, instructor=request.user)
    quizzes = course.quizzes.prefetch_related('questions').all()
    materials = course.materials.all()
    enrollments = course.enrollments.select_related('learner').all()

    return render(request, 'courses/manage_course.html', {
        'course': course,
        'quizzes': quizzes,
        'materials': materials,
        'enrollments': enrollments,
    })


# ── Instructor: Create Quiz ───────────────────────────────────────────────────

@login_required
def create_quiz(request, course_id):
    profile = getattr(request.user, 'userprofile', None)
    if not profile or profile.role != 'INSTRUCTOR':
        return redirect('dashboard')

    course = get_object_or_404(Course, id=course_id, instructor=request.user)

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        try:
            total_marks = int(request.POST.get('total_marks', 10))
        except (TypeError, ValueError):
            total_marks = 10

        if title:
            quiz = Quiz.objects.create(course=course, title=title, total_marks=total_marks)
            messages.success(request, f'Quiz "{title}" created. Now add questions.')
            return redirect('add_question', quiz_id=quiz.id)
        messages.error(request, 'Please enter a quiz title.')

    return render(request, 'courses/create_quiz.html', {'course': course})


# ── Instructor: Add Question to Quiz ─────────────────────────────────────────

@login_required
def add_question(request, quiz_id):
    profile = getattr(request.user, 'userprofile', None)
    if not profile or profile.role != 'INSTRUCTOR':
        return redirect('dashboard')

    quiz = get_object_or_404(Quiz, id=quiz_id, course__instructor=request.user)

    if request.method == 'POST':
        action = request.POST.get('action', 'save_done')
        question_text = request.POST.get('question_text', '').strip()
        option_a = request.POST.get('option_a', '').strip()
        option_b = request.POST.get('option_b', '').strip()
        option_c = request.POST.get('option_c', '').strip()
        option_d = request.POST.get('option_d', '').strip()
        correct_answer = request.POST.get('correct_answer', '').strip().upper()

        if question_text and option_a and option_b and option_c and option_d and correct_answer in ['A', 'B', 'C', 'D']:
            Question.objects.create(
                quiz=quiz,
                question_text=question_text,
                option_a=option_a,
                option_b=option_b,
                option_c=option_c,
                option_d=option_d,
                correct_answer=correct_answer,
            )
            messages.success(request, 'Question added!')
            if action == 'save_add':
                return redirect('add_question', quiz_id=quiz.id)
            else:
                return redirect('manage_course', course_id=quiz.course.id)
        else:
            messages.error(request, 'Please fill in all fields and select the correct answer.')

    existing_questions = quiz.questions.all()
    return render(request, 'courses/add_question.html', {
        'quiz': quiz,
        'existing_questions': existing_questions,
    })


# ── Instructor: Upload Learning Material ─────────────────────────────────────

@login_required
def upload_material(request, course_id):
    profile = getattr(request.user, 'userprofile', None)
    if not profile or profile.role != 'INSTRUCTOR':
        return redirect('dashboard')

    course = get_object_or_404(
        Course, id=course_id, instructor=request.user
    )

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        uploaded_file = request.FILES.get('file')

        allowed_extensions = ['.pdf', '.ppt', '.pptx', '.docx']
        
        if not title or not uploaded_file:
            messages.error(request, 'Please provide a title and select a file.')
        elif not uploaded_file.name.lower().endswith(tuple(allowed_extensions)):
            messages.error(request, 'Only PDF, PPT, PPTX and DOCX files are allowed.')
        else:
            LearningMaterial.objects.create(
                course=course,
                title=title,
                file=uploaded_file
            )
            messages.success(request, 'Material uploaded successfully!')
            return redirect('manage_course', course_id=course.id)

    return render(request, 'courses/upload_material.html', {
        'course': course
    })



@login_required
def download_material(request, material_id):
    material = get_object_or_404(
        LearningMaterial,
        id=material_id
    )

    # Only enrolled learners can download materials
    enrolled = Enrollment.objects.filter(
        learner=request.user,
        course=material.course
    ).exists()

    if not enrolled:
        messages.error(request, 'You are not enrolled in this course.')
        return redirect('course_catalog')

    return FileResponse(
        material.file.open('rb'),
        as_attachment=True,
        filename=material.file.name.split('/')[-1]
    )
