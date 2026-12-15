from django.db import transaction, IntegrityError
from django.shortcuts import render, redirect
from django.http import HttpResponseRedirect
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from datetime import datetime
from django.contrib import messages
from .models import Article, Newsletter, Publisher
from grabsomore.models import CustomUser
from .utils import (
    get_publisher,
    check_can_edit,
    check_can_approve,
    approve_article,
    )
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes
    )
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from .serializers import ArticleSerializer


@api_view(['POST'])
@authentication_classes((TokenAuthentication,))
@permission_classes((IsAuthenticated,))
def api_approved(request):
    """API endpoint for approving articles"""
    if request.method == "POST":
        user = request.user
        user_group = user.groups.first()
        group_name = user_group.name if user_group else None
        if group_name == "Editor":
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
                status=status.HTTP_403_FORBIDDEN
            )
    else:
        return Response(
            data="Method Not Allowed.",
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
            )


@api_view(['GET'])
@authentication_classes((TokenAuthentication,))
@permission_classes((IsAuthenticated,))
def api_view_subscriptions(request):
    """API endpoint to retrieve user's subscriptions"""
    user = request.user

    # gets a query of users subscriptions
    journalists = user.journalist_subscriptions.all()
    publishers = user.publisher_subscriptions.all()
    articles = []

    articles = Article.objects.filter(
        Q(author__in=journalists) |
        Q(publisher__in=publishers),
        approved=True).distinct()

    serializer = ArticleSerializer(articles, many=True)

    return Response(data=serializer.data, status=status.HTTP_200_OK)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes((TokenAuthentication,))
@permission_classes((IsAuthenticated,))
def api_retrieve_article(request, article_id):
    """API endpoint for retrieving an article,
    editing an article and deleting an article"""
    # get request for retrieving an article
    if request.method == "GET":
        try:
            article = Article.objects.get(id=article_id)
        except Article.DoesNotExist:
            return Response(
                data="Article does not exist",
                status=status.HTTP_404_NOT_FOUND
                )

        serializer = ArticleSerializer(article)

        return Response(data=serializer.data)

    # put request to edit an article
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

            # retrieves data from request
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
            # updates article with new information
            if check_can_edit(user, article):
                article.title = new_title
                article.content = new_content
                if pub_id:
                    publisher = get_publisher(pub_id)
                    article.publisher = publisher
            else:
                error = "You do not have permission to edit this article."
                return Response(
                    data=error, status=status.HTTP_403_FORBIDDEN
                    )

            # verifies user is an Editor before approving article
            if check_can_approve(user, article):
                approve_article(request, article)
            else:
                if approve:
                    msg = "Do not have authorization to approve articles."
                    return Response(
                        data=msg,
                        status=status.HTTP_403_FORBIDDEN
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
    # delete request deletes article
    elif request.method == "DELETE":
        user = request.user
        # checks if user has permission to delete articles
        if user.has_perms(["newsletter.delete_article"]):
            try:
                # if article exists then delete
                article = Article.objects.get(id=article_id)
                if check_can_edit(user, article):
                    article.delete()
                else:
                    return Response(
                        data=("You do not have permission "
                              "to delete this article."),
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


@api_view(['GET', 'POST'])
@authentication_classes((TokenAuthentication,))
@permission_classes((IsAuthenticated,))
def api_view_articles(request):
    """API Endpoint for retrieving all articles and creating a new article"""

    # get request to retrieve all articles list_articles
    if request.method == "GET":
        articles = Article.objects.filter(approved=True)

        serializer = ArticleSerializer(articles, many=True)

        return Response(data=serializer.data, status=status.HTTP_200_OK)

    # Post request to create a new article create_article
    elif request.method == "POST":
        user = request.user
        # check if user has permission to create articles
        if user.has_perms(["newsletter.add_article"]):

            # get data from post request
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
                    status=status.HTTP_400_BAD_REQUEST)

            # create new article with data given
            article = Article.objects.create(
                title=title,
                content=content,
                author=user,
                created_at=datetime.now(),
                approved=False,
                publisher=publisher
            )

            serializer = ArticleSerializer(article)

            return Response(
                data=serializer.data,
                status=status.HTTP_201_CREATED)

        else:
            error = "You do not have permission to create articles."
            return Response(
                data=error,
                status=status.HTTP_403_FORBIDDEN,
                )
    else:
        return Response(
            data="Method Not Allowed.",
            status=status.HTTP_405_METHOD_NOT_ALLOWED)


@login_required(login_url=reverse_lazy("grabsomore:login"))
def view_subscriptions(request):
    """renders view_subscription.html with articles
      that user is subscribed to"""
    user = request.user

    # creates lists of user's subscriptions
    journalists = user.journalist_subscriptions.all()
    publishers = user.publisher_subscriptions.all()
    articles = []

    articles = (
            Article.objects.select_related(
                "author", "publisher"
            )
            .filter(
                Q(author__in=journalists) | Q(publisher__in=publishers),
                approved=True,
            )
            .distinct()
        )

    return render(
        request,
        "newsletter/view_subscriptions.html",
        {"articles": articles}
    )


@login_required(login_url=reverse_lazy("grabsomore:login"))
def subscribe_journalist(request, article_id):
    """subscribes to journalist"""
    user = request.user
    user_group = user.groups.first()
    group_name = user_group.name if user_group else None
    if group_name == "Reader":
        try:
            article = Article.objects.select_related(
                'author'
                ).get(id=article_id)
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
    """subscribes to publisher"""
    user = request.user
    user_group = user.groups.first()
    group_name = user_group.name if user_group else None
    if group_name == "Reader":
        try:
            article = Article.objects.select_related(
                'publisher'
                ).get(id=article_id)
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
    """Creates a new article"""
    user = request.user
    # checks if user has permission to create articles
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
                created_at=datetime.now(),
                approved=False,
                publisher=publisher
            )

            return redirect(reverse("newsletter:list_articles"))

        # Show form when page is first loaded (GET request)
        publishers = Publisher.objects.all()
        return render(
            request,
            "newsletter/create_article.html",
            {"publishers": publishers}
        )

    else:
        error = "You do not have permission to create articles."
        messages.error(request, error)
        return redirect("newsletter:list_articles")


