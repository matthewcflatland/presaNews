import os

from django.db import (
    transaction,
    IntegrityError
    )  # To handle database transactions (like creating users)
from django.shortcuts import (
    render,
    redirect,
)  # To show HTML pages and redirect users
from django.contrib.auth import (
    authenticate,
    login,
    logout,
)  # Functions to handle login and logout
from django.http import (
    HttpResponseRedirect,
)  # For redirecting users or sending responses
from django.urls import reverse, reverse_lazy  # Helps get URLs by their names
from django.contrib.auth.decorators import (
    login_required,
)  # Makes sure only logged-in users can access pages
from datetime import datetime, timedelta
from .utils import (
    create_editor,  # create editor group if missing
    create_journalist,  # create journalist group if missing
    create_reader,  # create reader group if missing
    create_publisher  # create publisher if missing
    )
import secrets  # For generating secure random tokens
from hashlib import sha1  # To hash tokens securely
from django.utils import (
    timezone,
)  # Better way to handle dates and times in Django
from django.core.exceptions import (
    ObjectDoesNotExist,
)
# Helper functions for email and token generation
from .models import (
    ResetToken,
    CustomUser,  # Our custom model to store reset tokens
)
from rest_framework.authtoken.models import Token
from django.core.mail import EmailMessage  # To send emails
from django.contrib.auth.hashers import (
    make_password,
)  # To hash passwords before saving
from dotenv import (
    load_dotenv,
)  # To load environment variables from a .env file

load_dotenv()  # Load environment variables from the .env file


# This function handles user login
def login_user(request):
    """renders the login page and handles the form submission for
    user login."""
    # When the login form is submitted
    if request.method == "POST":
        # Get username and password from the form
        username = request.POST.get("username")
        password = request.POST.get("password")

        # Check if the username and password match a user in the database
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)  # Log the user in and start their session

            # Set the session to expire on 30 days from now (so user stays
            # logged in until then)
            now = datetime.now()
            exp_date = now + timedelta(days=30)
            expiry_seconds = int((exp_date - now).total_seconds())
            if expiry_seconds > 0:
                request.session.set_expiry(
                    expiry_seconds
                )  # Set the expiry time for the session

            # Save some user info in the session (optional, but useful)
            request.session["user_id"] = user.id
            request.session["username"] = user.username

            # Redirect user to the welcome page after successful login
            return HttpResponseRedirect(reverse("grabsomore:welcome"))
        else:
            # If login failed, reload login page with an error message
            return render(
                request,
                "grabsomore/login.html",
                {"error": "Invalid credentials"},
            )

    # If the user just opened the login page, show the login form
    return render(request, "grabsomore/login.html")


def account_selector(request):
    """renders the acount type selector for registration"""
    if request.method == "POST":
        account_type = request.POST.get("account_type")

        return render(
            request,
            "grabsomore/register.html",
            {"account_type": account_type}
        )

    # If user visits registration page, show the registration form
    return render(request, "grabsomore/account_type.html")


# This function handles user registration (signing up)
def register_user(request):
    """renders the registration page and handles the form submission
    for user registration."""
    account_type = "default"
    if request.method == "POST":
        # Get data from the form
        username = request.POST.get("username")
        account_type = request.POST.get("account_type")
        if username is None:
            return render(
                request,
                "grabsomore/register.html",
                {"account_type": account_type}
            )
        else:
            password = request.POST.get("password")
            confirm_password = request.POST.get("confirm_password")
            email = request.POST.get("email")
            temp_pub = request.POST.get("publisher")
            if password == confirm_password:
                # Use a transaction to ensure all-or-nothing for user creation
                try:
                    with transaction.atomic():
                        # Create a new user in the database
                        publisher = create_publisher(
                            temp_pub
                        ) if account_type != "Reader" else None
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
                            user.publisher = None

                        elif account_type == "Editor":
                            editor_group = create_editor()
                            user.groups.add(editor_group)
                            user.publisher = publisher
                            user.journalist_subscriptions.set([])
                            user.publisher_subscriptions.set([])

                        elif account_type == "Journalist":
                            journalist_group = create_journalist()
                            user.groups.add(journalist_group)
                            user.publisher = publisher
                            user.journalist_subscriptions.set([])
                            user.publisher_subscriptions.set([])
                        else:
                            # If account type is invalid, do nothing (or handle error)
                            return render(request, "grabsomore/account_type.html", {
                                "error": "Invalid account type selected."
                            })

                except IntegrityError:
                    return render(
                        request,
                        "grabsomore/register.html",
                        {"error": "Email or username already in use.",
                         "account_type": account_type}
                    )
            else:
                return render(
                    request,
                    "grabsomore/register.html",
                    {"error": "Passwords do not match.",
                     "account_type": account_type}
                )

            user.save()  # Save all changes to the database

            login(request, user)  # Log the new user in automatically

            # Redirect to welcome page after registration
            return redirect(reverse("grabsomore:welcome"))

    # If user visits registration page, show the registration form
    return render(
        request,
        "grabsomore/register.html",
        {"account_type": account_type}
    )


# Helper function to change a user's password securely
def change_user_password(username, new_password):
    """changes the password for a user identified by username."""
    user = CustomUser.objects.get(username=username)  # Find user by username

    user.set_password(
        new_password
    )  # Set the new password (hashed automatically)

    user.save()  # Save changes to the database


