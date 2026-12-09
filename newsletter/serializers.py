from rest_framework import serializers
from .models import Article, Newsletter, Publisher
from django.contrib.auth import get_user_model


class ArticleSerializer(serializers.ModelSerializer):
    """Serializer for the Article model."""
    class Meta:
        model = Article
        fields = [
            "title",
            "content",
            "author",
            "created_at",
            "publisher",
            "approved"
            ]


class NewsletterSerializer(serializers.ModelSerializer):
    """Serializer for the Newsletter model."""
    class Meta:
        model = Newsletter
        fields = [
            "title",
            "description",
            "author",
            "created_at",
            "articles"
        ]


class PublisherSerializer(serializers.ModelSerializer):
    """Serializer for the Publisher model."""
    class Meta:
        model = Publisher
        fields = ["name"]


class UserSerializer(serializers.ModelSerializer):
    """Serializer for the CustomUser model."""
    class Meta:
        User = get_user_model()
        model = User
        fields = [
            "username",
            "password",
            "email",
            "role",
            "publisher",
            "publisher_subscriptions",
            "journalist_subscriptions"
        ]
