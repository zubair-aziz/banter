from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    email = models.EmailField("email address", unique=True)
    display_name = models.CharField(max_length=80, blank=True)
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True)
    title = models.CharField(max_length=120, blank=True)
    status_text = models.CharField(max_length=120, blank=True)
    status_emoji = models.CharField(max_length=16, blank=True)
    timezone = models.CharField(max_length=50, default="UTC")
    last_seen_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.username