@login_required(login_url=reverse_lazy("grabsomore:login"))
@require_POST
def delete_article(request, article_id):
    """deletes requested article"""
    user = request.user
    # checks if user has permission to delete articles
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
                {"error": "The article does not exist."}
            )
    else:
        error = "You do not have permission to delete this article."
        messages.error(request, error)
        return redirect("newsletter:list_articles")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def edit_article(request, article_id):
    """Renders edit article page with article information"""
    user = request.user
    user_group = user.groups.first()
    group_name = user_group.name if user_group else None

    # checks if user has permission to edit articles
    if user.has_perms(["newsletter.change_article"]):
        try:
            article = Article.objects.select_related(
                'author', 'publisher'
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

                # checks if user is an editor and if they can approve
                # the article
                if check_can_approve(user, article):
                    approve_article(request, article)
                else:
                    article.save()

                return redirect(reverse("newsletter:list_articles"))
        else:
            error = "You do not have permission to edit this article."
            messages.error(request, error)
            return redirect("newsletter:list_articles")

        # Show form when page is first loaded (GET request)

        publishers = Publisher.objects.exclude(name=article.publisher)
        return render(
            request, "newsletter/edit_article.html",
            {
                "article": article,
                "user_group": group_name,
                "publishers": publishers
            }
        )
    else:
        error = "You do not have permission to edit articles."
        messages.error(request, error)
        return redirect("newsletter:list_articles")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def list_articles(request):
    """Renders list of all articles on the page"""
    user = request.user
    user_group = user.groups.first()
    group_name = user_group.name if user_group else None

    # checks if user has permission to view articles
    if user.has_perms(["newsletter.view_article"]):
        edit_perm = False

        # checks if user has permission to edit articles
        if user.has_perms(["newsletter.change_article"]):
            edit_perm = True

            # checks if user is a Journalist
            if group_name == "Journalist":
                articles = Article.objects.select_related(
                    "author", "publisher"
                    ).filter(author=user)

            else:
                articles = Article.objects.select_related(
                    "author", "publisher"
                    ).all()

        else:
            articles = articles = Article.objects.select_related(
                "author", "publisher"
                ).filter(approved=True)

        # checks if user can create articles
        if user.has_perms(["newsletter.add_article"]):
            create_perm = True
        else:
            create_perm = False

        return render(
            request, "newsletter/list_articles.html", {
                "articles": articles,
                "edit_perm": edit_perm,
                "create_perm": create_perm,
                "user_group": group_name}
        )
    else:
        return render(
            request,
            "grabsomore/welcome.html",
            {"error": "You do not have permission to view articles."},
        )


@login_required(login_url=reverse_lazy("grabsomore:login"))
def display_article(request, article_id):
    """Renders a requested article page with article information"""
    user = request.user
    user_group = user.groups.first()
    group_name = user_group.name if user_group else None

    try:
        article = Article.objects.select_related(
            'author', 'publisher'
            ).get(id=article_id)

    except Article.DoesNotExist:
        error = "Article not found."
        messages.error(request, error)
        return redirect("newsletter:list_articles")
    if group_name == "Reader":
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
    """Creates a new Newsletter"""
    user = request.user
    # checks if user has permission to create newsletters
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
                created_at=datetime.now()
            )

            return redirect(reverse("newsletter:list_newsletters"))

        # Show form when page is first loaded (GET request)
        return render(
            request,
            "newsletter/create_newsletter.html"
        )

    else:
        error = "You do not have permission to create newsletters."
        messages.error(request, error)
        return redirect("newsletter:create_newsletter")


