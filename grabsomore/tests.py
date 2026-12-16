from datetime import datetime
from django.test import TestCase
from django.utils import timezone
from .models import ResetToken, CustomUser


class UserModelTest(TestCase):
    """Test case for the CustomUser model."""
    def setUp(self):
        # Create a User object for testing
        self.user = CustomUser.objects.create_user(
            username="testuser", password="testpassword", email="test@test.com"
        )

    def test_user_has_username(self):
        # Test that a User object has the expected username
        self.assertEqual(self.user.username, "testuser")

    def test_user_has_password(self):
        # Test that a User object has the expected password
        self.assertTrue(self.user.check_password("testpassword"))

    def test_create_user(self):
        count = 10
        for i in range(count):
            self.user = CustomUser.objects.create_user(
                username=f"testuser{i}",
                password="testpassword",
                email=f"test{i}@test.com"
            )

        user_list = CustomUser.objects.all()
        self.assertEqual(len(user_list), 11)


class ResetTokenModelTest(TestCase):
    """Test case for the ResetToken model."""
    def setUp(self):
        # Create a User object for testing
        self.user = CustomUser.objects.create_user(
            username="testuser", password="testpassword", email="test@test.com"
        )
        self.expiry_date = timezone.make_aware(
            datetime(2026, 12, 31, 23, 59, 59)
        )
        # Create a ResetToken object for testing
        self.reset_token = ResetToken.objects.create(
            user=self.user,
            token="testtoken",
            expiry_date=self.expiry_date,
            used=False,
        )

    def test_reset_token_has_user(self):
        # Test that a ResetToken object has the expected user
        self.assertEqual(self.reset_token.user, self.user)

    def test_reset_token_has_token(self):
        # Test that a ResetToken object has the expected token
        self.assertEqual(self.reset_token.token, "testtoken")

    def test_reset_token_has_expiry_date(self):
        # Test that a ResetToken object has the expected expiry date
        self.assertEqual(
            self.reset_token.expiry_date, self.expiry_date
        )

    def test_reset_token_has_used_flag(self):
        # Test that a ResetToken object has the expected used flag
        self.assertFalse(self.reset_token.used)
