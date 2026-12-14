import requests
from grabsomore.models import CustomUser
from rest_framework.authtoken.models import Token
from django.core.mail import EmailMessage, get_connection
from django.urls import reverse
from django.db.models import Q
from datetime import datetime
from .models import Publisher


def build_email(users, article):
    """
    Build email objects for a list of users with a new approved article
    notification.
    """
    emails = []
    for user in users:
        # Email subject line
        subject = f"New article from subscriptions: {article.title}"

        # Email message body
        body = (f"Hello {user.username},\n\n"
                "There is a new article from your subscriptions:\n\n"
                f"http://127.0.0.1:8000/newsletter/article/{article.id}"
                )

        # Create the email object, setting the recipient to the user's email
        email = EmailMessage(subject, body, to=[user.email])
        emails.append(email)

    return emails  # Return the email object so it can be sent later


def get_publisher(pub_id):
    """
    Retrieve a publisher object based on its ID.
    If the ID is "none" or the publisher does not exist, return None.
    """
    if pub_id == "none":
        return None
    else:
        try:
            return Publisher.objects.get(id=pub_id)
        except Publisher.DoesNotExist:
            return None


def check_can_edit(user, article):
    """
    Check if the given user is the author of the specified article.
    Returns True if the user is the author, False otherwise.
    """
    if user.role == "Editor":
        return True
    if user.role == "Journalist":
        if article.author == user:
            return True
    return False


def check_can_approve(user, article):
    """
    Check if the given user has the role of Editor and
    article approval status.
    Returns True if the user can approve articles and
    article is not yet approved, False otherwise.
    """
    if user.role == "Editor":
        if article.approved:
            return False
        return True
    return False


def approve_article(request, article):
    """emails all subscribed users with newly approved article"""
    # Sets article to approved and the date it was approved.
    article.approved = True
    article.approved_date = datetime.now()
    article.save()

    # Query all users that have subscribed to approved article
    # journalist or publisher.
    if article.publisher is None:
        users = CustomUser.objects.filter(
            journalist_subscriptions=article.author)
    else:
        users = CustomUser.objects.filter(
            Q(journalist_subscriptions=article.author) |
            Q(publisher_subscriptions=article.publisher)
            ).distinct()

    # Sends the emails of the approved article to subscribed readers.
    emails = build_email(users, article)
    get_connection().send_messages(emails)

    # Sends POST request to /api/approved
    try:
        user = request.user
        token = Token.objects.get(user=user)
        data = {"article_id": article.id}
        url = reverse('api_approved')
        header = {"Authorization": f"token {token}"}
        requests.post(
            f"http://localhost:8000{url}",
            json=data,
            headers=header)
    except (Token.DoesNotExist):
        return (
            "Error: Invalid token. Please log in again."
        )
    except requests.exceptions.Timeout:
        return (
            "Error: Request timed out. Please try again later."
        )


def create_publisher(new_publisher):

    if new_publisher == "" or new_publisher == "Optional":
        publisher = None

    else:
        publisher = Publisher.objects.get_or_create(name=new_publisher)[0]

    return publisher
