from django.contrib import admin
from .models import (
    Symbol,
    Pattern,
    Like,
    Favorite,
    Comment,
    Follow,
    Profile,
    EmailVerification
)

from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.db import transaction
from django.http import FileResponse, Http404
from django.core.exceptions import PermissionDenied
from django.urls import path, reverse
from django.utils.html import format_html

admin.site.site_header = 'Knitting Patterns — администрирование'

admin.site.site_title = 'Knitting Patterns'

admin.site.index_title = 'Управление сайтом'

@admin.register(EmailVerification)
class EmailVerificationAdmin(admin.ModelAdmin):

    list_display = (
        'user',
        'creation_date',
        'confirmation_status',
        'attempts'
    )

    list_filter = (
        'is_used',
        'created_at'
    )

    search_fields = (
        'user__username',
        'user__email'
    )

    readonly_fields = (
        'user',
        'created_at',
        'is_used',
        'attempts'
    )

    fields = readonly_fields

    @admin.display(
        description='Дата отправки',
        ordering='created_at'
    )
    def creation_date(self, obj):

        return obj.created_at

    @admin.display(description='Статус', boolean=True)
    def confirmation_status(self, obj):

        return obj.is_used

    def has_add_permission(self, request):

        return False

    def has_change_permission(self, request, obj=None):

        return False

    def has_delete_permission(self, request, obj=None):

        return False

@admin.register(Symbol)
class SymbolAdmin(admin.ModelAdmin):
    list_display = ('icon_preview', 'name', 'code', 'technique', 'is_active', 'order')
    list_editable = ('is_active', 'order')
    list_filter = ('technique', 'is_active')
    search_fields = ('name', 'code')
    fields = ('name', 'code', 'icon', 'description', 'technique', 'is_active', 'order')

    def icon_preview(self, obj):
        if obj.icon:
            return format_html('<img src="{}" style="height:32px;width:32px;object-fit:contain;" />', obj.icon.url)
        return "—"
    icon_preview.short_description = 'Иконка'

@admin.register(Pattern)
class PatternAdmin(admin.ModelAdmin):

    list_display = (
        'title',
        'author',
        'technique',
        'product_type',
        'is_public',
        'likes_count',
        'views_count',
        'created_at'
    )

    list_filter = (
        'technique',
        'product_type',
        'is_public',
        'created_at'
    )

    search_fields = (
        'title',
        'description',
        'author__username'
    )

    readonly_fields = (
        'author',
        'technique',
        'grid_width',
        'grid_height',
        'grid_data',
        'preview_link',
        'likes_count',
        'views_count',
        'created_at',
        'updated_at'
    )

    fieldsets = (

        ('Основная информация', {
            'fields': (
                'title',
                'description',
                'technique',
                'product_type',
                'author',
                'is_public'
            )
        }),

        ('Сетка и изображение', {
            'fields': (
                'grid_width',
                'grid_height',
                'preview_link',
            )
        }),

        ('Данные сетки', {
            'fields': (
                'grid_data',
            ),
            'classes': (
                'collapse',
            )
        }),

        ('Статистика', {
            'fields': (
                'likes_count',
                'views_count',
                'created_at',
                'updated_at'
            )
        }),

    )

    def has_add_permission(self, request):

        return False

    def get_urls(self):

        custom_urls = [

            path(
                '<int:object_id>/preview/',
                self.admin_site.admin_view(
                    self.preview_view
                ),
                name='patterns_pattern_admin_preview'
            ),

        ]

        return custom_urls + super().get_urls()

    @admin.display(description='Изображение схемы')
    def preview_link(self, obj):

        if not obj.preview_image:

            return 'Изображение ещё не создано.'

        url = reverse(
            'admin:patterns_pattern_admin_preview',
            args=[obj.pk]
        )

        return format_html(
            '<a href="{}" target="_blank" '
            'rel="noopener">Открыть PNG</a>',
            url
        )

    def preview_view(self, request, object_id):

        pattern = self.get_object(
            request,
            str(object_id)
        )

        if pattern is None:

            raise Http404()

        if not self.has_view_or_change_permission(
            request,
            pattern
        ):

            raise PermissionDenied()

        if not pattern.preview_image:

            raise Http404(
                'Изображение схемы не найдено.'
            )

        try:

            image_file = pattern.preview_image.open('rb')

        except FileNotFoundError:

            raise Http404(
                'Изображение схемы не найдено.'
            )

        return FileResponse(
            image_file,
            content_type='image/png'
        )

    def save_model(self, request, obj, form, change):

        if change:

            obj.save(
                update_fields=[
                    *form.changed_data,
                    'updated_at'
                ]
            )

        else:

            super().save_model(
                request,
                obj,
                form,
                change
            )


