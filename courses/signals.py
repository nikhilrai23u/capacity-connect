
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Enrollment, Certificate


@receiver(post_save, sender=Enrollment)
def generate_certificate(sender, instance, **kwargs):
    if instance.progress >= 100:
        Certificate.objects.get_or_create(enrollment=instance)
