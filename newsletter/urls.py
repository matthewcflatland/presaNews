from django.urls import path
from . import views

app_name = "newsletter"

urlpatterns = [
    path("", views.list_articles, name="list_articles"),
    path(
        "article/<int:article_id>/",
        views.display_article,
        name="article",
    ),
    path(
        "edit_article/<int:article_id>/",
        views.edit_article,
        name="edit_article",
    ),
    path(
        "delete_article/<int:article_id>/",
        views.delete_article,
        name="delete_article",
    ),
    path("create_article/", views.create_article, name="create_article"),
    path("list_newsletters", views.list_newsletters, name="list_newsletters"),
    path(
        "newsletter/<int:newsletter_id>/",
        views.display_newsletter,
        name="newsletter",
    ),
    path(
        "edit_newsletter/<int:newsletter_id>/",
        views.edit_newsletter,
        name="edit_newsletter",
    ),
    path(
        "delete_newsletter/<int:newsletter_id>/",
        views.delete_newsletter,
        name="delete_newsletter",
    ),
    path(
        "create_newsletter/",
        views.create_newsletter,
        name="create_newsletter",
    ),
    path(
        "subscribe_journalist/<int:article_id>/",
        views.subscribe_journalist,
        name="subscribe_journalist",
    ),
    path(
        "subscribe_publisher/<int:article_id>/",
        views.subscribe_publisher,
        name="subscribe_publisher",
    ),
    path(
        "view_subscriptions/",
        views.view_subscriptions,
        name="view_subscriptions",
    ),
    path(
        "add_article/<int:newsletter_id>/",
        views.add_article,
        name="add_article",
    ),
    path("create_publisher/", views.create_publisher, name="create_publisher"),
    path(
        "edit_publisher/<int:publisher_id>/",
        views.edit_publisher,
        name="edit_publisher",
    ),
    path("publishers/", views.list_publishers, name="list_publishers"),
    path(
        "delete_publisher/<int:publisher_id>/",
        views.delete_publisher,
        name="delete_publisher",
    ),
    path("add_users/<int:publisher_id>/", views.add_users, name="add_users"),
]
