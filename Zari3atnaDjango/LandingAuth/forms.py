from django import forms
from django.contrib.auth.validators import UnicodeUsernameValidator


class RegistrationForm(forms.Form):
    firstName = forms.CharField(label='First name', max_length=150, widget=forms.TextInput(attrs={'autocomplete': 'given-name'}))
    lastName = forms.CharField(label='Last name', max_length=150, widget=forms.TextInput(attrs={'autocomplete': 'family-name'}))
    email = forms.EmailField(label='Email address', max_length=254, widget=forms.EmailInput(attrs={'autocomplete': 'email'}))
    userName = forms.CharField(
        label='Username', max_length=150, validators=[UnicodeUsernameValidator()],
        widget=forms.TextInput(attrs={'autocomplete': 'username'}),
    )
    passWord = forms.CharField(
        label='Password', min_length=8, max_length=128, strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password', 'aria-describedby': 'id_passWord_hint'}),
        help_text='Use at least 8 characters.',
    )
    profilePicture = forms.ImageField(
        label='Profile photo (optional)', required=False,
        widget=forms.FileInput(attrs={'accept': 'image/*', 'aria-describedby': 'id_profilePicture_hint'}),
        help_text='Choose an image up to 5 MB.',
    )
    accept_terms = forms.BooleanField(
        error_messages={'required': 'Please read and accept the Terms and Conditions.'},
    )

    def clean_profilePicture(self):
        photo = self.cleaned_data['profilePicture']
        if photo and photo.size > 5 * 1024 * 1024:
            raise forms.ValidationError('Choose an image up to 5 MB.')
        return photo


class LoginForm(forms.Form):
    username = forms.CharField(
        max_length=150, widget=forms.TextInput(attrs={'autocomplete': 'username'}),
    )
    password = forms.CharField(
        max_length=128, strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}),
    )
