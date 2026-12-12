import logging
import re
from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Case, Count, Exists, OuterRef, Q, Value, When
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from LandingAuth.feed_forms import CommentForm, PostForm, PostTextForm
from LandingAuth.models import Comment, DirectMessage, Follow, Gardener, Notification, Post, PostInteraction, TagInterest
from LandingAuth.recommendations import feed_snapshot, suggested_gardeners
from LandingAuth.social_data import normalize_tag, register_gardener, sync_hashtags


FEED_TABS = (
    ('all', 'For you', 'bi-grid'),
    ('following', 'Following', 'bi-person-heart'),
    ('question', 'Questions', 'bi-chat-dots'),
    ('sprout', 'Sprouts', 'bi-play-btn'),
)
ACTIVITY_TABS = (
    ('mine', 'My posts', 'bi-grid'),
    ('liked', 'Liked', 'bi-heart'),
    ('saved', 'Saved', 'bi-bookmark'),
)
TAB_KEYS = {key for key, _, _ in (*FEED_TABS, *ACTIVITY_TABS)} | {'notifications'}
COMMENTS_PER_PAGE = 20
logger = logging.getLogger(__name__)


def delete_media(storage, name):
    try:
        storage.delete(name)
    except OSError:
        logger.exception('Could not remove media for a deleted community post.')


def feed_options(params):
    tab = params.get('tab', 'all')
    return (tab if tab in TAB_KEYS else 'all', params.get('q', '').strip()[:100])


def feed_url(params, post_id=None, detail=False, comment=None):
    tab, query = feed_options(params)
    options = {'tab': tab}
    if query:
        options['q'] = query
    for key in ('gardener', 'feed', 'page'):
        value = params.get(key, '')
        if value and len(value) <= 32 and value.isascii() and value.isalnum():
            options[key] = value
    if detail:
        options['post'] = post_id
        if comment:
            options['comment'] = comment
    fragment = f'#comment-{comment}' if comment else f'#post-{post_id}' if post_id else ''
    return f"{reverse('account')}?{urlencode(options)}{fragment}"


def feed_posts(member_id):
    interactions = PostInteraction.objects.filter(post_id=OuterRef('pk'), member_id=member_id)
    follows = Follow.objects.filter(member_id=member_id, gardener_id=OuterRef('author_id'))
    return Post.objects.select_related('repost_of').prefetch_related('hashtags', 'repost_of__hashtags').annotate(
        demo_order=Case(When(demo_image__isnull=False, then=Value(1)), default=Value(0)),
        liked=Exists(interactions.filter(kind=PostInteraction.Kind.LIKE)),
        saved=Exists(interactions.filter(kind=PostInteraction.Kind.SAVE)),
        following=Exists(follows),
        like_count=Count('interactions', filter=Q(interactions__kind=PostInteraction.Kind.LIKE), distinct=True),
        comment_count=Count('comments', distinct=True),
    )


