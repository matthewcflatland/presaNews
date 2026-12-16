from django.contrib.auth.models import (
    Group,
    Permission,
)  # Django's built-in user, group, and permission models


def _get_or_create_group(name, codenames, app_label="newsletter"):
    """Get or create a Group and assign permissions
    matching the given codenames."""
    group, created = Group.objects.get_or_create(name=name)
    if created:
        permissions = Permission.objects.filter(
            codename__in=codenames,
            content_type__app_label=app_label,
        )
        group.permissions.set(permissions)
    return group


def create_reader():
    """Return the Reader group, creating it with its default permissions
    if needed."""
    return _get_or_create_group(
        name="Reader",
        codenames=[
            "view_article",
            "view_newsletter",
        ],
    )


def create_editor():
    """Return the Editor group, creating it with its default permissions
    if needed."""
    return _get_or_create_group(
        name="Editor",
        codenames=[
            "view_article",
            "change_article",
            "delete_article",
            "view_newsletter",
            "change_newsletter",
            "delete_newsletter",
            "add_newsletter",
            "add_publisher",
            "view_publisher",
            "delete_publisher",
            "change_publisher",
        ],
    )


def create_journalist():
    """Return the Journalist group, creating it with its default permissions
    if needed."""
    return _get_or_create_group(
        name="Journalist",
        codenames=[
            "view_article",
            "change_article",
            "delete_article",
            "add_article",
            "view_newsletter",
            "change_newsletter",
            "delete_newsletter",
            "add_newsletter",
        ],
    )
