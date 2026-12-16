from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Pattern, Like, Favorite


class PatternSocialTests(TestCase):

    def setUp(self):

        self.author = User.objects.create_user(
            username='author',
            password='testpassword123'
        )

        self.reader = User.objects.create_user(
            username='reader',
            password='testpassword123'
        )

        self.pattern = Pattern.objects.create(
            title='Тестовая схема',
            author=self.author,
            is_public=True
        )

        self.client.force_login(self.reader)

        self.like_url = reverse(
            'pattern_like',
            args=[self.pattern.pk]
        )

        self.favorite_url = reverse(
            'pattern_favorite',
            args=[self.pattern.pk]
        )

    def test_like_does_not_create_favorite(self):

        self.client.post(
            self.like_url,
            {'action': 'add'}
        )

        self.assertTrue(
            Like.objects.filter(
                user=self.reader,
                pattern=self.pattern
            ).exists()
        )

        self.assertFalse(
            Favorite.objects.filter(
                user=self.reader,
                pattern=self.pattern
            ).exists()
        )

        self.pattern.refresh_from_db()
        self.assertEqual(self.pattern.likes_count, 1)

    def test_favorite_does_not_create_like(self):

        self.client.post(
            self.favorite_url,
            {'action': 'add'}
        )

        self.assertTrue(
            Favorite.objects.filter(
                user=self.reader,
                pattern=self.pattern
            ).exists()
        )

        self.assertFalse(
            Like.objects.filter(
                user=self.reader,
                pattern=self.pattern
            ).exists()
        )

        self.pattern.refresh_from_db()
        self.assertEqual(self.pattern.likes_count, 0)

    def test_remove_favorite_keeps_like(self):

        self.client.post(
            self.like_url,
            {'action': 'add'}
        )

        self.client.post(
            self.favorite_url,
            {'action': 'add'}
        )

        self.client.post(
            self.favorite_url,
            {'action': 'remove'}
        )

        self.assertTrue(
            Like.objects.filter(
                user=self.reader,
                pattern=self.pattern
            ).exists()
        )

        self.assertFalse(
            Favorite.objects.filter(
                user=self.reader,
                pattern=self.pattern
            ).exists()
        )

        self.pattern.refresh_from_db()
        self.assertEqual(self.pattern.likes_count, 1)

    def test_remove_like_keeps_favorite(self):

        self.client.post(
            self.like_url,
            {'action': 'add'}
        )

        self.client.post(
            self.favorite_url,
            {'action': 'add'}
        )

        self.client.post(
            self.like_url,
            {'action': 'remove'}
        )

        self.assertTrue(
            Favorite.objects.filter(
                user=self.reader,
                pattern=self.pattern
            ).exists()
        )

        self.pattern.refresh_from_db()
        self.assertEqual(self.pattern.likes_count, 0)

    def test_duplicate_actions(self):

        for _ in range(2):

            self.client.post(
                self.like_url,
                {'action': 'add'}
            )

            self.client.post(
                self.favorite_url,
                {'action': 'add'}
            )

        self.assertEqual(
            Like.objects.filter(
                pattern=self.pattern
            ).count(),
            1
        )

        self.assertEqual(
            Favorite.objects.filter(
                pattern=self.pattern
            ).count(),
            1
        )

        self.pattern.refresh_from_db()
        self.assertEqual(self.pattern.likes_count, 1)

    def test_private_pattern(self):

        self.pattern.is_public = False
        self.pattern.save(update_fields=['is_public'])

        response = self.client.post(
            self.like_url,
            {'action': 'add'}
        )

        self.assertEqual(response.status_code, 404)

        response = self.client.post(
            self.favorite_url,
            {'action': 'add'}
        )

        self.assertEqual(response.status_code, 404)

    def test_guest_cannot_use_actions(self):

        self.client.logout()

        for url in (self.like_url, self.favorite_url):

            response = self.client.post(
                url,
                {'action': 'add'}
            )

            self.assertEqual(response.status_code, 302)

        self.assertFalse(Like.objects.exists())
        self.assertFalse(Favorite.objects.exists())

    def test_actions_require_post(self):

        for url in (self.like_url, self.favorite_url):

            response = self.client.get(url)

            self.assertEqual(response.status_code, 405)

    def test_favorite_hidden_after_unpublishing(self):

        self.client.post(
            self.favorite_url,
            {'action': 'add'}
        )

        self.pattern.is_public = False
        self.pattern.save(update_fields=['is_public'])

        response = self.client.get(reverse('profile'))

        self.assertFalse(
            response.context['favorite_patterns'].exists()
        )

    def test_delete_pattern(self):

        self.client.post(
            self.like_url,
            {'action': 'add'}
        )

        self.client.post(
            self.favorite_url,
            {'action': 'add'}
        )

        self.pattern.delete()

        self.assertFalse(Like.objects.exists())
        self.assertFalse(Favorite.objects.exists())