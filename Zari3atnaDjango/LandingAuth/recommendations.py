from collections import Counter, defaultdict
from math import exp, log1p
from random import Random
from uuid import uuid4

from django.core.cache import cache
from django.db.models import Count, Q
from django.utils import timezone

from LandingAuth.models import Comment, Follow, Gardener, Post, PostInteraction, TagInterest


FEED_CACHE_SECONDS = 1800
MAX_CANDIDATES = 300


def follow_ids(member_id):
    return set(Follow.objects.filter(member_id=member_id).values_list('gardener_id', flat=True))


def build_feed(member_id, seed):
    candidates = list(
        Post.objects.filter(demo_image__isnull=True)
        .select_related('repost_of').prefetch_related('hashtags', 'repost_of__hashtags')
        .order_by('-created_at', '-pk')[:MAX_CANDIDATES]
    )
    demos = list(Post.objects.filter(demo_image__isnull=False).order_by('-created_at').values_list('pk', flat=True))
    if not candidates:
        return demos

    interests = set(TagInterest.objects.filter(gardener_id=member_id).values_list('tag_id', flat=True))
    following = follow_ids(member_id)
    interactions = list(
        PostInteraction.objects.filter(member_id=member_id)
        .select_related('post', 'post__repost_of').prefetch_related('post__hashtags', 'post__repost_of__hashtags')
        .order_by('-pk')[:150]
    )
    reviewed = list(
        Post.objects.filter(pk__in=Comment.objects.filter(author_id=member_id).values('post_id'))
        .select_related('repost_of').prefetch_related('hashtags', 'repost_of__hashtags')
        .order_by('-created_at')[:60]
    )
    tag_signal, topic_signal, author_signal = Counter(), Counter(), Counter()
    for post, weight in [(row.post, 3 if row.kind == 'save' else 1) for row in interactions] + [(post, 2) for post in reviewed]:
        source = post.repost_of or post
        topic_signal[source.topic] += weight
        author_signal[source.author_id] += weight
        for tag in source.hashtags.all():
            tag_signal[tag.pk] += weight

    ids = [post.pk for post in candidates]
    engagement = dict(
        PostInteraction.objects.filter(post_id__in=ids, kind='like')
        .values('post_id').annotate(total=Count('pk')).values_list('post_id', 'total')
    )
    random = Random(seed)
    now = timezone.now()
    ranked = []
    for post in candidates:
        source = post.repost_of or post
        tags = {tag.pk for tag in source.hashtags.all()}
        age_hours = max(0, (now - post.created_at).total_seconds() / 3600)
        score = (
            4.0 * exp(-age_hours / 144)
            + 3.2 * min(2, len(tags & interests))
            + min(4.0, sum(log1p(tag_signal[tag]) for tag in tags))
            + .7 * log1p(topic_signal[source.topic])
            + 1.15 * log1p(author_signal[source.author_id])
            + (2.8 if post.author_id in following or source.author_id in following else 0)
            + min(2.0, .65 * log1p(engagement.get(post.pk, 0)))
            + random.uniform(0, 1.9)
        )
        ranked.append((score, post.pk, post.author_id))
    ranked.sort(reverse=True)

    order, recent_authors = [], []
    while ranked:
        window = ranked[:12]
        if len(order) % 5 == 4 and len(window) > 3:
            pick = random.randrange(3, len(window))
        else:
            pick = max(range(len(window)), key=lambda index: window[index][0] - 2.4 * recent_authors.count(window[index][2]))
        _, post_id, author_id = ranked.pop(pick)
        order.append(post_id)
        recent_authors = (recent_authors + [author_id])[-4:]
    return order + demos


def feed_snapshot(member_id, token):
    if len(token) == 32 and all(character in '0123456789abcdef' for character in token):
        cached = cache.get(f'garden-feed:{member_id}:{token}')
        if cached is not None:
            return token, cached
    token = uuid4().hex
    order = build_feed(member_id, token)
    cache.set(f'garden-feed:{member_id}:{token}', order, FEED_CACHE_SECONDS)
    return token, order


def suggested_gardeners(member_id):
    following = follow_ids(member_id)
    blocked = following | {member_id}
    mutual_counts = dict(
        Follow.objects.filter(member_id__in=following).exclude(gardener_id__in=blocked)
        .values('gardener_id').annotate(total=Count('pk')).values_list('gardener_id', 'total')
    )
    candidates = list(Gardener.objects.exclude(pk__in=blocked).order_by('-pk')[:80])
    known = {gardener.pk for gardener in candidates}
    closest = sorted(mutual_counts, key=mutual_counts.get, reverse=True)[:30]
    candidates += list(Gardener.objects.filter(pk__in=set(closest) - known))
    active = defaultdict(int, Post.objects.filter(author_id__in=[gardener.pk for gardener in candidates])
                         .values('author_id').annotate(total=Count('pk')).values_list('author_id', 'total'))
    return sorted(candidates, key=lambda gardener: (
        mutual_counts.get(gardener.pk, 0), min(5, active[gardener.pk]), gardener.pk,
    ), reverse=True)[:4]
