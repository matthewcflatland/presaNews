import requests
from unittest.mock import patch, MagicMock
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib import messages
from rest_framework.test import APITestCase
from rest_framework import status
from rest_framework.authtoken.models import Token
from grabsomore.utils import create_reader, create_journalist, create_editor
from newsletter.utils import build_email, approve_article
from .models import Article, Newsletter, Publisher
from django.utils import timezone
from django.core.mail import EmailMessage
from django.test import RequestFactory


# Create your tests here.
class ArticleListAPITestCase(APITestCase):
    def setUp(self):
        self.User = get_user_model()
        self.journalist = self.User.objects.create_user(
            username="journalist",
            email="journalist@test.com",
            password="password",
            role="Journalist",
        )
        self.reader = self.User.objects.create_user(
            username="reader",
            email="reader@test.com",
            password="password",
            role="Reader",
        )
        self.journalist.groups.add(create_journalist())
        self.token_j = Token.objects.create(user=self.journalist)
        self.reader.groups.add(create_reader())
        self.token_r = Token.objects.create(user=self.reader)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_r}")

        self.testpublisher = Publisher.objects.create(
            name="testpublisher", creator=self.journalist
        )

        self.article1 = Article.objects.create(
            title="test Article 1",
            content="test article",
            author=self.journalist,
            created_at=timezone.now(),
            publisher=self.testpublisher,
            approved=True,
        )
        self.article2 = Article.objects.create(
            title="test Article 2",
            content="test article",
            author=self.journalist,
            created_at=timezone.now(),
            publisher=self.testpublisher,
            approved=False,
        )
        self.article3 = Article.objects.create(
            title="test Article 3",
            content="test article",
            author=self.journalist,
            created_at=timezone.now(),
            publisher=self.testpublisher,
            approved=True,
        )
        self.url = reverse("api_articles")

    def test_list_articles_endpoint(self):
        """Test GET /api/articles"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(response.data[0]["title"], self.article1.title)
        self.assertEqual(response.data[1]["title"], self.article3.title)

    def test_create_article(self):
        """Test POST /api/articles"""
        data = {
            "title": "test Article 4",
            "content": "test",
            "author": self.journalist.id,
            "created_at": self.article1.created_at,
            "publisher": self.testpublisher.id,
            "approved": False,
        }

        # trying to create article as reader
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # trying to create article as journalist
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_j}")
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["title"], "test Article 4")


class SingleArticleAPITestCase(APITestCase):
    def setUp(self):
        self.User = get_user_model()
        self.journalist = self.User.objects.create_user(
            username="journalist",
            email="journalist@test.com",
            password="password",
            role="Journalist",
        )
        self.reader = self.User.objects.create_user(
            username="reader",
            email="reader@test.com",
            password="password",
            role="Reader",
        )
        self.editor = self.User.objects.create_user(
            username="editor",
            email="editor@test.com",
            password="password",
            role="Editor",
        )
        self.journalist.groups.add(create_journalist())
        self.token_j = Token.objects.create(user=self.journalist)

        self.reader.groups.add(create_reader())
        self.token_r = Token.objects.create(user=self.reader)

        self.editor.groups.add(create_editor())
        self.token_e = Token.objects.create(user=self.editor)

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_r}")

        self.testpublisher = Publisher.objects.create(
            name="testpublisher", creator=self.editor
        )

        self.article1 = Article.objects.create(
            title="test Article 1",
            content="test article",
            author=self.journalist,
            created_at=timezone.now(),
            publisher=self.testpublisher,
            approved=False,
        )
        self.article2 = Article.objects.create(
            title="test Article 2",
            content="test article",
            author=self.journalist,
            created_at=timezone.now(),
            publisher=self.testpublisher,
            approved=True,
        )

        self.url = reverse(
            "api_article", kwargs={"article_id": self.article1.pk}
        )

    def test_api_display_article(self):
        """testing API endpoint displaying single article"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], self.article1.title)

    def test_api_edit_article_reader(self):
        """testing API endpoint reader role editing an article"""
        data = {
            "title": "test Article updated!",
            "content": "test",
            "author": self.journalist.id,
            "created_at": self.article1.created_at,
            "publisher": self.testpublisher.id,
            "approved": False,
        }

        # sending edit request as reader
        response = self.client.put(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data, "You do not have permission to edit articles."
        )

    def test_api_edit_article_journalist(self):
        """testing API endpoint journalist role editing an article"""
        data = {
            "title": "test Article updated!",
            "content": "test",
            "author": self.journalist.id,
            "created_at": self.article1.created_at,
            "publisher": self.testpublisher.id,
            "approved": False,
        }

        # sending edit request as journalist
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_j}")
        response = self.client.put(self.url, data, format="json")
        updated_response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            updated_response.data["title"], "test Article updated!"
        )

        data = {
            "title": "test Article updated!",
            "content": "test",
            "author": self.journalist.id,
            "created_at": self.article1.created_at,
            "publisher": self.testpublisher.id,
            "approved": True,
        }

        response = self.client.put(self.url, data, format="json")
        updated_response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(updated_response.data["approved"], False)

    @patch("newsletter.utils.requests.post")
    def test_api_edit_article_editor(self, mock_fetch):
        """testing API endpoint editor role editing an article"""
        data = {
            "title": "test Article updated!2",
            "content": "test",
            "author": self.journalist.id,
            "created_at": self.article1.created_at,
            "publisher": self.testpublisher.id,
            "approved": False,
        }
        # sending edit request as editor
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_e}")
        response = self.client.put(self.url, data, format="json")
        updated_response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            updated_response.data["title"], "test Article updated!2"
        )

    @patch("newsletter.utils.requests.post")
    def test_api_edit_article_editor_approved(self, mock_fetch):
        """testing API endpoint editor role editing an article
        and approving it"""
        data = {
            "title": "test Article updated!3",
            "content": "test",
            "author": self.journalist.id,
            "created_at": self.article1.created_at,
            "publisher": self.testpublisher.id,
            "approved": True,
        }
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_e}")
        response = self.client.put(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["approved"], True)
        mock_fetch.assert_called()

    def test_api_approve(self):
        """Testing API_Approved for an unauthenticated request"""
        data = {"article_id": self.article2.id}
        url = reverse("api_approved")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_e}")
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_j}")
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_api_delete_article_reader(self):
        """testing API endpoint reader role deleting an article"""
        response = self.client.delete(self.url)
        updated_response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data, "You do not have permission to delete articles."
        )
        self.assertEqual(updated_response.data["title"], self.article1.title)

    def test_api_delete_article_journalist(self):
        """testing API endpoint journalist role deleting an article"""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_j}")
        response = self.client.delete(self.url)
        updated_response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(
            updated_response.status_code, status.HTTP_404_NOT_FOUND
        )
        self.assertEqual(updated_response.data, "Article does not exist")

    def test_api_delete_article_editor(self):
        """testing API endpoint editor role deleting an article"""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_e}")
        response = self.client.delete(self.url)
        updated_response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(
            updated_response.status_code, status.HTTP_404_NOT_FOUND
        )
        self.assertEqual(updated_response.data, "Article does not exist")


