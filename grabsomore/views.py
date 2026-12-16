"""Authentication, registration, landing, and password reset views for
grabsomore."""

import os
import secrets
from datetime import timedelta
from hashlib import sha256

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ObjectDoesNotExist
from django.core.mail import EmailMessage
from django.db import IntegrityError, transaction
from django.http import HttpResponseRedirect
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from dotenv import load_dotenv
from rest_framework.authtoken.models import Token

from .models import CustomUser, ResetToken
from .utils import create_editor, create_journalist, create_reader

# Load environment variables from .env (e.g., EMAIL_HOST_USER)
load_dotenv()


def login_user(request):
    """Render the login page and authenticate user credentials on submission.

    On successful authentication, establishes a 30-day session and stores the
    user's ID and username in the session dictionary.

    :param HttpRequest request: Incoming HTTP request.
    :return: Redirect to the welcome page on success, or rendered
        ``grabsomore/login.html`` template.
    :rtype: HttpResponse | HttpResponseRedirect
    """
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)

            # Configure session persistence for 30 days
            expiry_seconds = 30 * 24 * 60 * 60
            if expiry_seconds > 0:
                request.session.set_expiry(expiry_seconds)

            request.session["user_id"] = user.id
            request.session["username"] = user.username

            return HttpResponseRedirect(reverse("grabsomore:welcome"))
        else:
            return render(
                request,
                "grabsomore/login.html",
                {"error": "Invalid credentials"},
            )

    return render(request, "grabsomore/login.html")


def account_selector(request):
    """Render the account-type selection step prior to user registration.

    :param HttpRequest request: Incoming HTTP request.
    :return: Rendered ``grabsomore/account_type.html`` on ``GET``, or
        ``grabsomore/register.html`` pre-populated with ``account_type`` on
        ``POST``.
    :rtype: HttpResponse
    """
    if request.method == "POST":
        account_type = request.POST.get("account_type")

        return render(
            request,
            "grabsomore/register.html",
            {"account_type": account_type},
        )

    return render(request, "grabsomore/account_type.html")


def register_user(request):
    """Handle new user registration, role assignment, and automatic login.

    Creates a :class:`~grabsomore.models.CustomUser`, generates an API auth
    token, assigns the user to the permission group matching ``account_type``
    (Reader, Editor, or Journalist) via :func:`create_reader`,
    :func:`create_editor`, or :func:`create_journalist`, and clears
    subscription fields for non-Reader accounts.

    :param HttpRequest request: Incoming HTTP request.
    :return: Redirect to the welcome page on successful registration, or
        rendered registration or account-type templates on ``GET`` or
        validation failure.
    :rtype: HttpResponse | HttpResponseRedirect
    """
    account_type = "default"
    if request.method == "POST":
        username = request.POST.get("username")
        account_type = request.POST.get("account_type")

        if username is None:
            return render(
                request,
                "grabsomore/register.html",
                {"account_type": account_type},
            )
        else:
            password = request.POST.get("password")
            confirm_password = request.POST.get("confirm_password")
            email = request.POST.get("email")

            if password == confirm_password:
                try:
                    with transaction.atomic():
                        user = CustomUser.objects.create_user(
                            username=username,
                            password=password,
                            email=email,
                            role=account_type,
                        )
                        Token.objects.get_or_create(user=user)

                        if account_type == "Reader":
                            reader_group = create_reader()
                            user.groups.add(reader_group)

                        elif account_type == "Editor":
                            editor_group = create_editor()
                            user.groups.add(editor_group)
                            user.journalist_subscriptions.clear()
                            user.publisher_subscriptions.clear()

                        elif account_type == "Journalist":
                            journalist_group = create_journalist()
                            user.groups.add(journalist_group)
                            user.journalist_subscriptions.clear()
                            user.publisher_subscriptions.clear()
                        else:
                            return render(
                                request,
                                "grabsomore/account_type.html",
                                {"error": "Invalid account type selected."},
                            )

                except IntegrityError:
                    return render(
                        request,
                        "grabsomore/register.html",
                        {
                            "error": "Email or username already in use.",
                            "account_type": account_type,
                        },
                    )
            else:
                return render(
                    request,
                    "grabsomore/register.html",
                    {
                        "error": "Passwords do not match.",
                        "account_type": account_type,
                    },
                )

            user.save()
            login(request, user)

            return redirect(reverse("grabsomore:welcome"))

    return render(
        request,
        "grabsomore/register.html",
        {"account_type": account_type},
    )


def change_user_password(username, new_password):
    """Update and hash the password for a user identified by username.

    :param str username: Username of the target
        :class:`~grabsomore.models.CustomUser`.
    :param str new_password: Plaintext password to hash and save.
    :return: ``None``.
    :rtype: None
    """
    user = CustomUser.objects.get(username=username)
    user.set_password(new_password)
    user.save()


def logout_user(request):
    """Log out the currently authenticated user and redirect to the login page.

    :param HttpRequest request: Incoming HTTP request.
    :return: Redirect to ``grabsomore:login``.
    :rtype: HttpResponseRedirect
    """
    if request.user is not None:
        logout(request)
    return HttpResponseRedirect(reverse("grabsomore:login"))


@login_required(login_url=reverse_lazy("grabsomore:login"))
def welcome(request):
    """Render the authenticated user's welcome dashboard.

    :param HttpRequest request: Incoming authenticated HTTP request.
    :return: Rendered ``grabsomore/welcome.html`` template with the user
        object and primary group name.
    :rtype: HttpResponse
    """
    user = request.user
    user_group = user.groups.first()
    group_name = user_group.name if user_group else None

    return render(
        request,
        "grabsomore/welcome.html",
        {"user": user, "user_group": group_name},
    )


