from django.core.paginator import Paginator
from django.db.models import Case, Exists, F, Max, OuterRef, Q, When
from django.http import Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from LandingAuth.models import DirectMessage, Follow, Gardener, Hashtag, Notification, TagInterest
from LandingAuth.social_data import normalize_tag, register_gardener


def social_context(profile):
    return {
        'profile': profile,
        'unread_count': Notification.objects.filter(recipient_id=profile['id'], read_at__isnull=True).count(),
        'unread_chats': DirectMessage.objects.filter(recipient_id=profile['id'], read_at__isnull=True).exists(),
    }


@never_cache
@require_safe
def people(request):
    profile = request.session.get('garden_account')
    if not profile:
        return redirect('sign-in')
    gardener = register_gardener(profile)
    query = request.GET.get('q', '').strip().lstrip('@')[:100]
    items = Gardener.objects.exclude(pk=gardener.pk).annotate(
        following=Exists(Follow.objects.filter(member_id=gardener.pk, gardener_id=OuterRef('pk'))),
    )
    for term in query.split():
        items = items.filter(Q(username__icontains=term) | Q(first_name__icontains=term))
    page = Paginator(items.order_by('username', 'pk'), 18).get_page(request.GET.get('page'))
    return render(request, 'landing/people.html', {**social_context(profile), 'people': page, 'people_query': query, 'social_tab': 'people'})


@require_POST
def follow_gardener(request, gardener_id):
    profile = request.session.get('garden_account')
    if not profile:
        return redirect('sign-in')
    if profile['id'] == gardener_id:
        raise Http404
    get_object_or_404(Gardener, pk=gardener_id)
    fields = {'member_id': profile['id'], 'gardener_id': gardener_id}
    if request.POST.get('action') == 'follow':
        Follow.objects.get_or_create(**fields)
    elif request.POST.get('action') == 'unfollow':
        Follow.objects.filter(**fields).delete()
    else:
        return HttpResponseBadRequest('Unknown follow action.')
    if request.headers.get('Accept') == 'application/json':
        following = request.POST.get('action') == 'follow'
        return JsonResponse({
            'kind': 'follow', 'active': following, 'author': gardener_id,
            'next_action': 'unfollow' if following else 'follow',
        })
    if request.POST.get('origin') == 'profile':
        return redirect(f'{reverse("account")}?gardener={gardener_id}')
    if request.POST.get('origin') == 'feed':
        return redirect('account')
    return redirect('people')


@require_POST
def tag_interest(request):
    profile = request.session.get('garden_account')
    if not profile:
        return redirect('sign-in')
    gardener = register_gardener(profile)
    name = normalize_tag(request.POST.get('tag', ''))
    if not name:
        return HttpResponseBadRequest('Invalid hashtag.')
    if request.POST.get('action') == 'follow':
        tag, _ = Hashtag.objects.get_or_create(name=name)
        TagInterest.objects.get_or_create(gardener=gardener, tag=tag)
    elif request.POST.get('action') == 'unfollow':
        TagInterest.objects.filter(gardener=gardener, tag__name=name).delete()
    else:
        return HttpResponseBadRequest('Unknown hashtag action.')
    return redirect(f'{reverse("account")}?q=%23{name}')


@never_cache
@require_http_methods(['GET', 'POST'])
def chat(request, gardener_id=None):
    profile = request.session.get('garden_account')
    if not profile:
        return redirect('sign-in')
    gardener = register_gardener(profile)
    partner = get_object_or_404(Gardener.objects.exclude(pk=gardener.pk), pk=gardener_id) if gardener_id else None
    error = ''
    draft = ''
    if request.method == 'POST':
        if not partner:
            return HttpResponseBadRequest('Choose a gardener first.')
        draft = request.POST.get('body', '').strip()
        if not draft or len(draft) > 2000:
            error = 'Enter a message between 1 and 2,000 characters.'
        else:
            DirectMessage.objects.create(sender=gardener, recipient=partner, body=draft)
            return redirect(f'{reverse("chat-thread", args=[partner.pk])}#latest-message')

    recent = DirectMessage.objects.filter(Q(sender=gardener) | Q(recipient=gardener)).annotate(
        peer=Case(When(sender=gardener, then=F('recipient_id')), default=F('sender_id')),
    ).values('peer').annotate(latest=Max('pk')).order_by('-latest')[:35]
    threads, posts, has_older = [], [], False
    older = request.GET.get('before', '')
    if partner:
        received = DirectMessage.objects.filter(sender=partner, recipient=gardener)
        received.filter(read_at__isnull=True).update(read_at=timezone.now())
        conversation = DirectMessage.objects.filter(
            Q(sender=gardener, recipient=partner) | Q(sender=partner, recipient=gardener),
        )
        if older.isdecimal() and len(older) <= 18:
            conversation = conversation.filter(pk__lt=int(older))
        latest = list(conversation.order_by('-pk')[:41])
        posts = list(reversed(latest[:40]))
        has_older = len(latest) > 40
    context = {
        **social_context(profile), 'partner': partner, 'chat_messages': posts,
        'has_older': has_older, 'older': older, 'message_error': error, 'draft': draft,
        'last_message_id': posts[-1].pk if posts else 0, 'social_tab': 'chat',
    }
    if partner and request.GET.get('fragment') == '1':
        return render(request, 'landing/chat_messages.html', context)
    for record in DirectMessage.objects.filter(pk__in=[row['latest'] for row in recent]).select_related('sender', 'recipient').order_by('-pk'):
        peer = record.recipient if record.sender_id == gardener.pk else record.sender
        threads.append({'member': peer, 'unread': record.recipient_id == gardener.pk and record.read_at is None})
    context['threads'] = threads
    return render(request, 'landing/chat.html', context, status=400 if error else 200)
