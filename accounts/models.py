from django.db import models
from django.contrib.auth.models import User

class UserProfile(models.Model):

    ROLE_CHOICES = [
        ('ADMIN', 'Admin'),
        ('INSTRUCTOR', 'Instructor'),
        ('LEARNER', 'Learner'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='LEARNER'
    )

    department = models.CharField(
        max_length=100,
        blank=True
    )

    is_approved = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.username} - {self.role}"