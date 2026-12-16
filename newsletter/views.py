"""Views and REST API endpoints for articles, newsletters, publishers, and subscriptions."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import HttpResponseRedirect
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from grabsomore.models import CustomUser
from .models import Article, Newsletter, Publisher
from .serializers import ArticleSerializer
from .utils import (
    approve_article,
    check_can_approve,
    check_can_edit,
    get_publisher,
)


@api_view(["POST"])
@authentication_classes((TokenAuthentication,))
@permission_classes((IsAuthenticated,))
def api_approved(request):
    """Handle API requests to confirm approval of an article.

    Args:
        request (Request): DRF request containing ``article_id`` in its data
            payload, authenticated via token by an Editor user.

    Returns:
        Response: HTTP 201 on success, 403 if the user is not an Editor,
            404 if the article does not exist, or 405 for unsupported methods.
    """
    if request.method == "POST":
        user = request.user
        if user.role == "Editor":
            article_id = request.data.get("article_id")
            try:
                article = Article.objects.get(id=article_id)
            except Article.DoesNotExist:
                return Response(
                    data="Article not found",
                    status=status.HTTP_404_NOT_FOUND,
                )

            article.save()
            return Response(
                data="Article approved.",
                status=status.HTTP_201_CREATED,
            )
        else:
            return Response(
                data="Do not have authorization to approve articles.",
                status=status.HTTP_403_FORBIDDEN,
            )
    else:
        return Response(
            data="Method Not Allowed.",
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


@api_view(["GET"])
@authentication_classes((TokenAuthentication,))
@permission_classes((IsAuthenticated,))
def api_view_subscriptions(request):
    """Retrieve approved articles matching the authenticated user's subscriptions.

    Args:
        request (Request): Authenticated DRF GET request.

    Returns:
        Response: HTTP 200 containing serialized approved articles from the
            user's subscribed journalists and publishers.
    """
    user = request.user

    # Fetch the user's subscribed journalists and publishers
    journalists = user.journalist_subscriptions.all()
    publishers = user.publisher_subscriptions.all()

    articles = Article.objects.filter(
        Q(author__in=journalists) | Q(publisher__in=publishers),
        approved=True,
    ).distinct()

    serializer = ArticleSerializer(articles, many=True)

    return Response(data=serializer.data, status=status.HTTP_200_OK)


@api_view(["GET", "PUT", "DELETE"])
@authentication_classes((TokenAuthentication,))
@permission_classes((IsAuthenticated,))
def api_retrieve_article(request, article_id):
    """Retrieve, update, or delete a single article via the REST API.

    Args:
        request (Request): Authenticated DRF request (GET, PUT, or DELETE).
        article_id (int): Primary key of the target article.

    Returns:
        Response: Serialized article data or status message with appropriate
            HTTP status code (200, 204, 400, 403, 404, or 405).
    """
    # Retrieve a single article
    if request.method == "GET":
        try:
            article = Article.objects.get(id=article_id)
        except Article.DoesNotExist:
            return Response(
                data="Article does not exist",
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ArticleSerializer(article)

        return Response(data=serializer.data)

    # Update an existing article
    elif request.method == "PUT":
        user = request.user

        if user.has_perms(["newsletter.change_article"]):
            try:
                article = Article.objects.get(id=article_id)
            except Article.DoesNotExist:
                return Response(
                    data="Article does not exist",
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Extract updated fields from request payload
            new_title = request.data.get("title")
            new_content = request.data.get("content")
            approve = request.data.get("approved")
            pub_id = request.data.get("publisher")

            if not new_title or not new_content:
                error = "Title and Content are required."
                return Response(
                    data=error,
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Apply updates if the user owns the article or is an Editor
            if check_can_edit(user, article):
                article.title = new_title
                article.content = new_content
                if pub_id:
                    publisher = get_publisher(pub_id)
                    article.publisher = publisher
            else:
                error = "You do not have permission to edit this article."
                return Response(data=error, status=status.HTTP_403_FORBIDDEN)

            # Approve the article if the user is an eligible Editor
            if check_can_approve(user, article):
                approve_article(request, article)
            else:
                if approve:
                    msg = "Do not have authorization to approve articles."
                    return Response(
                        data=msg,
                        status=status.HTTP_403_FORBIDDEN,
                    )
                article.save()

            serializer = ArticleSerializer(article)

            return Response(
                data=serializer.data,
                status=status.HTTP_200_OK,
            )

        else:
            error = "You do not have permission to edit articles."
            return Response(data=error, status=status.HTTP_403_FORBIDDEN)

    # Delete an existing article
    elif request.method == "DELETE":
        user = request.user
        if user.has_perms(["newsletter.delete_article"]):
            try:
                article = Article.objects.get(id=article_id)
                if check_can_edit(user, article):
                    article.delete()
                else:
                    return Response(
                        data=(
                            "You do not have permission "
                            "to delete this article."
                        ),
                        status=status.HTTP_403_FORBIDDEN,
                    )

                return Response(
                    data="Deleted Successfully",
                    status=status.HTTP_204_NO_CONTENT,
                )

            except Article.DoesNotExist:
                return Response(
                    data="Article does not exist",
                    status=status.HTTP_404_NOT_FOUND,
                )
        else:
            return Response(
                data="You do not have permission to delete articles.",
                status=status.HTTP_403_FORBIDDEN,
            )

    else:
        return Response(
            data="Method Not Allowed.",
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


@api_view(["GET", "POST"])
@authentication_classes((TokenAuthentication,))
@permission_classes((IsAuthenticated,))
def api_view_articles(request):
    """List all approved articles or create a new unapproved article via API.

    Args:
        request (Request): Authenticated DRF GET or POST request.

    Returns:
        Response: HTTP 200 with all approved articles (GET), HTTP 201 with the
            newly created article (POST), or an error status (400, 403, 405).
    """
    # List all approved articles
    if request.method == "GET":
        articles = Article.objects.filter(approved=True)
        serializer = ArticleSerializer(articles, many=True)

        return Response(data=serializer.data, status=status.HTTP_200_OK)

    # Create a new article
    elif request.method == "POST":
        user = request.user
        if user.has_perms(["newsletter.add_article"]):
            title = request.data.get("title")
            content = request.data.get("content")
            pub_id = request.data.get("publisher")
            if pub_id is None:
                publisher = None
            else:
                publisher = get_publisher(pub_id)

            if not title or not content:
                error = "Title and Content are required."
                return Response(
                    data=error,
                    status=status.HTTP_400_BAD_REQUEST,
                )

            article = Article.objects.create(
                title=title,
                content=content,
                author=user,
                created_at=timezone.now(),
                approved=False,
                publisher=publisher,
            )

            serializer = ArticleSerializer(article)

            return Response(
                data=serializer.data,
                status=status.HTTP_201_CREATED,
            )

        else:
            error = "You do not have permission to create articles."
            return Response(
                data=error,
                status=status.HTTP_403_FORBIDDEN,
            )
    else:
        return Response(
            data="Method Not Allowed.",
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


@login_required(login_url=reverse_lazy("grabsomore:login"))
def view_subscriptions(request):
    """Render approved articles from the user's subscribed journalists and publishers.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.

    Returns:
        HttpResponse: Rendered ``newsletter/view_subscriptions.html`` template
            with matching approved articles.
    """
    user = request.user

    journalists = user.journalist_subscriptions.all()
    publishers = user.publisher_subscriptions.all()

    articles = (
        Article.objects.select_related("author", "publisher")
        .filter(
            Q(author__in=journalists) | Q(publisher__in=publishers),
            approved=True,
        )
        .distinct()
    )

    return render(
        request,
        "newsletter/view_subscriptions.html",
        {"articles": articles},
    )


@login_required(login_url=reverse_lazy("grabsomore:login"))
def subscribe_journalist(request, article_id):
    """Subscribe a Reader user to the author of a given article.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.
        article_id (int): Primary key of the article whose author will be
            subscribed to.

    Returns:
        HttpResponseRedirect: Redirect to the article list with a success or
            error flash message.
    """
    user = request.user
    if user.role == "Reader":
        try:
            article = Article.objects.select_related("author").get(
                id=article_id
            )
            journalist = CustomUser.objects.get(id=article.author.id)
            user.journalist_subscriptions.add(journalist)
        except (Article.DoesNotExist, CustomUser.DoesNotExist):
            error = "Article or Journalist not found"
            messages.error(request, error)
            return redirect("newsletter:list_articles")

        messages.success(request, f"Subscribed to {journalist}.")
        return redirect("newsletter:list_articles")

    else:
        error = "Do not have permission to subscribe"
        messages.error(request, error)
        return redirect("newsletter:list_articles")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def subscribe_publisher(request, article_id):
    """Subscribe a Reader user to the publisher associated with a given article.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.
        article_id (int): Primary key of the article whose publisher will be
            subscribed to.

    Returns:
        HttpResponseRedirect: Redirect to the article list with a success or
            error flash message.
    """
    user = request.user
    if user.role == "Reader":
        try:
            article = Article.objects.select_related("publisher").get(
                id=article_id
            )
            publisher = Publisher.objects.get(id=article.publisher.id)
            if publisher:
                user.publisher_subscriptions.add(publisher)
            else:
                error = "Publisher does not exist"
                messages.error(request, error)
                return redirect("newsletter:list_articles")

        except (Article.DoesNotExist, Publisher.DoesNotExist):
            error = "Article or Publisher not found"
            messages.error(request, error)
            return redirect("newsletter:list_articles")

        messages.success(request, f"Subscribed to {publisher}.")
        return redirect("newsletter:list_articles")

    else:
        error = "Do not have permission to subscribe."
        messages.error(request, error)
        return redirect("newsletter:list_articles")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def create_article(request):
    """Display the article creation form and handle new article submissions.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered creation form on GET,
            or a redirect to the article list on POST or permission failure.
    """
    user = request.user
    if user.has_perms(["newsletter.add_article"]):
        if request.method == "POST":
            title = request.POST.get("title")
            content = request.POST.get("content")
            pub_id = request.POST.get("publisher")

            publisher = get_publisher(pub_id)

            if not title or not content:
                error = "Title and Content are required."
                messages.error(request, error)
                return redirect("newsletter:create_article")

            Article.objects.create(
                title=title,
                content=content,
                author=user,
                created_at=timezone.now(),
                approved=False,
                publisher=publisher,
            )

            return redirect(reverse("newsletter:list_articles"))

        # Render the creation form on initial GET request
        publishers = Publisher.objects.all()
        return render(
            request,
            "newsletter/create_article.html",
            {"publishers": publishers},
        )

    else:
        error = "You do not have permission to create articles."
        messages.error(request, error)
        return redirect("newsletter:list_articles")


@login_required(login_url=reverse_lazy("grabsomore:login"))
@require_POST
def delete_article(request, article_id):
    """Delete an article if the user has permission and ownership/editor rights.

    Args:
        request (HttpRequest): The incoming authenticated POST request.
        article_id (int): Primary key of the article to delete.

    Returns:
        HttpResponse | HttpResponseRedirect: Redirect to the article list, or
            rendered list template with an error if the article is missing.
    """
    user = request.user
    if user.has_perms(["newsletter.delete_article"]):
        try:
            article = Article.objects.get(id=article_id)
            if check_can_edit(user, article):
                article.delete()
                return HttpResponseRedirect(
                    reverse("newsletter:list_articles")
                )
            else:
                error = "You do not have permission to delete this article."
                messages.error(request, error)
                return redirect("newsletter:list_articles")

        except Article.DoesNotExist:
            return render(
                request,
                "newsletter/list_articles.html",
                {"error": "The article does not exist."},
            )
    else:
        error = "You do not have permission to delete this article."
        messages.error(request, error)
        return redirect("newsletter:list_articles")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def edit_article(request, article_id):
    """Display the edit form for an article and process updates or approval.

    If an Editor submits changes to an unapproved article, ``approve_article``
    is triggered automatically.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.
        article_id (int): Primary key of the article to edit.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered edit form on GET, or a
            redirect to the article list after saving or on error.
    """
    user = request.user

    if user.has_perms(["newsletter.change_article"]):
        try:
            article = Article.objects.select_related(
                "author", "publisher"
            ).get(id=article_id)
        except Article.DoesNotExist:
            error = "The article does not exist."
            messages.error(request, error)
            return redirect("newsletter:list_articles")

        if check_can_edit(user, article):
            if request.method == "POST":
                new_title = request.POST.get("new_title")
                new_content = request.POST.get("new_content")
                pub_id = request.POST.get("publisher")
                publisher = get_publisher(pub_id)

                if not new_title or not new_content:
                    error = "Title and Content are required."
                    messages.error(request, error)
                    return redirect("newsletter:list_articles")

                article.title = new_title
                article.content = new_content
                article.publisher = publisher

                # Automatically approve if submitted by an eligible Editor
                if check_can_approve(user, article):
                    approve_article(request, article)
                else:
                    article.save()

                return redirect(reverse("newsletter:list_articles"))
        else:
            error = "You do not have permission to edit this article."
            messages.error(request, error)
            return redirect("newsletter:list_articles")

        # Render the edit form on initial GET request
        publishers = Publisher.objects.exclude(name=article.publisher)
        return render(
            request,
            "newsletter/edit_article.html",
            {
                "article": article,
                "publishers": publishers,
            },
        )
    else:
        error = "You do not have permission to edit articles."
        messages.error(request, error)
        return redirect("newsletter:list_articles")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def list_articles(request):
    """Display a role-filtered list of articles available to the current user.

    Journalists see their own articles, Editors see all articles, and Readers
    see only approved articles.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.

    Returns:
        HttpResponse: Rendered ``newsletter/list_articles.html`` template, or
            ``grabsomore/welcome.html`` with an error if the user lacks view
            permissions.
    """
    user = request.user

    if user.has_perms(["newsletter.view_article"]):
        edit_perm = False

        if user.has_perms(["newsletter.change_article"]):
            edit_perm = True

            if user.role == "Journalist":
                articles = Article.objects.select_related(
                    "author", "publisher"
                ).filter(author=user)
            else:
                articles = Article.objects.select_related(
                    "author", "publisher"
                ).all()
        else:
            articles = Article.objects.select_related(
                "author", "publisher"
            ).filter(approved=True)

        create_perm = user.has_perms(["newsletter.add_article"])

        return render(
            request,
            "newsletter/list_articles.html",
            {
                "articles": articles,
                "edit_perm": edit_perm,
                "create_perm": create_perm,
            },
        )
    else:
        return render(
            request,
            "grabsomore/welcome.html",
            {"error": "You do not have permission to view articles."},
        )


@login_required(login_url=reverse_lazy("grabsomore:login"))
def display_article(request, article_id):
    """Render the detail page for a single article if the user may view it.

    Readers can only view approved articles; Journalists and Editors can view
    articles they have edit access to.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.
        article_id (int): Primary key of the article to display.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered ``newsletter/article.html``
            template, or a redirect to the article list if not found/permitted.
    """
    user = request.user

    try:
        article = Article.objects.select_related("author", "publisher").get(
            id=article_id
        )
    except Article.DoesNotExist:
        error = "Article not found."
        messages.error(request, error)
        return redirect("newsletter:list_articles")

    if user.role == "Reader":
        if article.approved:
            return render(
                request, "newsletter/article.html", {"article": article}
            )
        else:
            error = "Article not found."
            messages.error(request, error)
            return redirect("newsletter:list_articles")
    else:
        if check_can_edit(user, article):
            return render(
                request, "newsletter/article.html", {"article": article}
            )
        else:
            error = "Article not found."
            messages.error(request, error)
            return redirect("newsletter:list_articles")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def create_newsletter(request):
    """Display the newsletter creation form and handle new newsletter submissions.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered creation form on GET,
            or a redirect to the newsletter list on POST or permission failure.
    """
    user = request.user
    if user.has_perms(["newsletter.add_newsletter"]):
        if request.method == "POST":
            title = request.POST.get("title")
            description = request.POST.get("description")

            if not title or not description:
                error = "Title and Description are required."
                messages.error(request, error)
                return redirect("newsletter:create_newsletter")

            Newsletter.objects.create(
                title=title,
                description=description,
                author=user,
                created_at=timezone.now(),
            )

            return redirect(reverse("newsletter:list_newsletters"))

        # Render the creation form on initial GET request
        return render(request, "newsletter/create_newsletter.html")

    else:
        error = "You do not have permission to create newsletters."
        messages.error(request, error)
        return redirect("newsletter:list_newsletters")


@login_required(login_url=reverse_lazy("grabsomore:login"))
@require_POST
def delete_newsletter(request, newsletter_id):
    """Delete a newsletter if the user has permission and ownership/editor rights.

    Args:
        request (HttpRequest): The incoming authenticated POST request.
        newsletter_id (int): Primary key of the newsletter to delete.

    Returns:
        HttpResponseRedirect: Redirect to the newsletter list with an error
            flash message if deletion fails or is unauthorized.
    """
    user = request.user
    if user.has_perms(["newsletter.delete_newsletter"]):
        try:
            newsletter = Newsletter.objects.get(id=newsletter_id)
            if check_can_edit(user, newsletter):
                newsletter.delete()
                return HttpResponseRedirect(
                    reverse("newsletter:list_newsletters")
                )
            else:
                error = "You do not have permission to delete this newsletter."
                messages.error(request, error)
                return redirect("newsletter:list_newsletters")

        except Newsletter.DoesNotExist:
            error = "The newsletter does not exist."
            messages.error(request, error)
            return redirect("newsletter:list_newsletters")

    else:
        error = "You do not have permission to delete newsletters."
        messages.error(request, error)
        return redirect("newsletter:list_newsletters")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def edit_newsletter(request, newsletter_id):
    """Display the edit form for a newsletter and handle title/description/article updates.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.
        newsletter_id (int): Primary key of the newsletter to edit.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered edit form on GET, or a
            redirect to the newsletter list after saving or on error.
    """
    user = request.user
    if user.has_perms(["newsletter.change_newsletter"]):
        try:
            newsletter = (
                Newsletter.objects.select_related("author")
                .prefetch_related("articles")
                .get(id=newsletter_id)
            )
            articles = newsletter.articles.filter(approved=True)

        except Newsletter.DoesNotExist:
            error = "The newsletter does not exist."
            messages.error(request, error)
            return redirect("newsletter:list_newsletters")

        if check_can_edit(user, newsletter):
            if request.method == "POST":
                new_title = request.POST.get("new_title")
                new_description = request.POST.get("new_description")
                article = request.POST.get("articles")

                if not new_title or not new_description:
                    error = "Title and Description are required."
                    messages.error(request, error)
                    return redirect("newsletter:list_newsletters")

                newsletter.title = new_title
                newsletter.description = new_description
                if article != "none":
                    newsletter.articles.remove(article)
                newsletter.save()

                return redirect(reverse("newsletter:list_newsletters"))
        else:
            error = "You do not have permission to edit this newsletter."
            messages.error(request, error)
            return redirect("newsletter:list_newsletters")

        # Render the edit form on initial GET request
        return render(
            request,
            "newsletter/edit_newsletter.html",
            {
                "newsletter": newsletter,
                "articles": articles,
            },
        )
    else:
        error = "You do not have permission to edit newsletters."
        messages.error(request, error)
        return redirect("newsletter:list_newsletters")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def list_newsletters(request):
    """Display a role-filtered list of newsletters available to the current user.

    Journalists see only their own newsletters, while Editors and Readers see
    all newsletters.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered
            ``newsletter/list_newsletters.html`` template, or a redirect to
            the welcome page if the user lacks view permissions.
    """
    user = request.user

    if user.has_perms(["newsletter.view_newsletter"]):
        if user.role == "Journalist":
            newsletters = Newsletter.objects.select_related("author").filter(
                author=user
            )
        else:
            newsletters = Newsletter.objects.select_related("author").all()

        edit_perm = user.has_perms(["newsletter.change_newsletter"])
        create_perm = user.has_perms(["newsletter.add_newsletter"])

        return render(
            request,
            "newsletter/list_newsletters.html",
            {
                "newsletters": newsletters,
                "edit_perm": edit_perm,
                "create_perm": create_perm,
            },
        )
    else:
        error = "You do not have permission to view newsletters."
        messages.error(request, error)
        return redirect("grabsomore:welcome")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def display_newsletter(request, newsletter_id):
    """Render the detail page for a newsletter and its associated articles.

    Editors and the newsletter's author see all attached articles; Readers see
    only approved articles.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.
        newsletter_id (int): Primary key of the newsletter to display.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered
            ``newsletter/newsletter.html`` template, or a redirect to the
            newsletter list if missing or unauthorized.
    """
    user = request.user

    try:
        newsletter = (
            Newsletter.objects.select_related("author")
            .prefetch_related("articles")
            .get(id=newsletter_id)
        )
    except Newsletter.DoesNotExist:
        error = "Newsletter does not exist."
        messages.error(request, error)
        return redirect("newsletter:list_newsletters")

    if check_can_edit(user, newsletter):
        articles = newsletter.articles.all()
        return render(
            request,
            "newsletter/newsletter.html",
            {"newsletter": newsletter, "articles": articles},
        )
    elif user.role == "Reader":
        articles = newsletter.articles.filter(approved=True)
        return render(
            request,
            "newsletter/newsletter.html",
            {"newsletter": newsletter, "articles": articles},
        )
    else:
        error = "Newsletter not found."
        messages.error(request, error)
        return redirect("newsletter:list_newsletters")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def add_article(request, newsletter_id):
    """Display selectable articles and attach chosen articles to a newsletter.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.
        newsletter_id (int): Primary key of the target newsletter.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered selection form on GET,
            or a redirect to the newsletter list on POST or error.
    """
    user = request.user
    if user.has_perms(["newsletter.change_newsletter"]):
        try:
            newsletter = Newsletter.objects.get(id=newsletter_id)
            articles = list(newsletter.articles.all())
        except Newsletter.DoesNotExist:
            error = "The newsletter does not exist."
            messages.error(request, error)
            return redirect("newsletter:list_newsletters")

        if request.method == "POST":
            article_ids = request.POST.getlist("articles")
            new_articles = Article.objects.filter(id__in=article_ids)
            newsletter.articles.add(*new_articles)

            return redirect(reverse("newsletter:list_newsletters"))

        # Exclude articles already attached to the newsletter
        if articles is None:
            pass
        else:
            article_ids = [article.id for article in articles]
            all_articles = Article.objects.exclude(pk__in=article_ids)

        return render(
            request,
            "newsletter/add_article.html",
            {
                "newsletter": newsletter,
                "all_articles": all_articles,
            },
        )

    else:
        error = "You do not have permission to edit newsletters."
        messages.error(request, error)
        return redirect("newsletter:list_newsletters")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def create_publisher(request):
    """Display the publisher creation form and create a new Publisher record.

    Associates the newly created publisher with the requesting user inside an
    atomic database transaction.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered creation form on GET,
            or a redirect to the publisher list (or back to form on error).
    """
    current_user = request.user
    if current_user.has_perms(["newsletter.add_publisher"]):
        if request.method == "POST":
            name = request.POST.get("name")

            if not name:
                error = "Name is required."
                messages.error(request, error)
                return redirect("newsletter:create_publisher")
            try:
                with transaction.atomic():
                    Publisher.objects.get_or_create(
                        name=name,
                        creator=current_user,
                    )[0]
                    current_user.publisher.add(
                        Publisher.objects.get(name=name)
                    )
                    return redirect(reverse("newsletter:list_publishers"))

            except IntegrityError:
                error = "Publisher with this name already exists."
                messages.error(request, error)
                return redirect("newsletter:create_publisher")

        # Render the creation form on initial GET request
        return render(request, "newsletter/create_publisher.html")

    else:
        error = "You do not have permission to create publishers."
        messages.error(request, error)
        return redirect("newsletter:list_publishers")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def edit_publisher(request, publisher_id):
    """Display the edit form for a publisher and update its name or staff members.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.
        publisher_id (int): Primary key of the publisher to edit.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered edit form on GET, or a
            redirect to the publisher list after saving or on error.
    """
    current_user = request.user
    if current_user.has_perms(["newsletter.change_publisher"]):
        try:
            publisher = Publisher.objects.get(id=publisher_id)
            users = CustomUser.objects.filter(publisher=publisher.pk)
        except Publisher.DoesNotExist:
            error = "The publisher does not exist."
            messages.error(request, error)
            return redirect("newsletter:list_publishers")

        if request.method == "POST":
            new_name = request.POST.get("new_name")
            remove_publisher = request.POST.get("users")

            if not new_name:
                error = "Name is required."
                messages.error(request, error)
                return redirect("newsletter:list_publishers")

            if remove_publisher != "none":
                user = CustomUser.objects.get(id=remove_publisher)
                user.publisher.remove(publisher)
                user.save()

            publisher.name = new_name
            publisher.save()

            return redirect(reverse("newsletter:list_publishers"))

        # Render the edit form on initial GET request
        return render(
            request,
            "newsletter/edit_publisher.html",
            {"publisher": publisher, "users": users},
        )
    else:
        error = "You do not have permission to edit publishers."
        messages.error(request, error)
        return redirect("newsletter:list_publishers")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def list_publishers(request):
    """Display a list of publishers created by the current user.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered
            ``newsletter/list_publishers.html`` template, or a redirect to
            the welcome page if the user lacks view permissions.
    """
    current_user = request.user

    if current_user.has_perms(["newsletter.view_publisher"]):
        publishers = Publisher.objects.filter(creator=current_user)
        edit_perm = current_user.has_perms(["newsletter.change_publisher"])
        create_perm = current_user.has_perms(["newsletter.add_publisher"])

        return render(
            request,
            "newsletter/list_publishers.html",
            {
                "publishers": publishers,
                "edit_perm": edit_perm,
                "create_perm": create_perm,
            },
        )
    else:
        error = "You do not have permission to view publishers."
        messages.error(request, error)
        return redirect("grabsomore:welcome")


@login_required(login_url=reverse_lazy("grabsomore:login"))
@require_POST
def delete_publisher(request, publisher_id):
    """Delete a publisher if the user has delete permissions.

    Args:
        request (HttpRequest): The incoming authenticated POST request.
        publisher_id (int): Primary key of the publisher to delete.

    Returns:
        HttpResponseRedirect: Redirect to the publisher list with an error
            flash message if deletion fails or is unauthorized.
    """
    current_user = request.user
    if current_user.has_perms(["newsletter.delete_publisher"]):
        try:
            publisher = Publisher.objects.get(id=publisher_id)
            publisher.delete()
            return HttpResponseRedirect(
                reverse("newsletter:list_publishers")
            )
        except Publisher.DoesNotExist:
            error = "The publisher does not exist."
            messages.error(request, error)
            return redirect("newsletter:list_publishers")

    else:
        error = "You do not have permission to delete publishers"
        messages.error(request, error)
        return redirect("newsletter:list_publishers")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def add_users(request, publisher_id):
    """Display eligible staff users and assign selected users to a publisher.

    Excludes Readers, users without a role, and users already assigned to the
    target publisher.

    Args:
        request (HttpRequest): The incoming authenticated HTTP request.
        publisher_id (int): Primary key of the target publisher.

    Returns:
        HttpResponse | HttpResponseRedirect: Rendered user selection form on
            GET, or a redirect to the publisher list on POST or error.
    """
    current_user = request.user
    if current_user.has_perms(["newsletter.change_publisher"]):
        try:
            publisher = Publisher.objects.get(id=publisher_id)
            users = CustomUser.objects.exclude(
                Q(publisher=publisher) | Q(role="Reader") | Q(role=None)
            )
        except Publisher.DoesNotExist:
            error = "The publisher does not exist."
            messages.error(request, error)
            return redirect("newsletter:list_publishers")

        if request.method == "POST":
            temp_users = request.POST.getlist("users")
            new_users = CustomUser.objects.filter(pk__in=temp_users)

            for user in new_users:
                if publisher in user.publisher.all():
                    pass
                else:
                    user.publisher.add(publisher)
                    user.save()

            return redirect(reverse("newsletter:list_publishers"))

        # Render the user selection form on initial GET request
        return render(
            request,
            "newsletter/add_users.html",
            {
                "publisher": publisher,
                "all_users": users,
            },
        )

    else:
        error = "You do not have permission to edit publishers."
        messages.error(request, error)
        return redirect("newsletter:list_publishers")