def build_email(user, reset_url):
    """Build a password reset email message addressed to a user.

    :param CustomUser user: Recipient :class:`~grabsomore.models.CustomUser`
        requesting a password reset.
    :param str reset_url: Single-use password reset link to include in the
        email body.
    :return: Unsent :class:`django.core.mail.EmailMessage` instance.
    :rtype: EmailMessage
    """
    subject = "Password Reset"
    user_email = user.email
    domain_email = os.getenv("EMAIL_HOST_USER")
    body = (
        f"Hi {user.username},\nHere is your link to "
        f"reset your password: {reset_url}"
    )

    email = EmailMessage(subject, body, domain_email, [user_email])
    return email


def generate_reset_url(request, user):
    """Generate a single-use password reset URL and store its hashed token.

    Creates a URL-safe random token, saves its SHA-256 digest in
    :class:`~grabsomore.models.ResetToken` with a 5-minute expiration window,
    and embeds the raw token in the URL.

    :param HttpRequest request: Incoming HTTP request used to build the
        absolute URL.
    :param CustomUser user: :class:`~grabsomore.models.CustomUser` for whom
        the reset token is generated.
    :return: Full password reset URL containing the raw token.
    :rtype: str
    """

    token = secrets.token_urlsafe(16)
    expiry_date = timezone.now() + timedelta(minutes=5)
    hashed_token = sha256(token.encode()).hexdigest()

    # Store the hashed token in the database; send the raw token in the URL
    ResetToken.objects.create(
        user=user,
        token=hashed_token,
        expiry_date=expiry_date,
    )

    url = request.build_absolute_uri(
        reverse("grabsomore:password_reset_form", args=[token]))
    return url


def send_password_reset(request):
    """Handle password reset requests and dispatch a reset email via
    :func:`build_email` if the user exists.

    Always renders the confirmation page after submission to prevent account
    enumeration.

    :param HttpRequest request: Incoming HTTP request.
    :return: Rendered ``grabsomore/request_password_reset.html`` on ``GET``,
        or ``grabsomore/reset_email_sent.html`` on ``POST``.
    :rtype: HttpResponse
    """
    if request.method == "POST":
        user_email = request.POST.get("email")
        try:
            user = CustomUser.objects.get(email=user_email)
            reset_url = generate_reset_url(request, user)
            email = build_email(user, reset_url)
            email.send()

            return render(
                request,
                "grabsomore/reset_email_sent.html",
                {"email": user_email},
            )

        except ObjectDoesNotExist:
            # Render confirmation even if no account matches to prevent email
            # enumeration
            return render(
                request,
                "grabsomore/reset_email_sent.html",
                {"email": user_email},
            )

    return render(request, "grabsomore/request_password_reset.html")


def reset_user_password(request, token):
    """Validate a password reset token from a link and render the new-password
    form.

    Args:
        request (HttpRequest): The incoming HTTP request.
        token (str): The raw reset token extracted from the URL path.

    Returns:
        HttpResponse: Rendered ``grabsomore/password_reset.html`` if valid,
            or the corresponding expired/invalid error template.
    """
    hashed_token = sha256(token.encode()).hexdigest()

    try:
        user_token = ResetToken.objects.get(token=hashed_token)

        if user_token.expiry_date < timezone.now():
            user_token.delete()
            return render(request, "grabsomore/password_reset_expired.html")

        # Persist user ID and raw token in session for the form submission step
        request.session["user_id"] = user_token.user.id
        request.session["reset_token"] = token

        return render(
            request,
            "grabsomore/password_reset.html",
            {"token": token},
        )

    except ResetToken.DoesNotExist:
        return render(request, "grabsomore/password_reset_invalid.html")


def reset_password(request):
    """Process the new-password submission, update the user's password, and
    clear the token.

    Args:
        request (HttpRequest): The incoming HTTP request.

    Returns:
        HttpResponse | HttpResponseRedirect: Redirect to ``grabsomore:login``
            on success or non-POST access, or rendered error templates on
            validation/token failure.
    """
    if request.method == "POST":
        user_id = request.session.get("user_id")
        token = request.session.get("reset_token")
        password = request.POST.get("password")
        password_conf = request.POST.get("password_conf")

        if not all([user_id, token, password, password_conf]):
            return render(
                request,
                "grabsomore/password_reset.html",
                {
                    "error": "Missing fields or session expired.",
                    "token": token,
                },
            )

        if password != password_conf:
            return render(
                request,
                "grabsomore/password_reset.html",
                {"error": "Passwords do not match.", "token": token},
            )

        try:
            user = CustomUser.objects.get(id=user_id)
            hashed_token = sha256(token.encode()).hexdigest()
            reset_token = ResetToken.objects.get(token=hashed_token)

            if reset_token.expiry_date < timezone.now():
                reset_token.delete()
                return render(
                    request, "grabsomore/password_reset_expired.html"
                )

            user.password = make_password(password)
            user.save()

            # Invalidate the single-use token and flush session state
            reset_token.delete()
            request.session.flush()

            return HttpResponseRedirect(reverse("grabsomore:login"))

        except (CustomUser.DoesNotExist, ResetToken.DoesNotExist):
            return render(request, "grabsomore/password_reset_invalid.html")

    return HttpResponseRedirect(reverse("grabsomore:login"))
