
from django.urls import path
from . import views

urlpatterns = [
    path('', views.pattern_list, name='home'),
    path('patterns/', views.pattern_list, name='pattern_list'),

    path('patterns/<int:pk>/', views.pattern_detail, name='pattern_detail'),
    path('patterns/<int:pk>/preview/', views.pattern_preview, name='pattern_preview'),

    path('login/', views.CustomLoginView.as_view(), name='login'),
    path('logout/', views.CustomLogoutView.as_view(), name='logout'),
    path('register/', views.register, name='register'),
    path('confirm-email/', views.confirm_email, name='confirm_email'),
    path('confirm-email/resend/', views.resend_email_code, name='resend_email_code'),

    path('patterns/create/', views.pattern_create, name='pattern_create'),
    path('patterns/<int:pk>/editor/', views.pattern_editor, name='pattern_editor'),

    path('patterns/<int:pk>/edit/', views.pattern_edit, name='pattern_edit'),
    path('patterns/<int:pk>/delete/', views.pattern_delete, name='pattern_delete'),

    path('profile/', views.profile, name='profile'),
    
    path('patterns/<int:pk>/like/', views.pattern_like, name='pattern_like'),

    path('patterns/<int:pk>/favorite/', views.pattern_favorite, name='pattern_favorite'),
    
    path('patterns/<int:pk>/comments/create/', views.comment_create, name='comment_create'),

    path('comments/<int:comment_id>/edit/', views.comment_edit, name='comment_edit'),
    path('comments/<int:comment_id>/delete/', views.comment_delete, name='comment_delete'),
    
    path('authors/<int:author_id>/', views.author_profile, name='author_profile'),
    path('authors/<int:author_id>/follow/', views.author_follow, name='author_follow'),
    
    path('patterns/<int:pk>/download/', views.pattern_download, name='pattern_download'),
]