@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):

    list_display = (
        'user',
        'pattern',
        'created_at'
    )

    list_filter = ('created_at',)

    search_fields = (
        'user__username',
        'pattern__title'
    )

    readonly_fields = (
        'user',
        'pattern'
    )

    def has_add_permission(self, request):
        return False


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):

    list_display = (
        'user',
        'pattern',
        'created_at'
    )

    list_filter = ('created_at',)

    search_fields = (
        'user__username',
        'pattern__title'
    )

    readonly_fields = (
        'user',
        'pattern'
    )

    def has_add_permission(self, request):
        return False


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):

    list_display = (
        'user',
        'pattern',
        'short_text',
        'created_at',
        'edited_at'
    )

    list_filter = (
        'created_at',
        'pattern__is_public'
    )

    search_fields = (
        'user__username',
        'pattern__title',
        'text'
    )

    readonly_fields = (
        'user',
        'pattern',
        'text',
        'created_at',
        'edited_at'
    )

    @admin.display(description='Комментарий')
    def short_text(self, obj):

        if len(obj.text) > 80:
            return obj.text[:80] + '...'

        return obj.text

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):

    list_display = (
        'follower',
        'following',
        'created_at'
    )

    list_filter = (
        'created_at',
    )

    search_fields = (
        'follower__username',
        'following__username'
    )

    readonly_fields = (
        'follower',
        'following',
        'created_at'
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):

    list_display = (
        'user',
        'location',
        'website',
        'pending_email_confirmation'
    )

    list_filter = (
        'pending_email_confirmation',
    )

    search_fields = (
        'user__username',
        'bio'
    )

    readonly_fields = (
        'pending_email_confirmation',
    )

admin.site.unregister(User)


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    list_display = (
        'username',
        'email',
        'account_status',
        'is_staff',
        'date_joined'
    )

    list_filter = (
        'is_active',
        'is_staff',
        'is_superuser',
        'profile__pending_email_confirmation'
    )

    search_fields = (
        'username',
        'email'
    )

    ordering = (
        '-date_joined',
    )

    actions = [
        'block_accounts',
        'activate_accounts'
    ]

    def get_queryset(self, request):

        return (
            super()
            .get_queryset(request)
            .select_related('profile')
        )

    @admin.display(description='Статус аккаунта')
    def account_status(self, obj):

        if obj.is_active:
            return 'Активен'

        profile = getattr(obj, 'profile', None)

        if profile and profile.pending_email_confirmation:
            return 'Ожидает подтверждения'

        return 'Заблокирован'

    def save_model(self, request, obj, form, change):

        super().save_model(
            request, obj, form, change
        )

        if change and 'is_active' in form.changed_data:

            Profile.objects.filter(
                user=obj
            ).update(
                pending_email_confirmation=False
            )

        if change and 'email' in form.changed_data:

            EmailVerification.objects.filter(
                user=obj,
                is_used=False
            ).delete()

    @admin.action(description='Заблокировать выбранные аккаунты')
    def block_accounts(self, request, queryset):

        user_ids = list(
            queryset
            .exclude(pk=request.user.pk)
            .values_list('pk', flat=True)
        )

        with transaction.atomic():

            updated = User.objects.filter(
                pk__in=user_ids
            ).update(
                is_active=False
            )

            Profile.objects.filter(
                user_id__in=user_ids
            ).update(
                pending_email_confirmation=False
            )

        self.message_user(
            request,
            f'Заблокировано аккаунтов: {updated}.'
        )

    @admin.action(description='Активировать заблокированные аккаунты')
    def activate_accounts(self, request, queryset):

        updated = (
            queryset
            .filter(is_active=False)
            .exclude(
                profile__pending_email_confirmation=True
            )
            .update(is_active=True)
        )

        self.message_user(
            request,
            f'Активировано аккаунтов: {updated}.'
        )