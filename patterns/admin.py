from django.contrib import admin
from .models import Symbol, Pattern, Like, Rating, Follow, Profile

from .models import Symbol, Pattern, Like, Rating, Follow, Profile, EmailVerification

@admin.register(EmailVerification)
class EmailVerificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'code', 'created_at', 'is_used')
    list_filter = ('is_used', 'created_at')

@admin.register(Symbol)
class SymbolAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'unicode_char', 'technique', 'is_active', 'order')
    list_editable = ('is_active', 'order')
    list_filter = ('technique', 'is_active')
    search_fields = ('name', 'code')

@admin.register(Pattern)
class PatternAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'technique', 'is_public', 'likes_count', 'average_rating', 'views_count', 'created_at')
    list_filter = ('technique', 'is_public', 'created_at')
    search_fields = ('title', 'description', 'author__username')
    readonly_fields = ('likes_count', 'average_rating', 'ratings_count', 'views_count', 'created_at', 'updated_at')
    fieldsets = (
        (None, {
            'fields': ('title', 'description', 'technique', 'author', 'is_public')
        }),
        ('Сетка', {
            'fields': ('grid_width', 'grid_height', 'grid_data', 'preview_image')
        }),
        ('Статистика', {
            'fields': ('likes_count', 'average_rating', 'ratings_count', 'views_count', 'created_at', 'updated_at')
        }),
    )

@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):
    list_display = ('user', 'pattern', 'created_at')
    list_filter = ('created_at',)

@admin.register(Rating)
class RatingAdmin(admin.ModelAdmin):
    list_display = ('user', 'pattern', 'score', 'created_at')
    list_filter = ('score', 'created_at')
    search_fields = ('user__username', 'pattern__title')

@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ('follower', 'following', 'created_at')

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'location', 'website')
    search_fields = ('user__username', 'bio')
