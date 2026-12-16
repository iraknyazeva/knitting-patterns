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
    email = forms.EmailField(required=True, label='Email')

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('Пользователь с таким email уже существует.')
        return email

class ConfirmEmailForm(forms.Form):
    code = forms.CharField(
        label='Код подтверждения',
        max_length=6,
        min_length=6,
        widget=forms.TextInput(attrs={'placeholder': '6 цифр', 'autocomplete': 'off'})
    )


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
