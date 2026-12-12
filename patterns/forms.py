from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from .models import Pattern
from .models import Profile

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
            'technique',
            'product_type',
            'grid_width',
            'grid_height',
            'is_public',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
        }
        
class PatternCreateForm(forms.ModelForm):
    class Meta:
        model = Pattern
        fields = [
            'title',
            'description',
            'technique',
            'product_type',
            'grid_width',
            'grid_height',
            'is_public',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'technique': forms.RadioSelect,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['title'].required = True
        self.fields['grid_width'].required = True
        self.fields['grid_height'].required = True
        self.fields['technique'].required = True
        self.fields['product_type'].required = True