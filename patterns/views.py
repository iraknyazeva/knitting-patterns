from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib import messages
from django.urls import reverse, reverse_lazy
from django.core.mail import send_mail
from django.conf import settings
from .forms import RegisterForm, ConfirmEmailForm
from .models import EmailVerification

from django.shortcuts import get_object_or_404
from django.core.paginator import Paginator
from .models import Pattern

from django.contrib.auth.decorators import login_required

from .forms import ProfileForm
from .models import Profile, Symbol
from django.db.models import Sum, Q, F, Func, CharField

from .forms import PatternForm
from .forms import PatternCreateForm

from django.http import JsonResponse, FileResponse, Http404, HttpResponseBadRequest
from PIL import Image, ImageDraw, ImageFont
import io
from django.core.files.base import ContentFile
import json
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache

import logging
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import transaction, connections

from .models import Like, Favorite, Comment, Follow
from django.views.decorators.http import require_POST
from django.contrib.auth.models import User

from .forms import CommentForm
from django.utils import timezone
from django.utils.text import slugify

from datetime import timedelta
from hmac import compare_digest
from django.db import IntegrityError
from .forms import LoginForm

from .editor import (
    get_symbols,
    validate_grid_data,
    build_preview,
)

@login_required
@require_http_methods(['GET', 'POST'])
def pattern_delete(request, pk):
    pattern = get_object_or_404(
        Pattern,
        pk=pk,
        author=request.user
    )

    if request.method == 'POST':
        pattern.delete()

        messages.success(
            request,
            'Схема успешно удалена.'
        )

        return redirect('profile')

    return render(
        request,
        'patterns/pattern_confirm_delete.html',
        {'pattern': pattern}
    )
    
def generate_preview(pattern):
    cell_size = 40
    max_side = 1600

    # уменьшаем ячейку для очень больших схем
    if pattern.grid_width * cell_size > max_side or pattern.grid_height * cell_size > max_side:
        cell_size = max(10, int(max_side / max(pattern.grid_width, pattern.grid_height)))

    w = pattern.grid_width * cell_size
    h = pattern.grid_height * cell_size

    img = Image.new('RGB', (w, h), '#ffffff')
    draw = ImageDraw.Draw(img)

    # рисуем полную сетку
    for i in range(pattern.grid_height + 1):
        y = i * cell_size
        draw.line([(0, y), (w, y)], fill='#cccccc', width=1)
    for i in range(pattern.grid_width + 1):
        x = i * cell_size
        draw.line([(x, 0), (x, h)], fill='#cccccc', width=1)

    # данные ячеек
    raw = pattern.grid_data or {}
    cells = raw.get('cells', {}) if isinstance(raw, dict) else {}

    # карта символов с иконками
    symbol_map = {
        s.code: s for s in Symbol.objects.filter(is_active=True) if s.icon
    }

    for key, code in cells.items():
        if not code:
            continue
        try:
            r, c = map(int, str(key).split('-'))
            if not (0 <= r < pattern.grid_height and 0 <= c < pattern.grid_width):
                continue

            x = c * cell_size
            y = r * cell_size

            symbol = symbol_map.get(code)
            if symbol and symbol.icon:
                icon = Image.open(symbol.icon.path).convert('RGBA')
                icon = icon.resize((cell_size - 6, cell_size - 6), Image.Resampling.LANCZOS)
                img.paste(icon, (x + 3, y + 3), icon)
        except Exception:
            continue

    buffer = io.BytesIO()
    img.save(buffer, format='PNG', optimize=True)
    buffer.seek(0)
    pattern.preview_image.save(
        f'preview_{pattern.pk}.png',
        ContentFile(buffer.getvalue()),
        save=True
    )

def home(request):
    return render(request, 'patterns/home.html')

MAX_CODE_ATTEMPTS = 5
RESEND_INTERVAL = 60
MAX_EMAILS_PER_HOUR = 5


class VerificationMailError(Exception):
    pass


def pending_email_user(request, lock=False):

    user_id = request.session.get(
        'verification_user_id'
    )

    if not user_id:
        return None

    users = User.objects.filter(
        pk=user_id,
        is_active=False,
        profile__pending_email_confirmation=True
    )

    if lock:
        users = users.select_for_update()

    return users.first()