def dashboard_context(params, profile):
    tab, query = feed_options(params)
    member_id = profile['id']
    notifications = Notification.objects.filter(recipient_id=member_id)
    context = {
        'profile': profile, 'active_tab': tab, 'query': query,
        'unread_count': notifications.filter(read_at__isnull=True).count(),
        'unread_chats': DirectMessage.objects.filter(recipient_id=member_id, read_at__isnull=True).exists(),
        'feed_key': params.get('feed', '')[:32],
        'my_interests': TagInterest.objects.filter(gardener_id=member_id).select_related('tag').order_by('-pk')[:8],
    }
    posts = feed_posts(member_id)
    selected = params.get('post', '')
    if selected:
        if not selected.isdecimal() or len(selected) > 18:
            raise Http404
        post = get_object_or_404(posts, pk=int(selected))
        ordered_comments = post.comments.order_by('-created_at', '-pk')
        comment_page = params.get('comments')
        target = params.get('comment', '')
        if target.isdecimal() and len(target) <= 18:
            comment = ordered_comments.filter(pk=int(target)).first()
            if comment:
                newer = ordered_comments.filter(
                    Q(created_at__gt=comment.created_at) | Q(created_at=comment.created_at, pk__gt=comment.pk),
                ).count()
                comment_page = newer // COMMENTS_PER_PAGE + 1
        comments = Paginator(ordered_comments, COMMENTS_PER_PAGE).get_page(comment_page)
        back_label = (
            'Back to notifications' if tab == 'notifications'
            else 'Back to profile activity' if tab in ('mine', 'liked', 'saved')
            else 'Back to feed'
        )
        return {
            **context,
            'detail_post': post, 'posts': [post], 'comments': comments,
            'comment_form': CommentForm(), 'feed_url': feed_url(params), 'back_label': back_label,
        }

    if tab == 'notifications' and params.get('create') != '1':
        return {
            **context, 'notification_list': True,
            'notifications': Paginator(
                notifications.select_related('post', 'comment').order_by('-created_at', '-pk'), 20,
            ).get_page(params.get('page')),
        }
    viewed_gardener = None
    selected_gardener = params.get('gardener', '')
    if selected_gardener:
        if not selected_gardener.isdecimal() or len(selected_gardener) > 18:
            raise Http404
        viewed_gardener = get_object_or_404(Gardener, pk=int(selected_gardener))
        posts = posts.filter(author_id=viewed_gardener.pk)
        context['viewed_gardener'] = viewed_gardener
        context['viewer_follows'] = Follow.objects.filter(member_id=member_id, gardener_id=viewed_gardener.pk).exists()
    elif tab == 'mine':
        posts = posts.filter(author_id=member_id)
    elif tab == 'liked':
        posts = posts.filter(liked=True)
    elif tab == 'saved':
        posts = posts.filter(saved=True)
    elif tab == 'following':
        posts = posts.filter(following=True)
    elif tab in (Post.Kind.QUESTION, Post.Kind.SPROUT):
        posts = posts.filter(kind=tab)

    selected_tag = normalize_tag(query) if query.startswith('#') else ''
    if selected_tag:
        context['selected_tag'] = selected_tag
        context['interested_in_tag'] = TagInterest.objects.filter(gardener_id=member_id, tag__name=selected_tag).exists()
    for term in query.split():
        tag = normalize_tag(term) if term.startswith('#') else ''
        if tag:
            tagged = Post.objects.filter(hashtags__name=tag).values('pk')
            posts = posts.filter(Q(pk__in=tagged) | Q(repost_of_id__in=tagged))
            continue
        topic_matches = [key for key, label in Post.Topic.choices if term.casefold() in label.casefold()]
        posts = posts.filter(
            Q(title__icontains=term) | Q(caption__icontains=term)
            | Q(author_username__icontains=term) | Q(topic__in=topic_matches)
            | Q(repost_of__title__icontains=term) | Q(repost_of__caption__icontains=term)
        )

    if tab == 'all' and not query and not viewed_gardener:
        key, order = feed_snapshot(member_id, context['feed_key'])
        page = Paginator(order, 12).get_page(params.get('page'))
        visible = posts.in_bulk(page.object_list)
        page.object_list = [visible[pk] for pk in page.object_list if pk in visible]
        context['feed_key'] = key
        if page.number == 1 or page.number % 3 == 0:
            context['gardener_suggestions'] = suggested_gardeners(member_id)
    else:
        page = Paginator(posts.order_by('demo_order', '-created_at', '-pk'), 12).get_page(params.get('page'))
    return {
        **context, 'feed_tabs': ACTIVITY_TABS if tab in ('mine', 'saved', 'liked') else FEED_TABS,
        'activity_view': tab in ('mine', 'saved', 'liked'),
        'posts': page, 'page': page, 'post_form': PostForm(),
        'composer_open': params.get('create') == '1',
    }


@never_cache
@require_http_methods(['GET', 'POST'])
def dashboard(request):
    profile = request.session.get('garden_account')
    if not profile:
        post = request.GET.get('post', '')
        if post.isdecimal() and len(post) <= 18:
            return redirect(f"{reverse('sign-in')}?{urlencode({'post': post})}")
        return redirect('sign-in')
    register_gardener(profile)
    context = dashboard_context(request.GET, profile)
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                post = form.save_for(profile)
                sync_hashtags(post)
            messages.success(request, 'Your post is live.')
            return redirect(feed_url(request.GET, post.pk, detail=True))
        context['post_form'] = form
        context['composer_open'] = True
    return render(request, 'landing/account.html', context)


