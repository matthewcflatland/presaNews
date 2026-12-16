"""Database models for publishers, articles, and newsletters."""

from django.conf import settings
from django.db import models


class Publisher(models.Model):
    """Model representing a publisher in the newsletter system.

    :ivar str name: Unique name of the publisher.
    :ivar CustomUser creator: User account that created the publisher.
    """

    name = models.CharField(max_length=100, unique=True)
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_publishers",
    )
    # The name of the publisher, like "Tech News Daily"

    def __str__(self):
        """Return the publisher name as its string representation.

        :return: Publisher name.
        :rtype: str
        """
        # This makes it easier to see the publisher’s name when printing
        # or in admin pages
        return self.name


class Article(models.Model):
    """Model representing an article in the newsletter system.

    :ivar str title: Title of the article.
    :ivar str content: Body text of the article.
    :ivar CustomUser author: User who authored the article.
    :ivar datetime.datetime created_at: Timestamp when the article was created.
    :ivar bool approved: Whether the article has been approved by an Editor.
    :ivar datetime.datetime | None approved_date: Timestamp when the article
        was approved, if approved.
    :ivar Publisher | None publisher: Optional :class:`Publisher` associated
        with the article.
    """

    title = models.CharField(max_length=200)
    # The title of the article

    content = models.TextField()
    # The main content of the article

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="articles",
    )
    # The user who wrote the article; if the user is deleted,
    # the article is also deleted

    created_at = models.DateTimeField(auto_now_add=True)
    # The date and time when the article was created; set automatically when
    # the article is first created

    approved = models.BooleanField(default=False)

    approved_date = models.DateTimeField(blank=True, null=True)

    publisher = models.ForeignKey(
        Publisher, on_delete=models.CASCADE, null=True, blank=True
    )  # Optional

    def __str__(self):
        """Return the article title as its string representation.

        :return: Article title.
        :rtype: str
        """
        # This makes it easier to see the article’s title when printing
        # or in admin pages
        return self.title


class Newsletter(models.Model):
    """Model representing a newsletter collection of articles.

    :ivar str title: Title of the newsletter.
    :ivar str description: Summary description of the newsletter.
    :ivar datetime.datetime created_at: Timestamp when the newsletter was
        created.
    :ivar CustomUser author: User who created the newsletter.
    :ivar QuerySet[Article] articles: Articles included in the newsletter.
    """

    title = models.CharField(max_length=200)
    # The title of the newsletter

    description = models.TextField()
    # A brief description of the newsletter

    created_at = models.DateTimeField(auto_now_add=True)
    # The date and time when the newsletter was created; set automatically
    # when the newsletter is first created

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="newsletters",
    )
    # The user who created the newsletter; if the user is deleted, the
    # newsletter is also deleted

    articles = models.ManyToManyField(Article, related_name="newsletters")

    def __str__(self):
        """Return the newsletter title as its string representation.

        :return: Newsletter title.
        :rtype: str
        """
        # This makes it easier to see the newsletter’s title when printing
        # or in admin pages
        return self.title
