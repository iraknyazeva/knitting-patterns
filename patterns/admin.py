from django.contrib import admin
from .models import (
    Symbol,
    Pattern,
    Like,
    Favorite,
    Comment,
    Follow,
    Profile
)

from django import forms
from django.db import transaction

from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.http import FileResponse, Http404
from django.core.exceptions import PermissionDenied
from django.urls import path, reverse
from django.utils.html import format_html

admin.site.site_header = 'Knitting Patterns — администрирование'

admin.site.site_title = 'Knitting Patterns'

admin.site.index_title = 'Управление сайтом'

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

class PatternModerationForm(forms.ModelForm):

    review_revision = forms.IntegerField(
        widget=forms.HiddenInput
    )

    class Meta:
        model = Pattern

        fields = (
            'moderation_status',
            'moderation_reason',
        )

        widgets = {
            'moderation_reason': forms.Textarea(
                attrs={'rows': 3}
            ),
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.initial['review_revision'] = (
            self.instance.moderation_revision
        )

    def clean(self):

        cleaned = super().clean()

        if (
            cleaned.get('review_revision')
            != self.instance.moderation_revision
        ):
            raise forms.ValidationError(
                'Схема изменилась после открытия страницы. '
                'Обновите страницу и проверьте актуальную версию.'
            )

        status = cleaned.get('moderation_status')

        reason = (
            cleaned.get('moderation_reason') or ''
        ).strip()

        statuses = Pattern.ModerationStatus

        if (
            not self.instance.is_public
            and status != statuses.DRAFT
        ):
            self.add_error(
                'moderation_status',
                'Приватную схему нельзя отправлять '
                'на модерацию или публиковать.'
            )

        if status == statuses.APPROVED:

            image = self.instance.preview_image

            if not image or not image.storage.exists(image.name):

                self.add_error(
                    'moderation_status',
                    'Нельзя одобрить схему '
                    'без сохранённого изображения.'
                )

        if status == statuses.REJECTED and not reason:

            self.add_error(
                'moderation_reason',
                'Укажите причину отклонения.'
            )

        if 'moderation_reason' in cleaned:

            cleaned['moderation_reason'] = (
                reason if status == statuses.REJECTED else ''
            )

        return cleaned


@admin.register(Pattern)
class PatternAdmin(admin.ModelAdmin):

    form = PatternModerationForm

    list_display = (
        'title',
        'author',
        'technique',
        'product_type',
        'publication_status',
        'likes_count',
        'views_count',
        'created_at'
    )

    list_filter = (
        'technique',
        'product_type',
        'is_public',
        'moderation_status',
        'created_at'
    )

    search_fields = (
        'title',
        'description',
        'author__username'
    )

    readonly_fields = (
        'title',
        'description',
        'product_type',
        'is_public',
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

        ('Модерация', {
            'fields': (
                'moderation_status',
                'moderation_reason',
                'review_revision',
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

    @admin.display(description='Статус публикации')
    def publication_status(self, obj):

        return obj.publication_label

    def get_queryset(self, request):

        queryset = super().get_queryset(request)

        match = request.resolver_match

        if (
            request.method == 'POST'
            and match
            and match.url_name == 'patterns_pattern_change'
        ):

            queryset = queryset.select_for_update()

        return queryset

    def changeform_view(
        self,
        request,
        object_id=None,
        form_url='',
        extra_context=None
    ):

        if request.method == 'POST':

            with transaction.atomic():

                return super().changeform_view(
                    request,
                    object_id,
                    form_url,
                    extra_context
                )

        return super().changeform_view(
            request,
            object_id,
            form_url,
            extra_context
        )

    def save_model(self, request, obj, form, change):

        if change and form.has_changed():

            obj.moderation_revision += 1

            obj.save(update_fields=[
                'moderation_status',
                'moderation_reason',
                'moderation_revision',
                'updated_at',
            ])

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
        'pattern__is_public',
        'pattern__moderation_status',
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
    list_display = ('user', 'location', 'website')
    search_fields = ('user__username', 'bio')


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
    )

    search_fields = ('username', 'email')
    ordering = ('-date_joined',)

    actions = ['block_accounts', 'activate_accounts']

    @admin.display(description='Статус аккаунта')
    def account_status(self, obj):
        return 'Активен' if obj.is_active else 'Заблокирован'

    @admin.action(description='Заблокировать выбранные аккаунты')
    def block_accounts(self, request, queryset):
        updated = (
            queryset
            .exclude(pk=request.user.pk)
            .update(is_active=False)
        )

        self.message_user(
            request,
            f'Заблокировано аккаунтов: {updated}.'
        )

    @admin.action(description='Активировать заблокированные аккаунты')
    def activate_accounts(self, request, queryset):
        updated = queryset.filter(is_active=False).update(is_active=True)

        self.message_user(
            request,
            f'Активировано аккаунтов: {updated}.'
        )