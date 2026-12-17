"""Utility functions for the newsletter application."""

import requests
from django.core.mail import EmailMessage, get_connection
from django.db.models import Q
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.authtoken.models import Token

from grabsomore.models import CustomUser
from .models import Publisher


def build_email(url, users, article):
    """Build notification email messages for users subscribed to a new article.

    :param str url: Absolute URL pointing to the newly approved article.
    :param QuerySet[CustomUser] | Iterable[CustomUser] users: Recipient users
        who should receive the notification.
    :param Article article: Newly approved :class:`Article` instance being
        announced.
    :return: List of unsent :class:`django.core.mail.EmailMessage` instances
        ready to be dispatched.
    :rtype: list[EmailMessage]
    """
    emails = []
    for user in users:
        subject = f"New article from subscriptions: {article.title}"
        body = (
            f"Hello {user.username},\n\n"
            "There is a new article from your subscriptions:\n\n"
            f"{url}"
        )

        # Create the email object addressed to the subscriber
        email = EmailMessage(subject, body, to=[user.email])
        emails.append(email)

    return emails


def get_publisher(pub_id):
    """Retrieve a :class:`Publisher` instance by its primary key.

    :param int | str | None pub_id: Primary key of the publisher to look up,
        or ``"none"`` when no publisher is associated.
    :return: Matching :class:`Publisher` instance, or ``None`` if ``pub_id``
        is ``"none"`` or no matching record exists.
    :rtype: Publisher | None
    """

    if pub_id == "none":
        return None
    try:
        return Publisher.objects.get(id=pub_id)
    except Publisher.DoesNotExist:
        return None


def check_can_edit(user, article):
    """Check whether a user has permission to edit or delete an article or
    newsletter.

    Editors can edit any item, while Journalists can only edit items they
    authored.

    :param CustomUser user: User attempting the edit or delete action.
    :param Article | Newsletter article: Object with an ``author`` attribute
        to check ownership against.
    :return: ``True`` if the user is allowed to edit the object, ``False``
        otherwise.
    :rtype: bool
    """

    if user.role == "Editor":
        return True
    if user.role == "Journalist":
        if article.author == user:
            return True
    return False


def check_can_approve(user, article):
    """Check whether a user can approve an unapproved article.

    :param CustomUser user: User attempting to approve the article.
    :param Article article: :class:`Article` instance being checked.
    :return: ``True`` if the user has the ``"Editor"`` role and the article
        is not yet approved, ``False`` otherwise.
    :rtype: bool
    """

    if user.role == "Editor":
        if article.approved:
            return False
        return True
    return False


def approve_article(request, article):
    """Approve an article, notify subscribers via email, and ping the approval
    API.

    Marks the article as approved with the current timestamp, sends email
    notifications via :func:`build_email` to all users subscribed to the
    article's author or publisher, and sends an authenticated POST request to
    ``/api/approved``.

    :param HttpRequest request: Current HTTP request containing the approving
        user.
    :param Article article: :class:`Article` instance to approve.
    :return: Error message string if token lookup fails or the API request
        encounters an error; otherwise ``None``.
    :rtype: str | None
    """
    # Mark the article as approved and record the approval timestamp
    with transaction.atomic():
        article.approved = True
        article.approved_date = timezone.now()
        article.save()

    # Query all users subscribed to the article's journalist or publisher
    if article.publisher is None:
        users = CustomUser.objects.filter(
            journalist_subscriptions=article.author
        )
    else:
        users = CustomUser.objects.filter(
            Q(journalist_subscriptions=article.author)
            | Q(publisher_subscriptions=article.publisher)
        ).distinct()

    # Send notification emails to all matched subscribers
    url = request.build_absolute_uri(
        reverse("newsletter:article", args=[article.id])
    )
    emails = build_email(url, users, article)
    get_connection().send_messages(emails)

    # Notify the internal approval API endpoint
    try:
        user = request.user
        token = Token.objects.get(user=user)
        data = {"article_id": article.id}
        target_url = request.build_absolute_uri(reverse("api_approved"))
        header = {"Authorization": f"token {token}"}
        response = requests.post(
            target_url, json=data, headers=header, timeout=10
        )
        response.raise_for_status()
        return None
    except Token.DoesNotExist:
        return "Error: Invalid token. Please log in again."
    except requests.exceptions.Timeout:
        return "Error: Approval API request timed out. Please try again later."
    except requests.exceptions.ConnectionError:
        return "Error: Could not reach the approval API service."
    except requests.exceptions.RequestException as exc:
        return f"Error: Approval API request failed ({exc})."
