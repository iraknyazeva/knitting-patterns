from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Pattern, Like, Favorite, Comment, Follow
from django.db import IntegrityError, transaction

import io

from tempfile import TemporaryDirectory
from urllib.parse import unquote

from PIL import Image

from django.core.files.base import ContentFile
from django.test import override_settings

from datetime import timedelta
from unittest.mock import patch
from django.utils import timezone
from .models import EmailVerification, Profile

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
        
class GalleryTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.author = User.objects.create_user(
            username='gallery_author',
            password='testpassword123'
        )

        cls.other_author = User.objects.create_user(
            username='gallery_other',
            password='testpassword123'
        )

        cls.private_author = User.objects.create_user(
            username='private_only_author',
            password='testpassword123'
        )

        cls.pattern_a = Pattern.objects.create(
            title='Ажурные листья',
            author=cls.author,
            technique='knitting',
            product_type='scarf',
            is_public=True,
            likes_count=8,
            views_count=11
        )

        cls.pattern_b = Pattern.objects.create(
            title='Ажурный шарф',
            author=cls.other_author,
            technique='crochet',
            product_type='scarf',
            is_public=True,
            likes_count=15,
            views_count=12
        )

        cls.pattern_c = Pattern.objects.create(
            title='Рельефные ромбы',
            author=cls.author,
            technique='knitting',
            product_type='sweater',
            is_public=True,
            likes_count=3,
            views_count=32
        )

        cls.private_pattern = Pattern.objects.create(
            title='Секретная ажурная схема',
            author=cls.private_author,
            technique='knitting',
            is_public=False
        )

    def test_gallery_shows_only_public_patterns(self):

        response = self.client.get(reverse('pattern_list'))

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context['page_obj'].paginator.count,
            3
        )

        self.assertNotContains(
            response,
            self.private_pattern.title
        )

        author_ids = [
            author['pk']
            for author in response.context['authors']
        ]

        self.assertNotIn(
            self.private_author.pk,
            author_ids
        )

    def test_case_insensitive_cyrillic_search(self):

        for query in ['ажур', 'АЖУР', 'АжУр']:

            response = self.client.get(
                reverse('pattern_list'),
                {'q': query}
            )

            result_ids = {
                pattern.pk
                for pattern in response.context['page_obj']
            }

            self.assertEqual(
                result_ids,
                {
                    self.pattern_a.pk,
                    self.pattern_b.pk
                }
            )

    def test_combined_filters(self):

        response = self.client.get(
            reverse('pattern_list'),
            {
                'q': 'АЖУР',
                'technique': 'crochet',
                'product_type': 'scarf',
                'author': self.other_author.pk
            }
        )

        result_ids = [
            pattern.pk
            for pattern in response.context['page_obj']
        ]

        self.assertEqual(
            result_ids,
            [self.pattern_b.pk]
        )

    def test_sorting(self):

        expected = {

            'new': [
                self.pattern_c.pk,
                self.pattern_b.pk,
                self.pattern_a.pk
            ],

            'old': [
                self.pattern_a.pk,
                self.pattern_b.pk,
                self.pattern_c.pk
            ],

            'likes': [
                self.pattern_b.pk,
                self.pattern_a.pk,
                self.pattern_c.pk
            ],

            'views': [
                self.pattern_c.pk,
                self.pattern_b.pk,
                self.pattern_a.pk
            ],
        }

        for sort, expected_ids in expected.items():

            response = self.client.get(
                reverse('pattern_list'),
                {'sort': sort}
            )

            result_ids = [
                pattern.pk
                for pattern in response.context['page_obj']
            ]

            self.assertEqual(result_ids, expected_ids)

    def test_invalid_filters(self):

        response = self.client.get(
            reverse('pattern_list'),
            {
                'technique': 'both',
                'product_type': 'invalid',
                'author': 'invalid',
                'sort': 'invalid'
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context['sort'],
            'new'
        )

        self.assertEqual(
            response.context['page_obj'].paginator.count,
            3
        )

    def test_pagination_with_filters(self):

        for number in range(12):

            Pattern.objects.create(
                title=f'Ажурный узор {number}',
                author=self.author,
                technique='knitting',
                is_public=True
            )

        response = self.client.get(
            reverse('pattern_list'),
            {
                'q': 'АЖУР',
                'technique': 'knitting',
                'sort': 'old',
                'page': 2
            }
        )

        page_obj = response.context['page_obj']

        self.assertEqual(page_obj.number, 2)

        self.assertEqual(page_obj.paginator.count, 13)

        self.assertEqual(len(page_obj), 1)

        self.assertContains(
            response,
            'technique=knitting'
        )

        self.assertContains(
            response,
            'sort=old'
        )

    def test_empty_search_results(self):

        response = self.client.get(
            reverse('pattern_list'),
            {'q': 'Несуществующая схема'}
        )

        self.assertEqual(
            response.context['page_obj'].paginator.count,
            0
        )

        self.assertContains(
            response,
            'Схемы не найдены'
        )
        
class PatternDownloadTests(TestCase):

    def setUp(self):

        self.media_directory = TemporaryDirectory()

        self.addCleanup(
            self.media_directory.cleanup
        )

        self.media_settings = override_settings(
            MEDIA_ROOT=self.media_directory.name
        )

        self.media_settings.enable()

        self.addCleanup(
            self.media_settings.disable
        )

        self.author = User.objects.create_user(
            username='download_author',
            password='testpassword123'
        )

        self.reader = User.objects.create_user(
            username='download_reader',
            password='testpassword123'
        )

        self.public_pattern = Pattern.objects.create(
            title='Ажурные листья',
            author=self.author,
            is_public=True
        )

        self.private_pattern = Pattern.objects.create(
            title='Приватная схема',
            author=self.author,
            is_public=False
        )

        # Создаём временное PNG для тестов

        buffer = io.BytesIO()

        Image.new(
            'RGB',
            (20, 20),
            '#ffffff'
        ).save(
            buffer,
            format='PNG'
        )

        self.png_data = buffer.getvalue()

        self.public_pattern.preview_image.save(
            'public.png',
            ContentFile(self.png_data),
            save=True
        )

        self.private_pattern.preview_image.save(
            'private.png',
            ContentFile(self.png_data),
            save=True
        )

        self.public_url = reverse(
            'pattern_download',
            args=[self.public_pattern.pk]
        )

        self.private_url = reverse(
            'pattern_download',
            args=[self.private_pattern.pk]
        )

    def test_authenticated_user_downloads_public(self):

        self.client.force_login(self.reader)

        response = self.client.get(
            self.public_url
        )

        self.addCleanup(response.close)

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response['Content-Type'],
            'image/png'
        )

        self.assertIn(
            'attachment',
            response['Content-Disposition']
        )

        self.assertIn(
            f'ажурные-листья-{self.public_pattern.pk}.png',
            unquote(response['Content-Disposition'])
        )

        self.assertEqual(
            b''.join(response.streaming_content),
            self.png_data
        )

    def test_guest_cannot_download(self):

        response = self.client.get(
            self.public_url
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            response.url.startswith(reverse('login'))
        )

        # При этом просмотр публичного превью доступен

        preview_response = self.client.get(
            reverse(
                'pattern_preview',
                args=[self.public_pattern.pk]
            )
        )

        self.addCleanup(preview_response.close)

        self.assertEqual(
            preview_response.status_code,
            200
        )

    def test_other_user_cannot_download_private(self):

        self.client.force_login(self.reader)

        response = self.client.get(
            self.private_url
        )

        self.assertEqual(response.status_code, 404)

    def test_owner_can_download_private(self):

        self.client.force_login(self.author)

        response = self.client.get(
            self.private_url
        )

        self.addCleanup(response.close)

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            b''.join(response.streaming_content),
            self.png_data
        )

    def test_missing_preview(self):

        pattern = Pattern.objects.create(
            title='Схема без изображения',
            author=self.author,
            is_public=True
        )

        self.client.force_login(self.reader)

        response = self.client.get(
            reverse(
                'pattern_download',
                args=[pattern.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_missing_image_file(self):

        self.public_pattern.preview_image.storage.delete(
            self.public_pattern.preview_image.name
        )

        self.client.force_login(self.reader)

        response = self.client.get(
            self.public_url
        )

        self.assertEqual(response.status_code, 404)

    def test_download_rejects_post(self):

        self.client.force_login(self.reader)

        response = self.client.post(
            self.public_url
        )

        self.assertEqual(response.status_code, 405)
        
class AccountTests(TestCase):

    def setUp(self):

        mail_patcher = patch(
            'patterns.views.send_mail',
            return_value=1
        )

        self.mail_mock = mail_patcher.start()

        self.addCleanup(
            mail_patcher.stop
        )

        self.register_url = reverse('register')
        self.login_url = reverse('login')
        self.confirm_url = reverse('confirm_email')
        self.resend_url = reverse('resend_email_code')

        self.data = {
            'username': 'test_reader',
            'email': 'reader@example.com',
            'password1': 'Maple!Rope73-Sea',
            'password2': 'Maple!Rope73-Sea',
        }

    def create_pending_user(self):

        response = self.client.post(
            self.register_url,
            self.data
        )

        self.assertRedirects(
            response,
            self.confirm_url
        )

        return User.objects.get(
            username=self.data['username']
        )

    def test_required_registration_fields(self):

        response = self.client.post(
            self.register_url,
            {}
        )

        self.assertEqual(
            response.status_code,
            200
        )

        errors = response.context['form'].errors

        for field in self.data:

            self.assertIn(field, errors)

    def test_duplicate_username_and_email(self):

        User.objects.create_user(
            username='TEST_READER',
            email='READER@example.com',
            password='Another!Password73'
        )

        response = self.client.post(
            self.register_url,
            self.data
        )

        errors = response.context['form'].errors

        self.assertIn(
            'Пользователь с таким именем уже существует.',
            errors['username']
        )

        self.assertIn(
            'Такая электронная почта уже зарегистрирована.',
            errors['email']
        )

    def test_password_mismatch(self):

        data = {
            **self.data,
            'password2': 'Different!Password73'
        }

        response = self.client.post(
            self.register_url,
            data
        )

        self.assertIn(
            'Пароли не совпадают.',
            response.context['form'].errors['password2']
        )

    def test_weak_password(self):

        data = {
            **self.data,
            'password1': '123456',
            'password2': '123456'
        }

        response = self.client.post(
            self.register_url,
            data
        )

        self.assertIn(
            'password2',
            response.context['form'].errors
        )

        self.assertFalse(
            User.objects.filter(
                username=self.data['username']
            ).exists()
        )

    def test_invalid_email(self):

        response = self.client.post(
            self.register_url,
            {
                **self.data,
                'email': 'incorrect-email'
            }
        )

        self.assertIn(
            'Введите корректный Email.',
            response.context['form'].errors['email']
        )

    def test_registration_creates_pending_user(self):

        user = self.create_pending_user()

        self.assertFalse(user.is_active)

        self.assertTrue(
            user.profile.pending_email_confirmation
        )

        self.assertTrue(
            EmailVerification.objects.filter(
                user=user
            ).exists()
        )

        self.mail_mock.assert_called_once()

    def test_confirmation_activates_user(self):

        user = self.create_pending_user()

        verification = EmailVerification.objects.get(
            user=user
        )

        response = self.client.post(
            self.confirm_url,
            {'code': verification.code}
        )

        self.assertRedirects(
            response,
            reverse('home')
        )

        user.refresh_from_db()

        verification.refresh_from_db()

        self.assertTrue(user.is_active)

        self.assertTrue(verification.is_used)

        self.assertFalse(
            Profile.objects.get(
                user=user
            ).pending_email_confirmation
        )

        self.assertEqual(
            self.client.session['_auth_user_id'],
            str(user.pk)
        )

    def test_expired_code_and_resend(self):

        user = self.create_pending_user()

        old_verification = EmailVerification.objects.get(
            user=user
        )

        EmailVerification.objects.filter(
            pk=old_verification.pk
        ).update(
            created_at=(
                timezone.now()
                - timedelta(minutes=16)
            )
        )

        response = self.client.post(
            self.confirm_url,
            {'code': old_verification.code}
        )

        self.assertContains(
            response,
            'Срок действия кода истёк.'
        )

        response = self.client.post(
            self.resend_url
        )

        self.assertRedirects(
            response,
            self.confirm_url
        )

        new_verification = (
            EmailVerification.objects
            .filter(user=user)
            .latest('pk')
        )

        self.assertNotEqual(
            old_verification.code,
            new_verification.code
        )

        response = self.client.post(
            self.confirm_url,
            {'code': old_verification.code}
        )

        self.assertContains(
            response,
            'Неверный код.'
        )

        response = self.client.post(
            self.confirm_url,
            {'code': new_verification.code}
        )

        self.assertRedirects(
            response,
            reverse('home')
        )

    def test_resend_interval(self):

        user = self.create_pending_user()

        response = self.client.post(
            self.resend_url
        )

        self.assertRedirects(
            response,
            self.confirm_url
        )

        self.assertEqual(
            EmailVerification.objects.filter(
                user=user
            ).count(),
            1
        )

    def test_hourly_resend_limit(self):

        user = self.create_pending_user()

        for number in range(4):

            EmailVerification.objects.create(
                user=user,
                code=f'{number:06d}'
            )

        EmailVerification.objects.filter(
            user=user
        ).update(
            created_at=(
                timezone.now()
                - timedelta(minutes=2)
            )
        )

        self.client.post(
            self.resend_url
        )

        self.assertEqual(
            EmailVerification.objects.filter(
                user=user
            ).count(),
            5
        )

    def test_confirmation_attempt_limit(self):

        user = self.create_pending_user()

        verification = EmailVerification.objects.get(
            user=user
        )

        wrong_code = (
            '000000'
            if verification.code != '000000'
            else '111111'
        )

        for _ in range(5):

            self.client.post(
                self.confirm_url,
                {'code': wrong_code}
            )

        verification.refresh_from_db()

        self.assertEqual(
            verification.attempts,
            5
        )

        response = self.client.post(
            self.confirm_url,
            {'code': verification.code}
        )

        self.assertContains(
            response,
            'Количество попыток исчерпано.'
        )

        user.refresh_from_db()

        self.assertFalse(user.is_active)

    def test_resume_registration_through_login(self):

        self.create_pending_user()

        self.client.logout()

        response = self.client.post(
            self.login_url,
            {
                'username': self.data['username'],
                'password': self.data['password1'],
            }
        )

        self.assertRedirects(
            response,
            self.confirm_url
        )

        self.assertNotIn(
            '_auth_user_id',
            self.client.session
        )

    def test_blocked_account_cannot_confirm_email(self):

        user = self.create_pending_user()

        verification = EmailVerification.objects.get(
            user=user
        )

        Profile.objects.filter(
            user=user
        ).update(
            pending_email_confirmation=False
        )

        response = self.client.post(
            self.confirm_url,
            {'code': verification.code}
        )

        self.assertRedirects(
            response,
            self.login_url
        )

        response = self.client.post(
            self.login_url,
            {
                'username': self.data['username'],
                'password': self.data['password1'],
            }
        )

        self.assertEqual(
            response.status_code,
            200
        )

        user.refresh_from_db()

        self.assertFalse(user.is_active)

    def test_mail_error_does_not_create_account(self):

        self.mail_mock.side_effect = RuntimeError(
            'Test mail error'
        )

        response = self.client.post(
            self.register_url,
            self.data
        )

        self.assertContains(
            response,
            'Не удалось отправить код подтверждения.'
        )

        self.assertFalse(
            User.objects.filter(
                username=self.data['username']
            ).exists()
        )

    def test_login_preserves_next_url(self):

        User.objects.create_user(
            username=self.data['username'],
            email=self.data['email'],
            password=self.data['password1']
        )

        response = self.client.post(
            self.login_url,
            {
                'username': self.data['username'],
                'password': self.data['password1'],
                'next': reverse('profile')
            }
        )

        self.assertRedirects(
            response,
            reverse('profile')
        )

    def test_admin_private_preview_permissions(self):

        author = User.objects.create_user(
            username='preview_author',
            password='Author!Password73'
        )

        staff = User.objects.create_user(
            username='preview_staff',
            password='Staff!Password73',
            is_staff=True
        )

        administrator = User.objects.create_superuser(
            username='preview_admin',
            email='admin@example.com',
            password='Admin!Password73'
        )

        with TemporaryDirectory() as directory:

            with override_settings(MEDIA_ROOT=directory):

                pattern = Pattern.objects.create(
                    title='Приватная схема',
                    author=author,
                    is_public=False
                )

                buffer = io.BytesIO()

                Image.new(
                    'RGB',
                    (20, 20),
                    '#ffffff'
                ).save(
                    buffer,
                    format='PNG'
                )

                pattern.preview_image.save(
                    'admin_preview.png',
                    ContentFile(buffer.getvalue()),
                    save=True
                )

                url = reverse(
                    'admin:patterns_pattern_admin_preview',
                    args=[pattern.pk]
                )

                self.client.force_login(author)

                response = self.client.get(url)

                self.assertEqual(
                    response.status_code,
                    302
                )

                self.client.force_login(staff)

                response = self.client.get(url)

                self.assertEqual(
                    response.status_code,
                    403
                )

                self.client.force_login(administrator)

                response = self.client.get(url)

                try:

                    self.assertEqual(
                        response.status_code,
                        200
                    )

                    self.assertEqual(
                        response['Content-Type'],
                        'image/png'
                    )

                    self.assertEqual(
                        b''.join(response.streaming_content),
                        buffer.getvalue()
                    )

                finally:

                    response.close()