import requests
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from LandingAuth.forms import RegistrationForm
from LandingAuth.social_data import register_gardener


REGISTRATION_API = 'http://127.0.0.1:8001/api33399112222/register-and-detail/'
USER_FIELDS = {
    'username': 'userName',
    'email': 'email',
    'first_name': 'firstName',
    'last_name': 'lastName',
    'password': 'passWord',
}


def view_user_registration(request):
    if request.session.get('garden_account'):
        return redirect('account')
    return render(request, 'landing/authentication.html', {
        'form': RegistrationForm(),
        'registered': request.session.pop('registration_complete', False),
    })


def submit_account(data):
    user = {key: data[field] for key, field in USER_FIELDS.items()}
    photo = data['profilePicture']
    if photo:
        photo.seek(0)
        return requests.post(
            REGISTRATION_API,
            data={f'user.{key}': value for key, value in user.items()},
            files={'photo': (photo.name, photo, photo.content_type)},
            timeout=5,
        )
    return requests.post(REGISTRATION_API, json={'user': user}, timeout=5)


def show_api_errors(form, response):
    try:
        errors = response.json()
    except ValueError:
        errors = {}
    if isinstance(errors, dict):
        user_errors = errors.get('user', {})
        if isinstance(user_errors, dict):
            for key, field in USER_FIELDS.items():
                for message in user_errors.get(key, []):
                    form.add_error(field, message)
        for message in errors.get('photo', []):
            form.add_error('profilePicture', message)
    if not form.errors:
        form.add_error(None, 'We couldn’t create your account. Please try again.')


@require_http_methods(['GET', 'POST'])
def register_user(request):
    if request.session.get('garden_account'):
        return redirect('account')
    if request.method == 'GET':
        return redirect('user-auth-registration')

    form = RegistrationForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            response = submit_account(form.cleaned_data)
        except requests.RequestException:
            form.add_error(None, 'Sign-up is temporarily unavailable. Please try again shortly.')
        else:
            if response.status_code == 201:
                try:
                    profile = response.json().get('user', {})
                except ValueError:
                    profile = {}
                if isinstance(profile, dict) and profile.get('id') and profile.get('username'):
                    register_gardener(profile)
                request.session['registration_complete'] = True
                return redirect('user-auth-registration')
            if response.status_code == 400:
                show_api_errors(form, response)
            else:
                form.add_error(None, 'Sign-up is temporarily unavailable. Please try again shortly.')

    return render(request, 'landing/authentication.html', {'form': form})
