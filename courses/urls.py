from django.urls import path
from . import views

urlpatterns = [
    # Learner
    path('dashboard/', views.learner_dashboard, name='learner_dashboard'),
    path('catalog/', views.course_catalog, name='course_catalog'),
    path('enroll/<int:course_id>/', views.enroll_course, name='enroll_course'),
    path('quiz/<int:quiz_id>/', views.take_quiz, name='take_quiz'),
    path('certificate/<int:enrollment_id>/', views.view_certificate, name='view_certificate'),
    path('my-certificates/', views.my_certificates, name='my_certificates'),
    path('progress/<int:enrollment_id>/', views.update_progress, name='update_progress'),

    # Admin
    path('analytics/', views.admin_analytics, name='admin_analytics'),

    # Instructor
    path('instructor/', views.instructor_dashboard, name='instructor_dashboard'),
    path('create/', views.create_course, name='create_course'),
    path('manage/<int:course_id>/', views.manage_course, name='manage_course'),
    path('quiz/create/<int:course_id>/', views.create_quiz, name='create_quiz'),
    path('quiz/<int:quiz_id>/question/add/', views.add_question, name='add_question'),
    path('material/upload/<int:course_id>/', views.upload_material, name='upload_material'),

    path(
    'material/download/<int:material_id>/',
    views.download_material,
    name='download_material'
    ),
]