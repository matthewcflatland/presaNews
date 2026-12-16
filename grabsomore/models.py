"""Database models for custom users and password reset tokens."""

from django.db import models
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from newsletter.models import Publisher


class ResetToken(models.Model):
    """Model storing password reset tokens for users.

    Each token is unique and has an expiration timestamp.

    :ivar CustomUser user: User account that requested the password reset.
    :ivar str token: Unique token string stored in the database.
    :ivar datetime.datetime expiry_date: Timestamp when the reset token
        expires.
    :ivar bool used: Whether the token has already been used.
    """
    # Reference to the user who requested the password reset
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE
    )
    # Token string, unique to avoid duplicates
    token = models.CharField(max_length=255, unique=True)
    # When this token expires
    expiry_date = models.DateTimeField()
    # Whether this token has already been used
    used = models.BooleanField(default=False)

    def __str__(self):
        """Return a short summary string for debugging.

        :return: Summary containing the username, token prefix, and used flag.
        :rtype: str
        """
        # Show a short summary for easier debugging
        return (f"ResetToken(user={self.user.username},"
                f"token={self.token[:10]}..., used={self.used})")


class CustomUser(AbstractUser):
    """Custom user model extending
    :class:`django.contrib.auth.models.AbstractUser`.

    :ivar str email: Unique email address required for the user account.
    :ivar str | None role: Optional account role label (such as ``"Reader"``,
        ``"Editor"``, or ``"Journalist"``).
    :ivar QuerySet[Publisher] publisher: Publishers associated with the user.
    :ivar QuerySet[Publisher] publisher_subscriptions: Publishers the user is
        subscribed to.
    :ivar QuerySet[CustomUser] journalist_subscriptions: Journalists the user
        is subscribed to.
    """
    email = models.EmailField(unique=True, null=False, blank=False)
    role = models.CharField(max_length=10, null=True, blank=True)

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email']

    publisher = models.ManyToManyField(
        Publisher, blank=True
        )

    publisher_subscriptions = models.ManyToManyField(
        Publisher, related_name="subscriptions_publisher",
        blank=True
        )

    journalist_subscriptions = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="subscriptions_journalist",
        blank=True
        )

    def __str__(self):
        """Return the username as the string representation.

        :return: Username of the user account.
        :rtype: str
        """
        return self.username