@require_POST
def post_action(request, post_id):
    profile = request.session.get('garden_account')
    wants_json = request.headers.get('Accept') == 'application/json'
    if not profile:
        if wants_json:
            return JsonResponse({'error': 'Log in again to continue.'}, status=401)
        return redirect('sign-in')
    member_id = profile['id']
    post = get_object_or_404(Post, pk=post_id)
    action = request.POST.get('action')
    detail = request.POST.get('detail') == '1'

    if action in ('like', 'unlike', 'save', 'unsave'):
        kind = PostInteraction.Kind.LIKE if action in ('like', 'unlike') else PostInteraction.Kind.SAVE
        fields = {'member_id': member_id, 'post': post, 'kind': kind}
        enabled = action in ('like', 'save')
        if enabled:
            with transaction.atomic():
                _, created = PostInteraction.objects.get_or_create(**fields)
                if action == 'like' and created and post.author_id != member_id and not post.demo_image:
                    Notification.objects.get_or_create(
                        kind=Notification.Kind.LIKE, post=post, actor_id=member_id,
                        defaults={'recipient_id': post.author_id, 'actor_username': profile['username']},
                    )
        else:
            PostInteraction.objects.filter(**fields).delete()
        if wants_json:
            data = {'kind': kind, 'active': enabled, 'next_action': f'un{kind}' if enabled else kind}
            if kind == PostInteraction.Kind.LIKE:
                data['count'] = PostInteraction.objects.filter(post=post, kind=kind).count()
            return JsonResponse(data)
    elif action in ('follow', 'unfollow') and post.author_id != member_id and not post.demo_image:
        fields = {'member_id': member_id, 'gardener_id': post.author_id}
        if action == 'follow':
            Follow.objects.get_or_create(**fields)
        else:
            Follow.objects.filter(**fields).delete()
        if wants_json:
            following = action == 'follow'
            return JsonResponse({
                'kind': 'follow', 'active': following, 'author': post.author_id,
                'next_action': 'unfollow' if following else 'follow',
            })
    elif action == 'repost':
        source = post.repost_of or post
        if source.author_id == member_id:
            return HttpResponseBadRequest('You already own this post.')
        repost, created = Post.objects.get_or_create(
            author_id=member_id, repost_of=source,
            defaults={
                'author_username': profile['username'], 'kind': source.kind, 'topic': source.topic,
                'caption': '',
            },
        )
        if created:
            messages.success(request, 'Reposted to your profile.')
        else:
            messages.info(request, 'This post is already on your profile.')
        return redirect(feed_url({'tab': 'mine'}, repost.pk, detail=True))
    elif action == 'comment':
        form = CommentForm(request.POST)
        if not form.is_valid():
            context = dashboard_context({**request.POST.dict(), 'post': str(post_id)}, profile)
            context['comment_form'] = form
            return render(request, 'landing/account.html', context, status=400)
        with transaction.atomic():
            comment = Comment.objects.create(post=post, author_id=member_id, author_username=profile['username'], body=form.cleaned_data['body'])
            if post.author_id != member_id and not post.demo_image:
                Notification.objects.create(
                    kind=Notification.Kind.COMMENT, post=post, comment=comment,
                    recipient_id=post.author_id, actor_id=member_id, actor_username=profile['username'],
                )
        return redirect(feed_url(request.POST, post_id, detail=True, comment=comment.pk))
    elif action == 'delete-comment':
        comment_id = request.POST.get('comment_id', '')
        if not comment_id.isdecimal() or len(comment_id) > 18:
            return HttpResponseBadRequest('Invalid comment.')
        comment = get_object_or_404(Comment, post=post, pk=int(comment_id), author_id=member_id)
        comment.delete()
        destination = feed_url(request.POST, post_id, detail=True)
        return redirect(destination.split('#')[0] + '#comments')
    elif action == 'edit-post':
        if post.author_id != member_id or post.repost_of_id:
            raise Http404
        form = PostTextForm(request.POST)
        if post.title:
            form.fields['title'].required = True
        if not form.is_valid():
            context = dashboard_context({**request.POST.dict(), 'post': str(post_id)}, profile)
            context['text_form'] = form
            return render(request, 'landing/account.html', context, status=400)
        post.title = form.cleaned_data['title']
        post.caption = form.cleaned_data['caption']
        with transaction.atomic():
            post.save(update_fields=('title', 'caption'))
            sync_hashtags(post)
        messages.success(request, 'Post updated.')
    elif action == 'delete-post':
        if post.author_id != member_id:
            raise Http404
        with transaction.atomic():
            if post.media:
                storage, name = post.media.storage, post.media.name
                transaction.on_commit(lambda: delete_media(storage, name))
            post.delete()
        messages.success(request, 'Post deleted.')
        return redirect(feed_url(request.POST))
    else:
        return HttpResponseBadRequest('Unknown post action.')

    return redirect(feed_url(request.POST, post_id, detail=detail))


