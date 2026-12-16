from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Pattern, Like, Favorite, Comment, Follow
from django.db import IntegrityError, transaction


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
        
class CommentTests(TestCase):

    def setUp(self):

        self.author = User.objects.create_user(
            username='comment_author',
            password='testpassword123'
        )

        self.reader = User.objects.create_user(
            username='comment_reader',
            password='testpassword123'
        )

        self.pattern = Pattern.objects.create(
            title='Схема для комментариев',
            author=self.author,
            is_public=True
        )

        self.client.force_login(self.reader)

        self.create_url = reverse(
            'comment_create',
            args=[self.pattern.pk]
        )

    def test_create_comment(self):

        response = self.client.post(
            self.create_url,
            {'text': 'Очень красивая схема!'}
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            Comment.objects.filter(
                user=self.reader,
                pattern=self.pattern,
                text='Очень красивая схема!'
            ).exists()
        )

    def test_multiple_comments(self):

        for text in ['Первый комментарий', 'Второй комментарий']:

            self.client.post(
                self.create_url,
                {'text': text}
            )

        self.assertEqual(
            Comment.objects.filter(
                user=self.reader,
                pattern=self.pattern
            ).count(),
            2
        )

    def test_invalid_comment(self):

        for text in ['', '   ', 'а' * 1001]:

            response = self.client.post(
                self.create_url,
                {'text': text}
            )

            self.assertEqual(response.status_code, 400)

        self.assertFalse(Comment.objects.exists())

    def test_edit_own_comment(self):

        comment = Comment.objects.create(
            user=self.reader,
            pattern=self.pattern,
            text='Первый текст'
        )

        response = self.client.post(
            reverse('comment_edit', args=[comment.pk]),
            {'text': 'Изменённый текст'}
        )

        self.assertEqual(response.status_code, 302)

        comment.refresh_from_db()

        self.assertEqual(
            comment.text,
            'Изменённый текст'
        )

        self.assertIsNotNone(comment.edited_at)

    def test_delete_own_comment(self):

        comment = Comment.objects.create(
            user=self.reader,
            pattern=self.pattern,
            text='Комментарий для удаления'
        )

        response = self.client.post(
            reverse('comment_delete', args=[comment.pk])
        )

        self.assertEqual(response.status_code, 302)

        self.assertFalse(
            Comment.objects.filter(pk=comment.pk).exists()
        )

    def test_cannot_manage_other_comment(self):

        comment = Comment.objects.create(
            user=self.author,
            pattern=self.pattern,
            text='Чужой комментарий'
        )

        response = self.client.post(
            reverse('comment_edit', args=[comment.pk]),
            {'text': 'Попытка изменения'}
        )

        self.assertEqual(response.status_code, 404)

        response = self.client.post(
            reverse('comment_delete', args=[comment.pk])
        )

        self.assertEqual(response.status_code, 404)

        comment.refresh_from_db()

        self.assertEqual(
            comment.text,
            'Чужой комментарий'
        )

    def test_guest_can_read_but_not_create_comment(self):

        Comment.objects.create(
            user=self.reader,
            pattern=self.pattern,
            text='Публичный комментарий'
        )

        self.client.logout()

        response = self.client.get(
            reverse('pattern_detail', args=[self.pattern.pk])
        )

        self.assertContains(
            response,
            'Публичный комментарий'
        )

        response = self.client.post(
            self.create_url,
            {'text': 'Комментарий гостя'}
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(Comment.objects.count(), 1)

    def test_private_pattern_comments(self):

        Comment.objects.create(
            user=self.reader,
            pattern=self.pattern,
            text='Скрытый комментарий'
        )

        self.pattern.is_public = False
        self.pattern.save(update_fields=['is_public'])

        response = self.client.post(
            self.create_url,
            {'text': 'Новый комментарий'}
        )

        self.assertEqual(response.status_code, 404)

        self.client.force_login(self.author)

        response = self.client.get(
            reverse('pattern_detail', args=[self.pattern.pk])
        )

        self.assertEqual(response.status_code, 200)

        self.assertNotContains(
            response,
            'Скрытый комментарий'
        )

    def test_delete_pattern_removes_comments(self):

        Comment.objects.create(
            user=self.reader,
            pattern=self.pattern,
            text='Тестовый комментарий'
        )

        self.pattern.delete()

        self.assertFalse(Comment.objects.exists())

    def test_comments_pagination(self):

        for number in range(11):

            Comment.objects.create(
                user=self.reader,
                pattern=self.pattern,
                text=f'Комментарий {number}'
            )

        response = self.client.get(
            reverse('pattern_detail', args=[self.pattern.pk])
        )

        self.assertEqual(
            len(response.context['comments_page']),
            10
        )

        response = self.client.get(
            reverse('pattern_detail', args=[self.pattern.pk]),
            {'comments_page': 2}
        )

        self.assertEqual(
            len(response.context['comments_page']),
            1
        )
        
class AuthorProfileTests(TestCase):

    def setUp(self):

        self.author = User.objects.create_user(
            username='public_author',
            email='private_author@example.com',
            password='testpassword123'
        )

        self.reader = User.objects.create_user(
            username='profile_reader',
            password='testpassword123'
        )

        self.public_pattern = Pattern.objects.create(
            title='Публичная схема автора',
            author=self.author,
            is_public=True,
            likes_count=3
        )

        self.private_pattern = Pattern.objects.create(
            title='Секретная схема автора',
            author=self.author,
            is_public=False,
            likes_count=10
        )

        self.author_url = reverse(
            'author_profile',
            args=[self.author.pk]
        )

        self.follow_url = reverse(
            'author_follow',
            args=[self.author.pk]
        )

    def test_guest_can_view_public_profile(self):

        response = self.client.get(self.author_url)

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.author.username
        )

        self.assertContains(
            response,
            self.public_pattern.title
        )

        self.assertNotContains(
            response,
            self.private_pattern.title
        )

        self.assertNotContains(
            response,
            self.author.email
        )

    def test_public_statistics(self):

        response = self.client.get(self.author_url)

        self.assertEqual(
            response.context['patterns_count'],
            1
        )

        self.assertEqual(
            response.context['total_likes'],
            3
        )

    def test_follow_author(self):

        self.client.force_login(self.reader)

        response = self.client.post(
            self.follow_url,
            {'action': 'add'}
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            Follow.objects.filter(
                follower=self.reader,
                following=self.author
            ).exists()
        )

        response = self.client.get(self.author_url)

        self.assertTrue(
            response.context['is_following']
        )

        self.assertEqual(
            response.context['followers_count'],
            1
        )

    def test_duplicate_follow(self):

        self.client.force_login(self.reader)

        for _ in range(2):

            self.client.post(
                self.follow_url,
                {'action': 'add'}
            )

        self.assertEqual(
            Follow.objects.filter(
                follower=self.reader,
                following=self.author
            ).count(),
            1
        )

    def test_unfollow_from_profile(self):

        Follow.objects.create(
            follower=self.reader,
            following=self.author
        )

        self.client.force_login(self.reader)

        response = self.client.post(
            self.follow_url,
            {
                'action': 'remove',
                'source': 'profile'
            }
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            response.url,
            reverse('profile') + '?section=following#following'
        )

        self.assertFalse(
            Follow.objects.filter(
                follower=self.reader,
                following=self.author
            ).exists()
        )

    def test_cannot_follow_self(self):

        self.client.force_login(self.author)

        response = self.client.post(
            self.follow_url,
            {'action': 'add'}
        )

        self.assertEqual(response.status_code, 400)

        self.assertFalse(Follow.objects.exists())

    def test_database_prevents_self_follow(self):

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                Follow.objects.create(
                    follower=self.author,
                    following=self.author
                )

    def test_follow_requires_login_and_post(self):

        response = self.client.post(
            self.follow_url,
            {'action': 'add'}
        )

        self.assertEqual(response.status_code, 302)

        self.client.force_login(self.reader)

        response = self.client.get(self.follow_url)

        self.assertEqual(response.status_code, 405)

        self.assertFalse(Follow.objects.exists())

    def test_follow_lists_are_private(self):

        Follow.objects.create(
            follower=self.reader,
            following=self.author
        )

        response = self.client.get(self.author_url)

        self.assertNotContains(
            response,
            self.reader.username
        )

        self.assertNotIn(
            'my_followers',
            response.context
        )

        self.client.force_login(self.reader)

        response = self.client.get(
            reverse('profile')
        )

        self.assertEqual(
            response.context['my_following'].count(),
            1
        )

        self.client.force_login(self.author)

        response = self.client.get(
            reverse('profile')
        )

        self.assertEqual(
            response.context['my_followers'].count(),
            1
        )

    def test_inactive_author(self):

        User.objects.filter(
            pk=self.author.pk
        ).update(
            is_active=False
        )

        response = self.client.get(self.author_url)

        self.assertEqual(response.status_code, 404)

        self.client.force_login(self.reader)

        response = self.client.post(
            self.follow_url,
            {'action': 'add'}
        )

        self.assertEqual(response.status_code, 404)