class APISubscribeTestCase(APITestCase):
    def setUp(self):

        self.User = get_user_model()
        self.reader = self.User.objects.create_user(
            username="reader",
            email="reader@test.com",
            password="password",
            role="Reader",
        )

        self.journalist = self.User.objects.create_user(
            username="journalist",
            email="journalist@test.com",
            password="password",
            role="Journalist",
        )
        self.journalist2 = self.User.objects.create_user(
            username="journalist2",
            email="journalist2@test.com",
            password="password",
            role="Journalist",
        )
        self.journalist3 = self.User.objects.create_user(
            username="journalist3",
            email="journalist3@test.com",
            password="password",
            role="Journalist",
        )
        self.journalist4 = self.User.objects.create_user(
            username="journalist4",
            email="journalist4@test.com",
            password="password",
            role="Journalist",
        )
        self.reader.groups.add(create_reader())
        self.token_r = Token.objects.create(user=self.reader)

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_r}")

        self.testpublisher = Publisher.objects.create(
            name="testpublisher", creator=self.journalist
        )
        self.testpublisher2 = Publisher.objects.create(
            name="testpublisher2", creator=self.journalist
        )

        self.article1 = Article.objects.create(
            title="test Article 1",
            content="test article",
            author=self.journalist,
            created_at=timezone.now(),
            publisher=self.testpublisher,
            approved=True,
        )
        self.article2 = Article.objects.create(
            title="test Article 2",
            content="test article",
            author=self.journalist2,
            created_at=timezone.now(),
            publisher=self.testpublisher2,
            approved=True,
        )
        self.article3 = Article.objects.create(
            title="test Article 3",
            content="test article",
            author=self.journalist3,
            created_at=timezone.now(),
            publisher=self.testpublisher,
            approved=True,
        )
        self.article4 = Article.objects.create(
            title="test Article 4",
            content="test article",
            author=self.journalist4,
            created_at=timezone.now(),
            publisher=self.testpublisher2,
            approved=True,
        )

        self.url = reverse("api_subscribed")

    def test_journalist_subscription(self):
        """testing API Endpoint pulling articles from journalist"""
        # adding first journalist to subscription
        self.reader.journalist_subscriptions.set([self.journalist])
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title"], self.article1.title)

        # adding another journalist to subscription
        self.reader.journalist_subscriptions.add(self.journalist3)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(response.data[0]["title"], self.article1.title)
        self.assertEqual(response.data[1]["title"], self.article3.title)

    def test_publisher_subscription(self):
        """testing API Endpoint pulling articles from publisher"""
        # adding publisher to subscription
        self.reader.publisher_subscriptions.set([self.testpublisher2])
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(response.data[0]["title"], self.article2.title)
        self.assertEqual(response.data[1]["title"], self.article4.title)

    def test_both_subscription(self):
        """testing API Endpoint pulling articles from both publisher
        and journalist"""
        # adding journalist and publisher to subscription
        self.reader.journalist_subscriptions.set([self.journalist])
        self.reader.publisher_subscriptions.set([self.testpublisher2])
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 3)
        self.assertEqual(response.data[0]["title"], self.article1.title)
        self.assertEqual(response.data[1]["title"], self.article2.title)
        self.assertEqual(response.data[2]["title"], self.article4.title)


