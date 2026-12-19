from django.db.models.signals import post_delete
from django.dispatch import receiver

from config.files import delete_file_after_commit

from .models import Message


@receiver(post_delete, sender=Message)
def delete_photo_file(instance, **kwargs):
    delete_file_after_commit(instance.image)
