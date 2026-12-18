from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator

class Symbol(models.Model):
    name = models.CharField('Название', max_length=100)
    code = models.CharField('Код (для сетки)', max_length=20, unique=True)
    icon = models.ImageField('Иконка', upload_to='symbols/', blank=True, null=True)
    # unicode_char = models.CharField(...)  ← можно удалить эту строку
    description = models.TextField('Описание', blank=True)
    technique = models.CharField(
        'Техника',
        max_length=20,
        choices=[
            ('knitting', 'Спицы'),
            ('crochet', 'Крючок'),
        ],
        default='knitting'
    )
    is_active = models.BooleanField('Активен', default=True)
    order = models.PositiveIntegerField('Порядок в палитре', default=0)

    class Meta:
        verbose_name = 'Символ'
        verbose_name_plural = 'Символы'
        ordering = ['order', 'name']

    def __str__(self):
        return f'{self.name} ({self.code})'

class Pattern(models.Model):
    class ModerationStatus(models.TextChoices):
        DRAFT = 'draft', 'Черновик'
        PENDING = 'pending', 'На модерации'
        APPROVED = 'approved', 'Опубликована'
        REJECTED = 'rejected', 'Отклонена'
    
    TECHNIQUE_CHOICES = [
        ('knitting', 'Спицы'),
        ('crochet', 'Крючок'),
    ]
    

    title = models.CharField('Название', max_length=200)
    description = models.TextField('Описание', blank=True)
    technique = models.CharField('Техника', max_length=20, choices=TECHNIQUE_CHOICES, default='knitting')
    
    PRODUCT_TYPE_CHOICES = [
        ('hat', 'Шапка'),
        ('scarf', 'Шарф'),
        ('sweater', 'Свитер'),
        ('cardigan', 'Кардиган'),
        ('socks', 'Носки'),
        ('mittens', 'Варежки'),
        ('blanket', 'Плед'),
        ('toy', 'Игрушка'),
        ('accessory', 'Аксессуар'),
        ('other', 'Другое'),
    ]

    product_type = models.CharField(
        'Тип изделия',
        max_length=20,
        choices=PRODUCT_TYPE_CHOICES,
        default='other'
    )  
    
    grid_width = models.PositiveIntegerField('Ширина сетки (столбцы)', default=30)
    grid_height = models.PositiveIntegerField('Высота сетки (ряды)', default=40)
    grid_data = models.JSONField('Данные сетки', default=dict, blank=True)
    is_public = models.BooleanField('Публичная', default=True)
    moderation_status = models.CharField('Статус модерации', max_length=10, choices=ModerationStatus.choices, default=ModerationStatus.DRAFT, db_index=True,)
    moderation_reason = models.CharField('Причина отклонения', max_length=500, blank=True, default='',)
    moderation_revision = models.PositiveIntegerField(default=0, editable=False,)
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='patterns', verbose_name='Автор')
    likes_count = models.PositiveIntegerField('Лайков', default=0)
    views_count = models.PositiveIntegerField('Просмотров', default=0)
    average_rating = models.DecimalField('Средняя оценка', max_digits=3, decimal_places=2, default=0.00)
    ratings_count = models.PositiveIntegerField('Количество оценок', default=0)
    preview_image = models.ImageField('Превью / изображение схемы', upload_to='pattern_previews/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Схема'
        verbose_name_plural = 'Схемы'
        ordering = ['-created_at']

    def __str__(self):
        return self.title
    
    @classmethod
    def public_q(cls, prefix=''):
        return models.Q(**{
            f'{prefix}is_public': True,
            f'{prefix}moderation_status': cls.ModerationStatus.APPROVED,
        })

    @property
    def is_published(self):
        return (
            self.is_public
            and self.moderation_status == self.ModerationStatus.APPROVED
        )

    @property
    def publication_label(self):
        if not self.is_public:
            return 'Приватная'

        return self.get_moderation_status_display()

    @property
    def publication_badge(self):
        if not self.is_public:
            return 'private'

        if self.is_published:
            return 'public'

        return self.moderation_status

    def reset_moderation(self):
        if self.is_public and self.preview_image:
            self.moderation_status = self.ModerationStatus.PENDING
        else:
            self.moderation_status = self.ModerationStatus.DRAFT

        self.moderation_reason = ''
        self.moderation_revision += 1

class Like(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='liked_patterns'
    )

    pattern = models.ForeignKey(
        Pattern,
        on_delete=models.CASCADE,
        related_name='likes'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'pattern')
        verbose_name = 'Лайк'
        verbose_name_plural = 'Лайки'

    def __str__(self):
        return f'{self.user.username} → {self.pattern.title}'


class Favorite(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='favorite_patterns'
    )

    pattern = models.ForeignKey(
        Pattern,
        on_delete=models.CASCADE,
        related_name='favorites'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Избранная схема'
        verbose_name_plural = 'Избранные схемы'

        ordering = ['-created_at', '-pk']

        constraints = [
            models.UniqueConstraint(
                fields=['user', 'pattern'],
                name='unique_user_favorite_pattern'
            ),
        ]

    def __str__(self):
        return f'{self.user.username} → {self.pattern.title}'
    
class Comment(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name='Автор'
    )

    pattern = models.ForeignKey(
        Pattern,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name='Схема'
    )

    text = models.TextField(
        'Комментарий',
        max_length=1000
    )
    
    created_at = models.DateTimeField(
        'Дата публикации',
        auto_now_add=True
    )

    edited_at = models.DateTimeField(
        'Дата изменения',
        null=True,
        blank=True
    )

    class Meta:
        verbose_name = 'Комментарий'
        verbose_name_plural = 'Комментарии'
        ordering = ['-created_at', '-pk']

    def __str__(self):
        return f'{self.user.username}: {self.text[:50]}'

class Rating(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ratings')
    pattern = models.ForeignKey(Pattern, on_delete=models.CASCADE, related_name='ratings')
    score = models.PositiveSmallIntegerField('Оценка', validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField('Комментарий к оценке', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'pattern')
        verbose_name = 'Оценка'
        verbose_name_plural = 'Оценки'

    def __str__(self):
        return f'{self.user.username}: {self.score}/5 → {self.pattern.title}'

class Follow(models.Model):

    follower = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='following'
    )

    following = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='followers'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('follower', 'following')

        verbose_name = 'Подписка'
        verbose_name_plural = 'Подписки'

        constraints = [
            models.CheckConstraint(
                condition=~models.Q(
                    follower=models.F('following')
                ),
                name='follow_no_self'
            ),
        ]

    def __str__(self):
        return (
            f'{self.follower.username} подписан на '
            f'{self.following.username}'
        )

class Profile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE
    )

    bio = models.TextField('О себе', blank=True)

    avatar = models.ImageField(
        upload_to='avatars/',
        blank=True,
        null=True
    )

    website = models.URLField('Сайт / соцсети', blank=True)

    location = models.CharField(
        'Город',
        max_length=100,
        blank=True
    )

    def __str__(self):
        return self.user.username