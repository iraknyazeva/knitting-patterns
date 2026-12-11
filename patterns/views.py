from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib import messages
from django.urls import reverse_lazy
from django.core.mail import send_mail
from django.conf import settings
from .forms import RegisterForm, ConfirmEmailForm
from .models import EmailVerification

from django.shortcuts import get_object_or_404
from django.core.paginator import Paginator
from .models import Pattern

from django.contrib.auth.decorators import login_required
from .forms import PatternForm

from .forms import ProfileForm
from .models import Profile
from django.db.models import Sum

def home(request):
    return render(request, 'patterns/home.html')

class CustomLoginView(LoginView):
    template_name = 'patterns/accounts/login.html'
    redirect_authenticated_user = True

class CustomLogoutView(LogoutView):
    next_page = reverse_lazy('home')
    http_method_names = ['get', 'post', 'options']

def register(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = False  # пока не подтвердит email
            user.save()

            code = EmailVerification.generate_code()
            EmailVerification.objects.create(user=user, code=code)

            # Отправка кода (в консоль)
            send_mail(
                subject='Код подтверждения — Knitting Patterns',
                message=f'Ваш код подтверждения: {code}\n\nКод действителен 15 минут.',
                from_email=settings.DEFAULT_FROM_EMAIL or 'noreply@knitting.local',
                recipient_list=[user.email],
                fail_silently=False,
            )

            request.session['verification_user_id'] = user.id
            messages.success(request, 'Код отправлен на вашу почту')
            return redirect('confirm_email')
    else:
        form = RegisterForm()

    return render(request, 'patterns/accounts/register.html', {'form': form})

def confirm_email(request):
    user_id = request.session.get('verification_user_id')
    if not user_id:
        messages.error(request, 'Сессия подтверждения истекла. Зарегистрируйтесь заново.')
        return redirect('register')

    if request.method == 'POST':
        form = ConfirmEmailForm(request.POST)
        if form.is_valid():
            code = form.cleaned_data['code']
            try:
                verification = EmailVerification.objects.get(
                    user_id=user_id,
                    code=code,
                    is_used=False
                )
                if verification.is_expired():
                    messages.error(request, 'Код истёк. Зарегистрируйтесь заново.')
                    return redirect('register')

                verification.is_used = True
                verification.save()

                user = verification.user
                user.is_active = True
                user.save()

                login(request, user)
                del request.session['verification_user_id']
                messages.success(request, 'Email подтверждён! Добро пожаловать.')
                return redirect('home')
            except EmailVerification.DoesNotExist:
                messages.error(request, 'Неверный код.')
    else:
        form = ConfirmEmailForm()

    return render(request, 'patterns/accounts/confirm_email.html', {'form': form})

def pattern_list(request):
    patterns = Pattern.objects.filter(is_public=True).select_related('author')

    technique = request.GET.get('technique')
    product_type = request.GET.get('product_type')

    if technique:
        patterns = patterns.filter(technique=technique)
    if product_type:
        patterns = patterns.filter(product_type=product_type)

    paginator = Paginator(patterns, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'technique': technique,
        'product_type': product_type,
        'technique_choices': Pattern.TECHNIQUE_CHOICES,
        'product_type_choices': Pattern.PRODUCT_TYPE_CHOICES,
    }
    return render(request, 'patterns/pattern_list.html', context)


def pattern_detail(request, pk):
    pattern = get_object_or_404(Pattern, pk=pk, is_public=True)
    pattern.views_count += 1
    pattern.save(update_fields=['views_count'])

    context = {
        'pattern': pattern,
    }
    return render(request, 'patterns/pattern_detail.html', context)

@login_required
def pattern_create(request):
    if request.method == 'POST':
        form = PatternForm(request.POST)
        if form.is_valid():
            pattern = form.save(commit=False)
            pattern.author = request.user
            pattern.save()
            messages.success(request, 'Схема создана.')
            return redirect('pattern_detail', pk=pattern.pk)
    else:
        form = PatternForm()
    return render(request, 'patterns/pattern_form.html', {'form': form, 'title': 'Создать схему'})


@login_required
def pattern_edit(request, pk):
    pattern = get_object_or_404(Pattern, pk=pk, author=request.user)
    if request.method == 'POST':
        form = PatternForm(request.POST, instance=pattern)
        if form.is_valid():
            form.save()
            messages.success(request, 'Схема обновлена.')
            return redirect('pattern_detail', pk=pattern.pk)
    else:
        form = PatternForm(instance=pattern)
    return render(request, 'patterns/pattern_form.html', {'form': form, 'title': 'Редактировать схему', 'pattern': pattern})


@login_required
def pattern_delete(request, pk):
    pattern = get_object_or_404(Pattern, pk=pk, author=request.user)
    if request.method == 'POST':
        pattern.delete()
        messages.success(request, 'Схема удалена.')
        return redirect('home')
    return render(request, 'patterns/pattern_confirm_delete.html', {'pattern': pattern})

@login_required
def profile(request):
    profile_obj, created = Profile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile_obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'Профиль обновлён.')
            return redirect('profile')
    else:
        form = ProfileForm(instance=profile_obj)

    my_patterns = Pattern.objects.filter(author=request.user).order_by('-created_at')

    total_likes = my_patterns.aggregate(total=Sum('likes_count'))['total'] or 0
    total_views = my_patterns.aggregate(total=Sum('views_count'))['total'] or 0
    
    context = {
        'form': form,
        'profile': profile_obj,
        'my_patterns': my_patterns,
        'total_likes': total_likes,
        'total_views': total_views,
    }
    return render(request, 'patterns/profile.html', context)