@login_required(login_url=reverse_lazy("grabsomore:login"))
@require_POST
def delete_newsletter(request, newsletter_id):
    """deletes requested newsletter"""
    user = request.user
    # checks if user has permission to delete newsletters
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
        error = "You do not have permission to delete newsletters"
        messages.error(request, error)
        return redirect("newsletter:list_newsletters")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def edit_newsletter(request, newsletter_id):
    """Renders edit newsletter page with newsletter information"""
    user = request.user
    # checks if user has permission to edit newsletters
    if user.has_perms(["newsletter.change_newsletter"]):
        try:
            newsletter = Newsletter.objects.select_related(
                "author"
                ).prefetch_related(
                    "articles"
                    ).get(id=newsletter_id)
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

        # Show form when page is first loaded (GET request)
        return render(
            request,
            "newsletter/edit_newsletter.html",
            {"newsletter": newsletter,
             "articles": articles}
        )
    else:
        error = "You do not have permission to edit newsletters."
        messages.error(request, error)
        return redirect("newsletter:list_newsletters")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def list_newsletters(request):
    """Renders list of all newsletters on the page"""
    user = request.user

    if user.has_perms(["newsletter.view_newsletter"]):
        # checks if user is a Journalist
        if user.role == "Journalist":
            newsletters = Newsletter.objects.select_related(
                "author").filter(author=user)

        else:
            newsletters = Newsletter.objects.select_related(
                "author").all()
        edit_perm = False
        if user.has_perms(["newsletter.change_newsletter"]):
            edit_perm = True
        if user.has_perms(["newsletter.add_newsletter"]):
            create_perm = True
        else:
            create_perm = False
        return render(
            request, "newsletter/list_newsletters.html", {
                "newsletters": newsletters,
                "edit_perm": edit_perm,
                "create_perm": create_perm}
        )
    else:
        error = "You do not have permission to view newsletters."
        messages.error(request, error)
        return redirect("grabsomore:welcome")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def display_newsletter(request, newsletter_id):
    """Renders a requested newsletter page with newsletter information"""
    user = request.user

    try:
        newsletter = Newsletter.objects.select_related(
            "author"
            ).prefetch_related(
                "articles"
                ).get(id=newsletter_id)
        articles = newsletter.articles.filter(approved=True)

    except Newsletter.DoesNotExist:
        error = "Newsletter does not exist."
        messages.error(request, error)
        return redirect("newsletter:list_newsletters")

    if check_can_edit(user, newsletter):
        return render(
            request,
            "newsletter/newsletter.html",
            {"newsletter": newsletter, "articles": articles}
        )
    elif user.role == "Reader":
        return render(
            request,
            "newsletter/newsletter.html",
            {"newsletter": newsletter, "articles": articles}
        )
    else:
        error = "Newsletter not found."
        messages.error(request, error)
        return redirect("newsletter:list_newsletters")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def add_article(request, newsletter_id):
    """Renders add article page with selectable articles"""
    user = request.user
    if user.has_perms(["newsletter.change_newsletter"]):
        try:
            newsletter = Newsletter.objects.get(id=newsletter_id)
            articles = list(newsletter.articles.filter(approved=True))

        except Newsletter.DoesNotExist:
            error = "The newsletter does not exist."
            messages.error(request, error)
            return redirect("newsletter:list_newsletters")

        if request.method == "POST":
            temp_articles = request.POST.getlist("articles")
            new_articles = []
            for article_id in temp_articles:
                temp_article = Article.objects.get(id=article_id)
                new_articles.append(temp_article)

            for article in new_articles:
                if article in articles:
                    pass
                else:
                    newsletter.articles.add(article)

            return redirect(reverse("newsletter:list_newsletters"))

        # Show form when page is first loaded (GET request)
        if articles is None:
            pass
        else:
            article_ids = []
            for article in articles:
                article_ids.append(article.id)
            all_articles = Article.objects.exclude(pk__in=article_ids)
        return render(
            request,
            "newsletter/add_article.html",
            {"newsletter": newsletter,
             "all_articles": all_articles}
        )

    else:
        error = "You do not have permission to edit newsletters."
        messages.error(request, error)
        return redirect("newsletter:list_newsletters")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def create_publisher(request):
    """Creates a new Publisher"""
    current_user = request.user
    # checks if user has permission to create publishers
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
                        creator=current_user
                    )[0]
                    current_user.publisher.add(Publisher.objects.get(name=name))
                    return redirect(reverse("newsletter:list_publishers"))

            except IntegrityError:
                error = "Publisher with this name already exists."
                messages.error(request, error)
                return redirect("newsletter:create_publisher")
        # Show form when page is first loaded (GET request)
        return render(
            request,
            "newsletter/create_publisher.html"
        )

    else:
        error = "You do not have permission to create publishers."
        messages.error(request, error)
        return redirect("newsletter:list_publishers")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def edit_publisher(request, publisher_id):
    """Renders edit publisher page with publisher information"""
    current_user = request.user
    # checks if user has permission to edit publishers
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

        # Show form when page is first loaded (GET request)
        return render(
            request,
            "newsletter/edit_publisher.html",
            {"publisher": publisher, "users": users}
        )
    else:
        error = "You do not have permission to edit publishers."
        messages.error(request, error)
        return redirect("newsletter:list_publishers")


