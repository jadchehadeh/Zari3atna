from urllib.parse import urlencode

import requests
from django.middleware.csrf import rotate_token
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from LandingAuth.forms import LoginForm
from LandingAuth.social_data import register_gardener


LOGIN_API = 'http://127.0.0.1:8001/api33399112222/login/'


@never_cache
@require_http_methods(['GET', 'POST'])
def sign_in(request):
    post = request.POST.get('post', '') if request.method == 'POST' else request.GET.get('post', '')
    post = post if post.isdecimal() and len(post) <= 18 else ''
    destination = f"{reverse('account')}?{urlencode({'post': post})}" if post else reverse('account')
    if request.session.get('garden_account'):
        return redirect(destination)
    form = LoginForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            response = requests.post(LOGIN_API, json=form.cleaned_data, timeout=5)
            if response.status_code == 200:
                profile = response.json()
                request.session.cycle_key()
                account = {key: profile[key] for key in ('id', 'username', 'first_name')}
                register_gardener(account)
                request.session['garden_account'] = account
                rotate_token(request)
                return redirect(destination)
            if response.status_code == 401:
                form.add_error(None, 'The username or password is incorrect.')
            elif response.status_code == 429:
                form.add_error(None, 'Too many sign-in attempts. Please wait a minute and try again.')
            else:
                form.add_error(None, 'Sign-in is temporarily unavailable. Please try again shortly.')
        except (requests.RequestException, ValueError, KeyError, TypeError):
            form.add_error(None, 'Sign-in is temporarily unavailable. Please try again shortly.')
    return render(request, 'landing/login.html', {'form': form, 'post': post})


@require_POST
def sign_out(request):
    request.session.flush()
    return redirect('sign-in')