def issue_email_code(user):

    now = timezone.now()

    verifications = EmailVerification.objects.filter(
        user=user
    )

    if verifications.filter(
        created_at__gt=(
            now - timedelta(seconds=RESEND_INTERVAL)
        )
    ).exists():

        return (
            'Повторно отправить код можно '
            'через 60 секунд после последней отправки.'
        )

    recent_verifications = verifications.filter(
        created_at__gt=now - timedelta(hours=1)
    )

    if recent_verifications.count() >= MAX_EMAILS_PER_HOUR:

        return (
            'Превышено количество отправок кода. '
            'Попробуйте позже.'
        )

    previous_codes = set(
        recent_verifications.values_list(
            'code',
            flat=True
        )
    )

    code = EmailVerification.generate_code()

    while code in previous_codes:

        code = EmailVerification.generate_code()

    EmailVerification.objects.create(
        user=user,
        code=code
    )

    try:

        sent = send_mail(
            subject='Код подтверждения — Knitting Patterns',
            message=(
                f'Ваш код подтверждения: {code}\n\n'
                'Код действителен 15 минут.'
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False
        )

    except Exception as exc:

        raise VerificationMailError() from exc

    if sent != 1:

        raise VerificationMailError()

    return None


class CustomLoginView(LoginView):

    template_name = 'patterns/accounts/login.html'

    authentication_form = LoginForm

    redirect_authenticated_user = True

    def form_invalid(self, form):

        username = form.cleaned_data.get('username')
        password = form.cleaned_data.get('password')

        if username and password:

            pending_user = User.objects.filter(
                username=username,
                is_active=False,
                profile__pending_email_confirmation=True
            ).first()

            if (
                pending_user is not None
                and pending_user.check_password(password)
            ):

                self.request.session.cycle_key()

                self.request.session[
                    'verification_user_id'
                ] = pending_user.pk

                messages.warning(
                    self.request,
                    'Сначала подтвердите электронную почту.'
                )

                return redirect('confirm_email')

        return super().form_invalid(form)


class CustomLogoutView(LogoutView):

    next_page = reverse_lazy('home')

    http_method_names = ['post', 'options']


@never_cache
@require_http_methods(['GET', 'HEAD', 'POST'])
def register(request):

    if request.user.is_authenticated:

        return redirect('home')

    if request.method == 'POST':

        form = RegisterForm(request.POST)

        if form.is_valid():

            try:

                with transaction.atomic():

                    user = form.save(commit=False)

                    user.is_active = False

                    user.save()

                    profile, _ = Profile.objects.get_or_create(
                        user=user
                    )

                    profile.pending_email_confirmation = True

                    profile.save(
                        update_fields=[
                            'pending_email_confirmation'
                        ]
                    )

                    issue_email_code(user)

            except VerificationMailError:

                form.add_error(
                    None,
                    'Не удалось отправить код подтверждения. '
                    'Попробуйте зарегистрироваться позже.'
                )

            except IntegrityError:

                if User.objects.filter(
                    username__iexact=form.cleaned_data.get(
                        'username', ''
                    )
                ).exists():

                    form.add_error(
                        'username',
                        'Пользователь с таким именем уже существует.'
                    )

                else:

                    form.add_error(
                        None,
                        'Не удалось завершить регистрацию. '
                        'Попробуйте ещё раз.'
                    )

            else:

                request.session.cycle_key()

                request.session[
                    'verification_user_id'
                ] = user.pk

                messages.success(
                    request,
                    'Код отправлен на вашу электронную почту.'
                )

                return redirect('confirm_email')

    else:

        form = RegisterForm()

    return render(
        request,
        'patterns/accounts/register.html',
        {'form': form}
    )


@never_cache
@require_http_methods(['GET', 'HEAD', 'POST'])
def confirm_email(request):

    if request.user.is_authenticated:

        return redirect('home')

    user = pending_email_user(request)

    if user is None:

        request.session.pop(
            'verification_user_id',
            None
        )

        messages.warning(
            request,
            'Войдите в аккаунт, чтобы продолжить подтверждение.'
        )

        return redirect('login')

    form = ConfirmEmailForm(
        request.POST if request.method == 'POST' else None
    )

    if request.method == 'POST' and form.is_valid():

        verified_user = None

        with transaction.atomic():

            user = pending_email_user(
                request,
                lock=True
            )

            if user is None:

                request.session.pop(
                    'verification_user_id',
                    None
                )

                return redirect('login')

            verification = (
                EmailVerification.objects
                .filter(user=user)
                .order_by('-created_at', '-pk')
                .first()
            )

            if (
                verification is None
                or verification.is_used
            ):

                form.add_error(
                    'code',
                    'Запросите новый код подтверждения.'
                )

            elif verification.is_expired():

                form.add_error(
                    'code',
                    'Срок действия кода истёк. '
                    'Запросите новый код.'
                )

            elif verification.attempts >= MAX_CODE_ATTEMPTS:

                form.add_error(
                    'code',
                    'Количество попыток исчерпано. '
                    'Запросите новый код.'
                )

            elif not compare_digest(
                verification.code,
                form.cleaned_data['code']
            ):

                verification.attempts += 1

                verification.save(
                    update_fields=['attempts']
                )

                remaining = (
                    MAX_CODE_ATTEMPTS
                    - verification.attempts
                )

                if remaining > 0:

                    form.add_error(
                        'code',
                        f'Неверный код. '
                        f'Осталось попыток: {remaining}.'
                    )

                else:

                    form.add_error(
                        'code',
                        'Количество попыток исчерпано. '
                        'Запросите новый код.'
                    )

            else:

                verification.is_used = True

                verification.save(
                    update_fields=['is_used']
                )

                user.is_active = True

                user.save(
                    update_fields=['is_active']
                )

                profile = user.profile

                profile.pending_email_confirmation = False

                profile.save(
                    update_fields=[
                        'pending_email_confirmation'
                    ]
                )

                verified_user = user

        if verified_user is not None:

            request.session.pop(
                'verification_user_id',
                None
            )

            login(
                request,
                verified_user,
                backend='django.contrib.auth.backends.ModelBackend'
            )

            messages.success(
                request,
                'Email подтверждён! Добро пожаловать.'
            )

            return redirect('home')

    return render(
        request,
        'patterns/accounts/confirm_email.html',
        {
            'form': form,
            'email': user.email,
        }
    )


@never_cache
@require_POST
def resend_email_code(request):

    if request.user.is_authenticated:

        return redirect('home')

    try:

        with transaction.atomic():

            user = pending_email_user(
                request,
                lock=True
            )

            if user is None:

                request.session.pop(
                    'verification_user_id',
                    None
                )

                messages.warning(
                    request,
                    'Войдите в аккаунт, чтобы продолжить.'
                )

                return redirect('login')

            error = issue_email_code(user)

    except VerificationMailError:

        messages.error(
            request,
            'Не удалось отправить код. Попробуйте позже.'
        )

    else:

        if error:

            messages.warning(request, error)

        else:

            messages.success(
                request,
                'Новый код отправлен на вашу электронную почту.'
            )

    return redirect('confirm_email')

def search_patterns_by_title(patterns, query):

    if not query:
        return patterns

    db_connection = connections[patterns.db]

    if db_connection.vendor == 'sqlite':

        db_connection.ensure_connection()

        db_connection.connection.create_function(
            'knitting_casefold',
            1,
            lambda value: value.casefold() if value is not None else '',
            deterministic=True
        )

        return patterns.alias(
            normalized_title=Func(
                F('title'),
                function='knitting_casefold',
                output_field=CharField()
            )
        ).filter(
            normalized_title__contains=query.casefold()
        )

    return patterns.filter(
        title__icontains=query
    )


@require_http_methods(['GET', 'HEAD'])
def pattern_list(request):

    patterns = (
        Pattern.objects
        .filter(is_public=True)
        .select_related('author')
    )

    # Получаем параметры поиска и фильтрации

    query = request.GET.get('q', '').strip()[:200]

    technique = request.GET.get('technique', '')

    product_type = request.GET.get('product_type', '')

    sort = request.GET.get('sort', 'new')

    # Проверяем допустимые значения фильтров

    if technique not in dict(Pattern.TECHNIQUE_CHOICES):
        technique = ''

    if product_type not in dict(Pattern.PRODUCT_TYPE_CHOICES):
        product_type = ''

    # Авторы, у которых есть публичные схемы

    authors = (
        User.objects
        .filter(patterns__is_public=True)
        .values('pk', 'username')
        .order_by('username', 'pk')
        .distinct()
    )

    selected_author = None

    try:
        author_id = int(request.GET.get('author', ''))

    except ValueError:
        author_id = None

    if (
        author_id is not None
        and 1 <= author_id <= 9223372036854775807
        and authors.filter(pk=author_id).exists()
    ):
        selected_author = author_id

    # Поиск по названию

    patterns = search_patterns_by_title(
        patterns,
        query
    )

    # Фильтрация по технике

    if technique:

        patterns = patterns.filter(
            technique=technique
        )

    # Фильтрация по типу изделия

    if product_type:

        patterns = patterns.filter(
            product_type=product_type
        )

    # Фильтрация по автору

    if selected_author is not None:

        patterns = patterns.filter(
            author_id=selected_author
        )

    # Сортировка

    sorting_options = {

        'new': (
            '-created_at',
            '-pk'
        ),

        'old': (
            'created_at',
            'pk'
        ),

        'likes': (
            '-likes_count',
            '-created_at',
            '-pk'
        ),

        'views': (
            '-views_count',
            '-created_at',
            '-pk'
        ),
    }

    if sort not in sorting_options:
        sort = 'new'

    patterns = patterns.order_by(
        *sorting_options[sort]
    )

    # Пагинация

    paginator = Paginator(patterns, 12)

    page_number = request.GET.get('page')

    page_obj = paginator.get_page(page_number)

    has_filters = bool(
        query
        or technique
        or product_type
        or selected_author is not None
    )

    context = {
        'page_obj': page_obj,

        'query': query,
        'technique': technique,
        'product_type': product_type,
        'selected_author': selected_author,
        'sort': sort,

        'authors': authors,

        'technique_choices': Pattern.TECHNIQUE_CHOICES,
        'product_type_choices': Pattern.PRODUCT_TYPE_CHOICES,

        'has_filters': has_filters,
    }

    return render(
        request,
        'patterns/pattern_list.html',
        context
    )




@require_http_methods(['GET', 'HEAD'])
def pattern_detail(request, pk):

    available_patterns = Pattern.objects.filter(
        is_public=True
    )

    if request.user.is_authenticated:

        available_patterns = Pattern.objects.filter(
            Q(is_public=True) | Q(author=request.user)
        )

    pattern = get_object_or_404(
        available_patterns,
        pk=pk
    )

    Pattern.objects.filter(pk=pattern.pk).update(
        views_count=F('views_count') + 1
    )

    pattern.refresh_from_db(
        fields=['views_count', 'likes_count']
    )

    return render_pattern_detail(request, pattern)


def render_pattern_detail(
    request,
    pattern,
    comment_form=None,
    status=200
):

    is_liked = False
    is_favorite = False
    comments_page = None

    if pattern.is_public:

        comments = Comment.objects.filter(
            pattern=pattern
        ).select_related(
            'user'
        ).order_by(
            '-created_at',
            '-pk'
        )

        paginator = Paginator(comments, 10)

        comments_page = paginator.get_page(
            request.GET.get('comments_page')
        )

        if request.user.is_authenticated:

            is_liked = Like.objects.filter(
                user=request.user,
                pattern=pattern
            ).exists()

            is_favorite = Favorite.objects.filter(
                user=request.user,
                pattern=pattern
            ).exists()

            if comment_form is None:
                comment_form = CommentForm()

    context = {
        'pattern': pattern,
        'is_liked': is_liked,
        'is_favorite': is_favorite,
        'comments_page': comments_page,
        'comment_form': comment_form,
    }

    return render(
        request,
        'patterns/pattern_detail.html',
        context,
        status=status
    )

    

@never_cache
@require_http_methods(['GET', 'HEAD'])
def pattern_preview(request, pk):
    available_patterns = Pattern.objects.filter(
        is_public=True
    )

    if request.user.is_authenticated:
        available_patterns = Pattern.objects.filter(
            Q(is_public=True) | Q(author=request.user)
        )

    pattern = get_object_or_404(
        available_patterns,
        pk=pk
    )

    if not pattern.preview_image:
        raise Http404('Изображение не найдено')

    try:
        image_file = pattern.preview_image.open('rb')
    except FileNotFoundError:
        raise Http404('Изображение не найдено')

    return FileResponse(
        image_file,
        content_type='image/png'
    )


@login_required
def pattern_edit(request, pk):
    pattern = get_object_or_404(Pattern, pk=pk, author=request.user)
    if request.method == 'POST':
        form = PatternForm(request.POST, instance=pattern)
        if form.is_valid():        
            pattern = form.save(commit=False)
            pattern.save(update_fields=[
                'title',
                'description',
                'product_type',
                'is_public',
                'updated_at',
            ])
            
            messages.success(request, 'Схема обновлена.')
            return redirect('pattern_detail', pk=pattern.pk)
    else:
        form = PatternForm(instance=pattern)
    return render(request, 'patterns/pattern_form.html', {'form': form, 'title': 'Редактировать схему', 'pattern': pattern})


@login_required
def profile(request):

    profile_obj, created = Profile.objects.get_or_create(
        user=request.user
    )

    if request.method == 'POST':

        form = ProfileForm(
            request.POST,
            request.FILES,
            instance=profile_obj
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                'Профиль обновлён.'
            )

            return redirect('profile')

    else:
        form = ProfileForm(instance=profile_obj)

    my_patterns = Pattern.objects.filter(
        author=request.user
    ).order_by('-created_at')

    favorite_patterns = Pattern.objects.filter(
        favorites__user=request.user,
        is_public=True
    ).select_related('author').order_by(
        '-favorites__created_at',
        '-pk'
    )
    
    my_following = Follow.objects.filter(
        follower=request.user,
        following__is_active=True
    ).select_related(
        'following',
        'following__profile'
    ).order_by(
        '-created_at',
        '-pk'
    )

    my_followers = Follow.objects.filter(
        following=request.user,
        follower__is_active=True
    ).select_related(
        'follower',
        'follower__profile'
    ).order_by(
        '-created_at',
        '-pk'
    )

    total_likes = my_patterns.aggregate(
        total=Sum('likes_count')
    )['total'] or 0

    total_views = my_patterns.aggregate(
        total=Sum('views_count')
    )['total'] or 0

    context = {
        'form': form,
        'profile': profile_obj,
        'my_patterns': my_patterns,
        'favorite_patterns': favorite_patterns,
        'total_likes': total_likes,
        'total_views': total_views,
        'my_following': my_following,
        'my_followers': my_followers,
        'following_open': request.GET.get('section') == 'following',
    }
        
    return render(
        request,
        'patterns/profile.html',
        context
    )


@login_required
def pattern_create(request):
    if request.method == 'POST':
        form = PatternCreateForm(request.POST)
        if form.is_valid():
            pattern = form.save(commit=False)
            pattern.author = request.user
            pattern.save()
            return redirect('pattern_editor', pk=pattern.pk)
    else:
        form = PatternCreateForm()

    return render(
        request,
        'patterns/pattern_create.html',
        {'form': form}
    )



@login_required
@require_http_methods(['GET', 'POST'])
def pattern_editor(request, pk):

    if request.method == 'POST':
        storage = None
        new_name = None

        try:
            data = json.loads(request.body)

            if not isinstance(data, dict):
                raise ValidationError(
                    'Некорректный формат запроса.'
                )

            with transaction.atomic():

                pattern = get_object_or_404(
                    Pattern.objects.select_for_update(),
                    pk=pk,
                    author=request.user
                )

                grid_data = validate_grid_data(
                    pattern,
                    data.get('grid_data')
                )

                preview = build_preview(
                    pattern,
                    grid_data
                )

                old_name = pattern.preview_image.name
                storage = pattern.preview_image.storage

                pattern.grid_data = grid_data

                pattern.preview_image.save(
                    f'preview_{pattern.pk}_{uuid4().hex}.png',
                    preview,
                    save=False
                )

                new_name = pattern.preview_image.name

                pattern.save(update_fields=[
                    'grid_data',
                    'preview_image',
                    'updated_at',
                ])

                if old_name and old_name != new_name:
                    transaction.on_commit(
                        lambda: storage.delete(old_name),
                        robust=True
                    )

            return JsonResponse({'status': 'ok'})

        except Http404:
            raise

        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({
                'status': 'error',
                'message': 'Некорректный формат JSON.',
            }, status=400)

        except ValidationError as error:
            return JsonResponse({
                'status': 'error',
                'message': ' '.join(error.messages),
            }, status=400)

        except Exception:
            if storage and new_name:
                try:
                    storage.delete(new_name)
                except OSError:
                    pass

            logging.getLogger(__name__).exception(
                'Ошибка сохранения схемы'
            )

            return JsonResponse({
                'status': 'error',
                'message': 'Не удалось сохранить схему.',
            }, status=500)

    pattern = get_object_or_404(
        Pattern,
        pk=pk,
        author=request.user
    )

    raw_data = pattern.grid_data or {}

    if not isinstance(raw_data, dict):
        raw_data = {}

    if 'cells' not in raw_data:
        raw_data = {'cells': raw_data}

    context = {
        'pattern': pattern,
        'symbols': get_symbols(pattern),
        'grid_data': raw_data,
    }

    return render(
        request,
        'patterns/pattern_editor.html',
        context
    )


@login_required
@require_POST
def pattern_like(request, pk):

    action = request.POST.get('action')

    if action not in ('add', 'remove'):
        return HttpResponseBadRequest(
            'Некорректное действие.'
        )

    with transaction.atomic():

        pattern = get_object_or_404(
            Pattern.objects.select_for_update(),
            pk=pk,
            is_public=True
        )

        if action == 'add':

            Like.objects.get_or_create(
                user=request.user,
                pattern=pattern
            )

        else:

            Like.objects.filter(
                user=request.user,
                pattern=pattern
            ).delete()

    return redirect(
        'pattern_detail',
        pk=pattern.pk
    )


@login_required
@require_POST
def pattern_favorite(request, pk):

    action = request.POST.get('action')

    if action not in ('add', 'remove'):
        return HttpResponseBadRequest(
            'Некорректное действие.'
        )

    with transaction.atomic():

        pattern = get_object_or_404(
            Pattern.objects.select_for_update(),
            pk=pk,
            is_public=True
        )

        if action == 'add':

            Favorite.objects.get_or_create(
                user=request.user,
                pattern=pattern
            )

        else:

            Favorite.objects.filter(
                user=request.user,
                pattern=pattern
            ).delete()

    if request.POST.get('source') == 'profile':
        return redirect('profile')

    return redirect(
        'pattern_detail',
        pk=pattern.pk
    )

@login_required
@require_POST
def comment_create(request, pk):

    form = CommentForm(request.POST)

    with transaction.atomic():

        pattern = get_object_or_404(
            Pattern.objects.select_for_update(),
            pk=pk,
            is_public=True
        )

        if form.is_valid():

            comment = form.save(commit=False)

            comment.user = request.user
            comment.pattern = pattern

            comment.save()

            messages.success(
                request,
                'Комментарий опубликован.'
            )

            return redirect(
                reverse(
                    'pattern_detail',
                    kwargs={'pk': pattern.pk}
                ) + '#comments'
            )

    return render_pattern_detail(
        request,
        pattern,
        comment_form=form,
        status=400
    )
    
@login_required
@require_http_methods(['GET', 'POST'])
def comment_edit(request, comment_id):

    comment = get_object_or_404(
        Comment.objects.select_related('pattern'),
        pk=comment_id,
        user=request.user,
        pattern__is_public=True
    )

    if request.method == 'POST':

        form = CommentForm(
            request.POST,
            instance=comment
        )

        if form.is_valid():

            if form.has_changed():

                comment.text = form.cleaned_data['text']
                comment.edited_at = timezone.now()

                comment.save(update_fields=[
                    'text',
                    'edited_at',
                ])

                messages.success(
                    request,
                    'Комментарий обновлён.'
                )

            return redirect(
                reverse(
                    'pattern_detail',
                    kwargs={'pk': comment.pattern_id}
                ) + '#comments'
            )

    else:

        form = CommentForm(instance=comment)

    context = {
        'comment': comment,
        'pattern': comment.pattern,
        'form': form,
        'mode': 'edit',
    }

    return render(
        request,
        'patterns/comment_manage.html',
        context
    )
    
@login_required
@require_http_methods(['GET', 'POST'])
def comment_delete(request, comment_id):

    comment = get_object_or_404(
        Comment.objects.select_related('pattern'),
        pk=comment_id,
        user=request.user,
        pattern__is_public=True
    )

    pattern = comment.pattern

    if request.method == 'POST':

        comment.delete()

        messages.success(
            request,
            'Комментарий удалён.'
        )

        return redirect(
            reverse(
                'pattern_detail',
                kwargs={'pk': pattern.pk}
            ) + '#comments'
        )

    context = {
        'comment': comment,
        'pattern': pattern,
        'mode': 'delete',
    }

    return render(
        request,
        'patterns/comment_manage.html',
        context
    )
    
@require_http_methods(['GET', 'HEAD'])
def author_profile(request, author_id):

    author = get_object_or_404(
        User,
        pk=author_id,
        is_active=True
    )

    public_profile = Profile.objects.filter(
        user=author
    ).first()

    public_patterns = Pattern.objects.filter(
        author=author,
        is_public=True
    ).order_by(
        '-created_at',
        '-pk'
    )

    total_likes = public_patterns.aggregate(
        total=Sum('likes_count')
    )['total'] or 0

    followers_count = Follow.objects.filter(
        following=author,
        follower__is_active=True
    ).count()

    following_count = Follow.objects.filter(
        follower=author,
        following__is_active=True
    ).count()

    is_following = False

    if request.user.is_authenticated:

        is_following = Follow.objects.filter(
            follower=request.user,
            following=author
        ).exists()

    paginator = Paginator(public_patterns, 12)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    context = {
        'author': author,
        'public_profile': public_profile,
        'page_obj': page_obj,
        'patterns_count': paginator.count,
        'followers_count': followers_count,
        'following_count': following_count,
        'total_likes': total_likes,
        'is_following': is_following,
    }

    return render(
        request,
        'patterns/author_profile.html',
        context
    )
    
@login_required
@require_POST
def author_follow(request, author_id):

    author = get_object_or_404(
        User,
        pk=author_id,
        is_active=True
    )

    if request.user.pk == author.pk:

        return HttpResponseBadRequest(
            'Нельзя подписаться на самого себя.'
        )

    action = request.POST.get('action')

    if action not in ('add', 'remove'):

        return HttpResponseBadRequest(
            'Некорректное действие.'
        )

    if action == 'add':

        Follow.objects.get_or_create(
            follower=request.user,
            following=author
        )

    else:

        Follow.objects.filter(
            follower=request.user,
            following=author
        ).delete()

    if request.POST.get('source') == 'profile':

        return redirect(
            reverse('profile') +
            '?section=following#following'
        )

    return redirect(
        'author_profile',
        author_id=author.pk
    )
    
@never_cache
@login_required
@require_http_methods(['GET', 'HEAD'])
def pattern_download(request, pk):

    available_patterns = Pattern.objects.filter(
        Q(is_public=True) | Q(author=request.user)
    )

    pattern = get_object_or_404(
        available_patterns,
        pk=pk
    )

    if not pattern.preview_image:

        raise Http404(
            'Изображение схемы ещё не создано.'
        )

    try:

        image_file = pattern.preview_image.open('rb')

    except FileNotFoundError:

        raise Http404(
            'Файл изображения не найден.'
        )

    # Формируем безопасное имя файла

    filename_title = slugify(
        pattern.title,
        allow_unicode=True
    )[:120]

    if not filename_title:
        filename_title = 'pattern'

    filename = f'{filename_title}-{pattern.pk}.png'

    return FileResponse(
        image_file,
        content_type='image/png',
        as_attachment=True,
        filename=filename
    )