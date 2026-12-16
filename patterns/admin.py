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

@admin.register(EmailVerification)
class EmailVerificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'code', 'created_at', 'is_used')
    list_filter = ('is_used', 'created_at')

from django.utils.html import format_html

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
        'is_public',
        'likes_count',
        'views_count',
        'created_at'
    )

    list_filter = (
        'technique',
        'is_public',
        'created_at'
    )

    search_fields = (
        'title',
        'description',
        'author__username'
    )

    readonly_fields = (
        'likes_count',
        'views_count',
        'created_at',
        'updated_at'
    )

    fieldsets = (
        (None, {
            'fields': (
                'title',
                'description',
                'technique',
                'author',
                'is_public'
            )
        }),

        ('Сетка', {
            'fields': (
                'grid_width',
                'grid_height',
                'grid_data',
                'preview_image'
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

    def save_model(self, request, obj, form, change):

        if change:

            obj.save(update_fields=[
                *form.changed_data,
                'updated_at'
            ])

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
    list_display = ('user', 'location', 'website')
    search_fields = ('user__username', 'bio')
