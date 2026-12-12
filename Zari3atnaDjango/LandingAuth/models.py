from pathlib import Path
from uuid import uuid4

from django.db import models


def community_media_path(instance, filename):
    return f'community/{uuid4().hex}{Path(filename).suffix.lower()}'


class Gardener(models.Model):
    # This ID comes from the authentication service, never from a form.
    id = models.PositiveBigIntegerField(primary_key=True)
    username = models.CharField(max_length=150, db_index=True)
    first_name = models.CharField(max_length=150, blank=True)

    @property
    def display_name(self):
        return self.first_name or self.username


class Hashtag(models.Model):
    name = models.CharField(max_length=48, unique=True)


class TagInterest(models.Model):
    gardener = models.ForeignKey(Gardener, on_delete=models.CASCADE)
    tag = models.ForeignKey(Hashtag, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('gardener', 'tag'), name='unique_tag_interest')]


class Post(models.Model):
    class Kind(models.TextChoices):
        UPDATE = 'update', 'Garden update'
        QUESTION = 'question', 'Plant question'
        SPROUT = 'sprout', 'Sprout video'

    class Topic(models.TextChoices):
        PLANT_CARE = 'plant-care', 'Plant care'
        GROWING = 'growing', 'Planting and growing'
        WATERING = 'watering', 'Watering'
        HARVEST = 'harvest', 'Harvest'
        GARDENS = 'gardens', 'Garden tours'

    # Accounts are managed by the separate authentication service.
    author_id = models.PositiveBigIntegerField(db_index=True)
    author_username = models.CharField(max_length=150)
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.UPDATE)
    topic = models.CharField(max_length=16, choices=Topic.choices)
    title = models.CharField(max_length=120, blank=True)
    caption = models.CharField(max_length=2000)
    media = models.FileField(upload_to=community_media_path, blank=True)
    media_type = models.CharField(max_length=24, blank=True)
    demo_image = models.CharField(max_length=160, null=True, blank=True, unique=True, editable=False)
    demo_image_alt = models.CharField(max_length=160, blank=True, editable=False)
    repost_of = models.ForeignKey('self', on_delete=models.CASCADE, related_name='reposts', null=True, blank=True)
    hashtags = models.ManyToManyField(Hashtag, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('author_id', 'repost_of'), name='unique_gardener_repost')]


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    author_id = models.PositiveBigIntegerField()
    author_username = models.CharField(max_length=150)
    body = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)


class PostInteraction(models.Model):
    class Kind(models.TextChoices):
        LIKE = 'like', 'Like'
        SAVE = 'save', 'Save'

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='interactions')
    member_id = models.PositiveBigIntegerField(db_index=True)
    kind = models.CharField(max_length=4, choices=Kind.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('post', 'member_id', 'kind'), name='unique_post_interaction'),
        ]


class Follow(models.Model):
    member_id = models.PositiveBigIntegerField()
    gardener_id = models.PositiveBigIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('member_id', 'gardener_id'), name='unique_gardener_follow'),
            models.CheckConstraint(check=~models.Q(member_id=models.F('gardener_id')), name='no_self_follow'),
        ]


class Notification(models.Model):
    class Kind(models.TextChoices):
        LIKE = 'like', 'Like'
        COMMENT = 'comment', 'Comment'

    recipient_id = models.PositiveBigIntegerField()
    actor_id = models.PositiveBigIntegerField()
    actor_username = models.CharField(max_length=150)
    kind = models.CharField(max_length=7, choices=Kind.choices)
    post = models.ForeignKey(Post, on_delete=models.CASCADE)
    comment = models.OneToOneField(Comment, on_delete=models.CASCADE, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=('recipient_id', 'read_at'))]
        constraints = [
            models.UniqueConstraint(fields=('post', 'actor_id'), condition=models.Q(kind='like'), name='unique_like_notice'),
        ]


class DirectMessage(models.Model):
    sender = models.ForeignKey(Gardener, on_delete=models.CASCADE, related_name='sent_messages')
    recipient = models.ForeignKey(Gardener, on_delete=models.CASCADE, related_name='received_messages')
    body = models.CharField(max_length=2000)
    sent_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=('sender', 'recipient', 'id'))]
        constraints = [
            models.CheckConstraint(check=~models.Q(sender=models.F('recipient')), name='different_chat_members'),
        ]
