from django.db.models.signals import post_save, post_delete
from django.contrib.auth.models import User
from django.dispatch import receiver
from django.db import transaction
from django.db.models import F

from .models import Profile, Pattern, Like


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):

    if created:
        Profile.objects.create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):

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


@receiver(post_save, sender=Like)
def increase_likes_count(
    sender,
    instance,
    created,
    raw,
    using,
    **kwargs
):

    if created and not raw:

        Pattern.objects.using(using).filter(
            pk=instance.pattern_id
        ).update(
            likes_count=F('likes_count') + 1
        )


@receiver(post_delete, sender=Like)
def decrease_likes_count(
    sender,
    instance,
    using,
    **kwargs
):

    Pattern.objects.using(using).filter(
        pk=instance.pattern_id,
        likes_count__gt=0
    ).update(
        likes_count=F('likes_count') - 1
    )