# Logs the user out and redirects to login page
def logout_user(request):
    """logs out the current user and redirects to the login page."""
    if request.user is not None:
        logout(request)  # Log out the current user
        return HttpResponseRedirect(reverse("grabsomore:login"))


# Only logged-in users can see the welcome page
@login_required(login_url=reverse_lazy("grabsomore:login"))
def welcome(request):
    """renders the welcome page for logged-in users, showing their
    username and group."""

    # Get the currently logged-in user
    user = request.user

    # Get the first group the user belongs to (if any)
    user_group = user.groups.first()
    group_name = user_group.name if user_group else None
    return render(
        request,
        "grabsomore/welcome.html",
        {"user": user, "user_group": group_name},
    )  # Show the welcome page


# Creates the email object to send for password reset
def build_email(user, reset_url):
    """builds the email message to send to the user for password reset."""
    subject = "Password Reset"
    user_email = user.email
    domain_email = os.getenv(
        "EMAIL_HOST_USER"
    )  # The "from" email address for the email
    body = (
        f"Hi {user.username},\nHere is your link to "
        f"reset your password: {reset_url}"
    )

    email = EmailMessage(subject, body, domain_email, [user_email])
    return email


# Creates a secure reset URL with a token that expires in 5 minutes
def generate_reset_url(user):
    """generates a secure password reset URL for the user with a token
    that expires in 5 minutes."""
    domain = "http://127.0.0.1:8000/"
    app_name = "grabsomore"  # Make sure this matches your app name in urls.py
    url = f"{domain}{app_name}/reset/"

    token = secrets.token_urlsafe(16)  # Generate a random secure token

    expiry_date = timezone.now() + timedelta(
        minutes=5
    )  # Token expires in 5 minutes

    hashed_token = sha1(
        token.encode()
    ).hexdigest()  # Hash the token to store securely

    # Save the hashed token and expiry date to the database
    reset_token = ResetToken.objects.create(
        user=user, token=hashed_token, expiry_date=expiry_date
    )
    # Add the raw token (not hashed) to the URL for verification later
    url += f"{token}/"
    return url


# Handles sending the password reset email after user submits their email
def send_password_reset(request):
    """renders the password reset request page and handles the form
    submission to send a password reset email."""
    if request.method == "POST":
        user_email = request.POST.get("email")
        try:
            # Find user by email
            user = CustomUser.objects.get(email=user_email)
            reset_url = generate_reset_url(
                user
            )  # Generate reset link with token
            email = build_email(user, reset_url)  # Create the email message
            email.send()  # Send the email

            # Show a confirmation page that email was sent
            return render(
                request,
                "grabsomore/reset_email_sent.html",
                {"email": user_email},
            )

        except ObjectDoesNotExist:
            # Even if no user found, still show confirmation
            # (to avoid info leaks)
            return render(
                request,
                "grabsomore/reset_email_sent.html",
                {"email": user_email},
            )

    # Show the form where user can enter their email
    return render(request, "grabsomore/request_password_reset.html")


# This view is called when user clicks the reset link in their email
def reset_user_password(request, token):
    """renders the password reset form if the token is valid, or shows an
    error if invalid or expired."""
    hashed_token = sha1(token.encode()).hexdigest()  # Hash the token from URL

    try:
        user_token = ResetToken.objects.get(
            token=hashed_token
        )  # Look for token in DB

        # Check if the token expired
        if user_token.expiry_date < timezone.now():
            user_token.delete()  # Delete expired token
            return render(
                request, "grabsomore/password_reset_expired.html"
            )  # Show expired token message

        # Save user ID and token in session to verify next step
        request.session["user_id"] = user_token.user.id
        request.session["reset_token"] = token

        # Show the password reset form
        return render(
            request, "grabsomore/password_reset.html", {"token": token}
        )

    except ResetToken.DoesNotExist:
        # Token not found or already used
        return render(request, "grabsomore/password_reset_invalid.html")


# Handles the password reset form submission (when user enters new password)
def reset_password(request):
    """handles the form submission for resetting a user's password after
    they clicked the reset link."""
    if request.method == "POST":
        username = request.session.get("user_id")
        token = request.session.get("reset_token")
        password = request.POST.get("password")
        password_conf = request.POST.get("password_conf")

        # Check if all required data is present
        if not all([username, token, password, password_conf]):
            return render(
                request,
                "grabsomore/password_reset.html",
                {
                    "error": "Missing fields or session expired.",
                    "token": token,
                },
            )

        # Check if passwords match
        if password != password_conf:
            return render(
                request,
                "grabsomore/password_reset.html",
                {"error": "Passwords do not match.", "token": token},
            )

        try:
            user = CustomUser.objects.get(id=username)  # Find user by ID
            hashed_token = sha1(token.encode()).hexdigest()
            reset_token = ResetToken.objects.get(token=hashed_token)

            # Check token expiry again (just to be sure)
            if reset_token.expiry_date < timezone.now():
                reset_token.delete()
                return render(
                    request, "grabsomore/password_reset_expired.html")

            # Update the user's password (hashed securely)
            user.password = make_password(password)
            user.save()

            # Delete the token and clear session info
            reset_token.delete()
            request.session.flush()

            # Redirect user to login page after successful password reset
            return HttpResponseRedirect(reverse("grabsomore:login"))

        except (CustomUser.DoesNotExist, ResetToken.DoesNotExist):
            return render(
                request, "grabsomore/password_reset_invalid.html")

    # If the page was accessed with GET or any other method, redirect
    # to login page
    return HttpResponseRedirect(reverse("grabsomore:login"))
