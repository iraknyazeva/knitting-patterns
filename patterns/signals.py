from django.db.models.signals import post_save
from django.contrib.auth.models import User
from django.dispatch import receiver
from .models import Profile
from django.db import transaction
from django.db.models.signals import post_delete
from .models import Pattern


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    # на случай, если профиль по какой-то причине не создался
    if not hasattr(instance, 'profile'):
        Profile.objects.create(user=instance)
    instance.profile.save()

@receiver(post_delete, sender=Pattern)
def delete_pattern_preview(sender, instance, **kwargs):
    if instance.preview_image:
        storage = instance.preview_image.storage
        file_name = instance.preview_image.name

        transaction.on_commit(
            lambda: storage.delete(file_name),
            using=kwargs.get('using')
        )