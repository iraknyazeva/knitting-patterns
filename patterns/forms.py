from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from .models import Pattern
from .models import Profile, Comment

class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['bio', 'location', 'website', 'avatar']
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 4}),
        }
        
class RegisterForm(UserCreationForm):

    email = forms.EmailField(
        label='Email',
        required=True,
        max_length=254,
        widget=forms.EmailInput(
            attrs={
                'placeholder': 'name@example.com',
                'autocomplete': 'email',
            }
        ),
        error_messages={
            'required': 'Введите электронную почту.',
            'invalid': 'Введите корректный Email.',
            'max_length': 'Слишком длинный Email.',
        }
    )

    error_messages = {
        **UserCreationForm.error_messages,
        'password_mismatch': 'Пароли не совпадают.',
    }

    class Meta(UserCreationForm.Meta):

        model = User

        fields = (
            'username',
            'email',
            'password1',
            'password2',
        )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields['username'].label = 'Имя пользователя'

        self.fields['username'].help_text = (
            'Не более 150 символов. '
            'Допускаются буквы, цифры и символы @/./+/-/_.'
        )

        self.fields['username'].widget.attrs.update({
            'placeholder': 'Введите имя пользователя',
            'autocomplete': 'username',
        })

        self.fields['username'].error_messages.update({
            'required': 'Введите имя пользователя.',
            'invalid': (
                'Имя пользователя содержит '
                'недопустимые символы.'
            ),
            'max_length': (
                'Имя пользователя не должно '
                'превышать 150 символов.'
            ),
            'unique': (
                'Пользователь с таким именем '
                'уже существует.'
            ),
        })

        self.fields['password1'].label = 'Пароль'

        self.fields['password1'].help_text = (
            'Не менее 8 символов. '
            'Пароль не должен быть слишком простым, '
            'похожим на личные данные или состоять '
            'только из цифр.'
        )

        self.fields['password1'].widget.attrs.update({
            'placeholder': 'Введите пароль',
            'autocomplete': 'new-password',
        })

        self.fields['password1'].error_messages[
            'required'
        ] = 'Введите пароль.'

        self.fields['password2'].label = 'Подтверждение пароля'

        self.fields['password2'].help_text = (
            'Повторите пароль.'
        )

        self.fields['password2'].widget.attrs.update({
            'placeholder': 'Повторите пароль',
            'autocomplete': 'new-password',
        })

        self.fields['password2'].error_messages[
            'required'
        ] = 'Повторите пароль.'

    def clean_username(self):

        username = self.cleaned_data['username']

        if User.objects.filter(
            username__iexact=username
        ).exists():

            raise forms.ValidationError(
                'Пользователь с таким именем уже существует.',
                code='unique'
            )

        return username

    def clean_email(self):

        email = self.cleaned_data['email'].strip().lower()

        if User.objects.filter(
            email__iexact=email
        ).exists():

            raise forms.ValidationError(
                'Такая электронная почта уже зарегистрирована.',
                code='duplicate_email'
            )

        return email


class ConfirmEmailForm(forms.Form):

    code = forms.RegexField(

        regex=r'\A[0-9]{6}\Z',

        label='Код подтверждения',

        max_length=6,

        widget=forms.TextInput(
            attrs={
                'placeholder': '000000',
                'autocomplete': 'one-time-code',
                'inputmode': 'numeric',
            }
        ),

        error_messages={
            'required': 'Введите код подтверждения.',
            'invalid': 'Код должен состоять из шести цифр.',
            'max_length': 'Код должен состоять из шести цифр.',
        }
    )


class LoginForm(AuthenticationForm):

    error_messages = {
        'invalid_login': (
            'Неверное имя пользователя или пароль.'
        ),
        'inactive': (
            'Ваш аккаунт недоступен.'
        ),
    }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields['username'].label = 'Имя пользователя'

        self.fields['username'].widget.attrs.update({
            'placeholder': 'Введите имя пользователя',
            'autocomplete': 'username',
        })

        self.fields['username'].error_messages[
            'required'
        ] = 'Введите имя пользователя.'

        self.fields['password'].label = 'Пароль'

        self.fields['password'].widget.attrs.update({
            'placeholder': 'Введите пароль',
            'autocomplete': 'current-password',
        })

        self.fields['password'].error_messages[
            'required'
        ] = 'Введите пароль.'

class PatternForm(forms.ModelForm):
    class Meta:
        model = Pattern
        fields = [
            'title',
            'description',
            'product_type',
            'is_public',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
        }


class PatternCreateForm(forms.ModelForm):
    grid_width = forms.IntegerField(
        label='Ширина сетки (столбцы)',
        min_value=1,
        initial=30,
    )

    grid_height = forms.IntegerField(
        label='Высота сетки (ряды)',
        min_value=1,
        initial=40,
    )

    class Meta:
        model = Pattern
        fields = [
            'title',
            'description',
            'grid_width',
            'grid_height',
            'technique',
            'product_type',
            'is_public',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'technique': forms.RadioSelect,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in [
            'title',
            'grid_width',
            'grid_height',
            'technique',
            'product_type',
        ]:
            self.fields[field].required = True

class CommentForm(forms.ModelForm):

    class Meta:

        model = Comment

        fields = ['text']

        widgets = {
            'text': forms.Textarea(
                attrs={
                    'class': 'comment-textarea',
                    'rows': 4,
                    'placeholder': 'Оставьте комментарий...',
                    'maxlength': 1000,
                }
            )
        }

        error_messages = {
            'text': {
                'required': 'Введите текст комментария.',
                'max_length': 'Комментарий не должен превышать 1000 символов.',
            }
        }
