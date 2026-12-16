"""Helper functions for creating and configuring user permission groups."""

from django.contrib.auth.models import Group, Permission


def _get_or_create_group(name, codenames, app_label="newsletter"):
    """Retrieve a permission group by name or create it with default
    permissions.

    Permissions are only assigned when the group is newly created.

    :param str name: Name of the Django auth
        :class:`~django.contrib.auth.models.Group` (for example, ``"Reader"``).
    :param list[str] codenames: Permission codenames to assign if the group is
        created.
    :param str app_label: Django app label owning the permissions. Defaults to
        ``"newsletter"``.
    :return: Retrieved or newly created
        :class:`~django.contrib.auth.models.Group` instance.
    :rtype: Group
    """
    group, created = Group.objects.get_or_create(name=name)
    if created:
        permissions = Permission.objects.filter(
            codename__in=codenames,
            content_type__app_label=app_label,
        )
        group.permissions.set(permissions)
    return group


def create_reader():
    """Retrieve or create the Reader group with read-only article and
    newsletter permissions.

    :return: The ``"Reader"`` :class:`~django.contrib.auth.models.Group`
        instance.
    :rtype: Group
    """
    return _get_or_create_group(
        name="Reader",
        codenames=[
            "view_article",
            "view_newsletter",
        ],
    )


def create_editor():
    """Retrieve or create the Editor group with article, newsletter, and
    publisher permissions.

    :return: The ``"Editor"`` :class:`~django.contrib.auth.models.Group`
        instance.
    :rtype: Group
    """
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
    """Retrieve or create the Journalist group with CRUD permissions for
    articles and newsletters.

    :return: The ``"Journalist"`` :class:`~django.contrib.auth.models.Group`
        instance.
    :rtype: Group
    """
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