@require_POST
def notification_action(request):
    profile = request.session.get('garden_account')
    if not profile:
        return redirect('sign-in')
    notices = Notification.objects.filter(recipient_id=profile['id'])
    if request.POST.get('action') == 'read-all':
        notices.filter(read_at__isnull=True).update(read_at=timezone.now())
        return redirect(feed_url({'tab': 'notifications'}))
    selected = request.POST.get('notification', '')
    if not selected.isdecimal() or len(selected) > 18:
        raise Http404
    notice = get_object_or_404(notices, pk=int(selected))
    notices.filter(pk=notice.pk, read_at__isnull=True).update(read_at=timezone.now())
    return redirect(feed_url({'tab': 'notifications'}, notice.post_id, detail=True, comment=notice.comment_id))


@never_cache
@require_safe
def notification_count(request):
    profile = request.session.get('garden_account')
    if not profile:
        return JsonResponse({'error': 'Log in again to continue.'}, status=401)
    return JsonResponse({
        'unread': Notification.objects.filter(recipient_id=profile['id'], read_at__isnull=True).count(),
        'chat_unread': DirectMessage.objects.filter(recipient_id=profile['id'], read_at__isnull=True).exists(),
    })


class FileSlice:
    def __init__(self, file, start, length):
        self.file = file
        self.file.seek(start)
        self.remaining = length

    def read(self, size):
        data = self.file.read(min(size, self.remaining))
        self.remaining -= len(data)
        return data

    def close(self):
        self.file.close()


def media_range(header, size):
    match = re.fullmatch(r'bytes=([0-9]{0,18})-([0-9]{0,18})', header)
    if not match or not any(match.groups()):
        return None
    low, high = match.groups()
    if not low:
        return max(0, size - int(high)), size - 1
    return int(low), min(size - 1, int(high)) if high else size - 1


@never_cache
@require_safe
def post_media(request, post_id):
    if not request.session.get('garden_account'):
        raise Http404
    post = get_object_or_404(Post, pk=post_id)
    if not post.media or post.media_type not in ('image/jpeg', 'image/png', 'image/webp', 'video/mp4', 'video/webm'):
        raise Http404
    try:
        size = post.media.size
        bounds = media_range(request.headers.get('Range', ''), size)
        if bounds:
            start, end = bounds
            if start > end:
                return HttpResponse(status=416, headers={'Content-Range': f'bytes */{size}', 'Accept-Ranges': 'bytes'})
            length = end - start + 1
            return FileResponse(
                FileSlice(post.media.open('rb'), start, length),
                status=206, content_type=post.media_type,
                headers={
                    'Content-Range': f'bytes {start}-{end}/{size}',
                    'Content-Length': str(length),
                    'Accept-Ranges': 'bytes',
                },
            )
        return FileResponse(post.media.open('rb'), content_type=post.media_type, headers={'Accept-Ranges': 'bytes'})
    except FileNotFoundError as error:
        raise Http404 from error
