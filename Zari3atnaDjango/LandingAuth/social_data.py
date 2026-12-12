import re

from LandingAuth.models import Gardener, Hashtag


TAG_PATTERN = re.compile(r'(?<![\w#])#([^\W]+)', re.UNICODE)
VALID_TAG = re.compile(r'[^\W]{1,48}', re.UNICODE)


def register_gardener(profile):
    fields = {'username': profile['username'], 'first_name': profile.get('first_name', '')}
    gardener, created = Gardener.objects.get_or_create(pk=profile['id'], defaults=fields)
    if not created and (gardener.username, gardener.first_name) != (fields['username'], fields['first_name']):
        Gardener.objects.filter(pk=gardener.pk).update(**fields)
        gardener.username, gardener.first_name = fields['username'], fields['first_name']
    return gardener


def normalize_tag(value):
    name = value.strip().lstrip('#').casefold()
    return name if VALID_TAG.fullmatch(name) else ''


def sync_hashtags(post):
    names = list(dict.fromkeys(
        name for match in TAG_PATTERN.finditer(f'{post.title} {post.caption}')
        if (name := normalize_tag(match[1]))
    ))[:12]
    tags = [Hashtag.objects.get_or_create(name=name)[0] for name in names]
    post.hashtags.set(tags)