class NewsletterTestCase(TestCase):
    def setUp(self):
        self.client = Client()

        self.User = get_user_model()
        self.journalist = self.User.objects.create_user(
            username="journalist",
            email="journalist@test.com",
            password="password",
            role="Journalist",
        )
        self.reader = self.User.objects.create_user(
            username="reader",
            email="reader@test.com",
            password="password",
            role="Reader",
        )
        self.editor = self.User.objects.create_user(
            username="editor",
            email="editor@test.com",
            password="password",
            role="Editor",
        )
        self.journalist.groups.add(create_journalist())

        self.reader.groups.add(create_reader())

        self.editor.groups.add(create_editor())

        self.testpublisher = Publisher.objects.create(
            name="testpublisher", creator=self.editor
        )
        self.newsletter1 = Newsletter.objects.create(
            title="Newsletter 1 Test",
            description="test description",
            author=self.journalist,
            created_at=timezone.now(),
        )
        self.newsletter2 = Newsletter.objects.create(
            title="Newsletter 2 Test",
            description="test description",
            author=self.journalist,
            created_at=timezone.now(),
        )
        self.newsletter3 = Newsletter.objects.create(
            title="Newsletter 3 Test",
            description="test description",
            author=self.journalist,
            created_at=timezone.now(),
        )
        self.newsletter4 = Newsletter.objects.create(
            title="Newsletter 4 Test",
            description="test description",
            author=self.journalist,
            created_at=timezone.now(),
        )

    def test_display_newsletter(self):
        """testing newsletters can been displayed"""
        self.client.login(username="reader", password="password")
        response = self.client.get(reverse("newsletter:list_newsletters"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn(self.newsletter1.title, response.content.decode())

    def test_create_newsletter(self):
        """testing creating newsletters based on user role"""
        url = reverse("newsletter:create_newsletter")
        data = {"title": "test newsletter", "description": "description"}
        data2 = {"title": "test newsletter2", "description": "description"}

        self.client.login(username="reader", password="password")
        response = self.client.post(url, data, format="json", follow=True)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        stored_messages = list(response.context["messages"])
        self.assertEqual(len(stored_messages), 1)
        self.assertEqual(stored_messages[0].level, messages.ERROR)
        self.assertEqual(
            str(stored_messages[0]),
            "You do not have permission to create newsletters.",
        )
        with self.assertRaises(Newsletter.DoesNotExist):
            Newsletter.objects.get(title="test newsletter")
        self.client.logout()

        self.client.login(username="editor", password="password")
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        newsletter = Newsletter.objects.get(title="test newsletter")
        self.assertEqual(newsletter.title, "test newsletter")
        self.client.logout()

        self.client.login(username="journalist", password="password")
        response = self.client.post(url, data2, format="json")
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        newsletter = Newsletter.objects.get(title="test newsletter2")
        self.assertEqual(newsletter.title, "test newsletter2")

    def test_delete_newsletter(self):
        """testing deleting newsletters based on user role"""
        url = reverse(
            "newsletter:delete_newsletter",
            kwargs={"newsletter_id": self.newsletter4.pk},
        )
        url2 = reverse(
            "newsletter:delete_newsletter",
            kwargs={"newsletter_id": self.newsletter3.pk},
        )

        self.client.login(username="reader", password="password")
        response = self.client.post(url, follow=True)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        stored_messages = list(response.context["messages"])
        self.assertEqual(len(stored_messages), 1)
        self.assertEqual(stored_messages[0].level, messages.ERROR)
        self.assertEqual(
            str(stored_messages[0]),
            "You do not have permission to delete newsletters.",
        )
        newsletter = Newsletter.objects.get(id=self.newsletter4.pk)
        self.assertEqual(newsletter.title, self.newsletter4.title)
        self.client.logout()

        self.client.login(username="editor", password="password")
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        with self.assertRaises(Newsletter.DoesNotExist):
            Newsletter.objects.get(id=self.newsletter4.id)
        self.client.logout()

        self.client.login(username="journalist", password="password")
        response = self.client.post(url2)
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        with self.assertRaises(Newsletter.DoesNotExist):
            Newsletter.objects.get(id=self.newsletter3.id)

    def test_edit_newsletter(self):
        """testing editing newsletters based on user role"""
        url = reverse(
            "newsletter:edit_newsletter",
            kwargs={"newsletter_id": self.newsletter4.pk},
        )
        data = {"new_title": "updated1", "new_description": "description"}
        data2 = {"new_title": "updated2", "new_description": "description"}

        self.client.login(username="reader", password="password")
        response = self.client.post(url, data, format="json", follow=True)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        stored_messages = list(response.context["messages"])
        self.assertEqual(len(stored_messages), 1)
        self.assertEqual(stored_messages[0].level, messages.ERROR)
        self.assertEqual(
            str(stored_messages[0]),
            "You do not have permission to edit newsletters.",
        )
        newsletter = Newsletter.objects.get(id=self.newsletter4.pk)
        self.assertNotEqual(newsletter.title, "updated1")
        self.client.logout()

        self.client.login(username="editor", password="password")
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        newsletter = Newsletter.objects.get(id=self.newsletter4.pk)
        self.assertEqual(newsletter.title, "updated1")
        self.client.logout()

        self.client.login(username="journalist", password="password")
        response = self.client.post(url, data2, format="json")
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        newsletter = Newsletter.objects.get(id=self.newsletter4.pk)
        self.assertEqual(newsletter.title, "updated2")


class BuildEmailTestCase(TestCase):
    def setUp(self):
        self.User = get_user_model()
        self.factory = RequestFactory()
        self.journalist = self.User.objects.create_user(
            username="journalist",
            email="journalist@test.com",
            password="password",
            role="Journalist",
        )
        self.journalist.groups.add(create_journalist())

        self.editor = self.User.objects.create_user(
            username="editor",
            email="editor@test.com",
            password="password",
            role="Editor",
        )
        self.editor_token = Token.objects.create(user=self.editor)
        self.editor.groups.add(create_editor())

        self.reader1 = self.User.objects.create_user(
            username="reader1",
            email="reader1@test.com",
            password="password",
            role="Reader",
        )
        self.reader2 = self.User.objects.create_user(
            username="reader2",
            email="reader2@test.com",
            password="password",
            role="Reader",
        )
        self.reader1.groups.add(create_reader())
        self.reader1.journalist_subscriptions.add(self.journalist)
        self.reader2.groups.add(create_reader())
        self.reader2.journalist_subscriptions.add(self.journalist)

        self.publisher = Publisher.objects.create(
            name="testpublisher",
            creator=self.editor,
        )
        self.article = Article.objects.create(
            title="Breaking Django Test News",
            content="Test body content",
            author=self.journalist,
            created_at=timezone.now(),
            publisher=self.publisher,
            approved=False,
        )

    @patch("newsletter.utils.get_connection")
    def test_build_email_does_not_send_emails(self, mock_get_connection):
        """Test build_email creates EmailMessage objects without sending."""
        request = self.factory.post("/")
        url = request.build_absolute_uri(
            reverse("newsletter:article", args=[self.article.id])
        )
        emails = build_email(url, [self.reader1, self.reader2], self.article)

        self.assertEqual(len(emails), 2)
        self.assertIsInstance(emails[0], EmailMessage)
        self.assertEqual(
            emails[0].subject,
            f"New article from subscriptions: {self.article.title}",
        )
        self.assertEqual(emails[0].to, [self.reader1.email])
        self.assertIn(f"Hello {self.reader1.username},", emails[0].body)
        self.assertIn(url, emails[0].body)
        mock_get_connection.assert_not_called()

    def test_build_email_empty_users(self):
        """Test build_email returns an empty list when given no users."""
        request = self.factory.post("/")
        url = request.build_absolute_uri(
            reverse("newsletter:article", args=[self.article.id])
        )
        emails = build_email(url, [], self.article)
        self.assertEqual(emails, [])

    @patch("newsletter.utils.requests.post")
    @patch("newsletter.utils.get_connection")
    def test_approve_article_sends_mocked_emails(
        self, mock_get_connection, mock_post
    ):
        """Test approve_article builds and sends emails via
        mocked connection."""
        mock_connection = MagicMock()
        mock_get_connection.return_value = mock_connection
        mock_post.return_value.raise_for_status = MagicMock()

        request = self.factory.post("/")
        request.user = self.editor

        error = approve_article(request, self.article)

        self.article.refresh_from_db()
        self.assertIsNone(error)
        self.assertTrue(self.article.approved)
        mock_get_connection.assert_called_once()
        mock_connection.send_messages.assert_called_once()

        sent_emails = mock_connection.send_messages.call_args[0][0]
        self.assertEqual(len(sent_emails), 2)
        recipients = [msg.to[0] for msg in sent_emails]
        self.assertEqual(
            sorted(recipients),
            [self.reader1.email, self.reader2.email],
        )
        mock_post.assert_called_once()

    @patch("newsletter.utils.requests.post")
    @patch("newsletter.utils.get_connection")
    def test_approve_article_connection_error_still_approves_and_sends_email(
        self, mock_get_connection, mock_post
    ):
        """Test approve_article handles ConnectionError without failing
        approval or email delivery."""
        mock_connection = MagicMock()
        mock_get_connection.return_value = mock_connection
        mock_post.side_effect = requests.exceptions.ConnectionError(
            "Connection refused"
        )

        request = self.factory.post("/")
        request.user = self.editor

        error = approve_article(request, self.article)

        self.article.refresh_from_db()
        self.assertTrue(self.article.approved)
        self.assertEqual(
            error, "Error: Could not reach the approval API service."
        )
        mock_connection.send_messages.assert_called_once()

    @patch("newsletter.utils.requests.post")
    @patch("newsletter.utils.get_connection")
    def test_approve_article_timeout_error(
        self, mock_get_connection, mock_post
    ):
        """Test approve_article handles Timeout exceptions cleanly."""
        mock_connection = MagicMock()
        mock_get_connection.return_value = mock_connection
        mock_post.side_effect = requests.exceptions.Timeout("Timed out")

        request = self.factory.post("/")
        request.user = self.editor

        error = approve_article(request, self.article)

        self.article.refresh_from_db()
        self.assertTrue(self.article.approved)
        self.assertEqual(
            error,
            "Error: Approval API request timed out. Please try again later.",
        )
        mock_connection.send_messages.assert_called_once()

    @patch("newsletter.utils.requests.post")
    @patch("newsletter.utils.get_connection")
    def test_edit_article_shows_warning_when_approval_api_fails(
        self, mock_get_connection, mock_post
    ):
        """Test edit_article surfaces a warning message if approval API fails
        while still approving the article."""
        mock_connection = MagicMock()
        mock_get_connection.return_value = mock_connection
        mock_post.side_effect = requests.exceptions.ConnectionError(
            "Service down"
        )

        client = Client()
        client.login(username="editor", password="password")
        url = reverse("newsletter:edit_article", args=[self.article.id])

        response = client.post(
            url,
            {
                "new_title": "Approved Despite API Error",
                "new_content": "Updated body",
                "publisher": self.publisher.id,
            },
            follow=True,
        )

        self.article.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(self.article.approved)
        self.assertEqual(self.article.title, "Approved Despite API Error")

        stored_messages = list(response.context["messages"])
        self.assertEqual(len(stored_messages), 1)
        self.assertEqual(stored_messages[0].level, messages.WARNING)
        self.assertEqual(
            str(stored_messages[0]),
            "Error: Could not reach the approval API service.",
        )