@login_required(login_url=reverse_lazy("grabsomore:login"))
def list_publishers(request):
    """Renders list of all publishers on the page"""
    current_user = request.user

    if current_user.has_perms(["newsletter.view_publisher"]):
        publishers = Publisher.objects.filter(creator=current_user)
        edit_perm = False
        if current_user.has_perms(["newsletter.change_publisher"]):
            edit_perm = True
        if current_user.has_perms(["newsletter.add_publisher"]):
            create_perm = True
        else:
            create_perm = False
        return render(
            request, "newsletter/list_publishers.html", {
                "publishers": publishers,
                "edit_perm": edit_perm,
                "create_perm": create_perm}
        )
    else:
        error = "You do not have permission to view publishers."
        messages.error(request, error)
        return redirect("grabsomore:welcome")


@login_required(login_url=reverse_lazy("grabsomore:login"))
@require_POST
def delete_publisher(request, publisher_id):
    """deletes requested publisher"""
    current_user = request.user
    # checks if user has permission to delete publishers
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
    """Renders add users page with selectable users"""
    current_user = request.user
    if current_user.has_perms(["newsletter.change_publisher"]):
        try:
            publisher = Publisher.objects.get(id=publisher_id)
            users = CustomUser.objects.exclude(
                Q(publisher=publisher) |
                Q(role="Reader") |
                Q(role=None)
            )

        except Publisher.DoesNotExist:
            error = "The publisher does not exist."
            messages.error(request, error)
            return redirect("newsletter:list_publishers")

        if request.method == "POST":
            temp_users = request.POST.getlist("users")
            new_users = []
            for user_id in temp_users:
                temp_user = CustomUser.objects.get(id=user_id)
                new_users.append(temp_user)

            for user in new_users:
                if publisher in user.publisher.all():
                    pass
                else:
                    user.publisher.add(publisher)
                    user.save()

            return redirect(reverse("newsletter:list_publishers"))

        # Show form when page is first loaded (GET request)
        if users is None:
            pass
        else:
            return render(
                request,
                "newsletter/add_users.html",
                {"publisher": publisher,
                 "all_users": users}
            )

    else:
        error = "You do not have permission to edit publishers."
        messages.error(request, error)
        return redirect("newsletter:list_publishers")
