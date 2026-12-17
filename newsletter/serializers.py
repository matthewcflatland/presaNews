"""Django REST Framework serializers for newsletter and user models."""

from rest_framework import serializers
from .models import Article, Newsletter, Publisher
from django.contrib.auth import get_user_model


class ArticleSerializer(serializers.ModelSerializer):
    """Serializer for the :class:`~newsletter.models.Article` model."""

    class Meta:
        """Metadata configuration for :class:`ArticleSerializer`."""
        model = Article
        fields = [
            "title",
            "content",
            "author",
            "created_at",
            "publisher",
            "approved",
        ]


class NewsletterSerializer(serializers.ModelSerializer):
    """Serializer for the :class:`~newsletter.models.Newsletter` model."""

    class Meta:
        """Metadata configuration for :class:`NewsletterSerializer`."""
        model = Newsletter
        fields = ["title", "description", "author", "created_at", "articles"]


class PublisherSerializer(serializers.ModelSerializer):
    """Serializer for the :class:`~newsletter.models.Publisher` model."""

    class Meta:
        """Metadata configuration for :class:`PublisherSerializer`."""
        model = Publisher
        fields = ["name", "creator"]


class UserSerializer(serializers.ModelSerializer):
    """Serializer for the :class:`~grabsomore.models.CustomUser` model."""

    class Meta:
        """Metadata configuration for :class:`UserSerializer`."""
        User = get_user_model()
        model = User
        fields = [
            "username",
            "password",
            "email",
            "role",
            "publisher",
            "publisher_subscriptions",
            "journalist_subscriptions",
        ]
        extra_kwargs = {
            "password": {"write_only": True},
        }
