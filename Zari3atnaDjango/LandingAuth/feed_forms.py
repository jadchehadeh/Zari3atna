from pathlib import Path

from django import forms
from PIL import Image, UnidentifiedImageError

from LandingAuth.models import Comment, Post


IMAGE_TYPES = {'.jpg': 'JPEG', '.jpeg': 'JPEG', '.png': 'PNG', '.webp': 'WEBP'}
VIDEO_TYPES = {'.mp4': 'video/mp4', '.webm': 'video/webm'}


class PostForm(forms.ModelForm):
    kind = forms.ChoiceField(
        label='What are you sharing?',
        choices=((Post.Kind.UPDATE, 'Post'), (Post.Kind.QUESTION, 'Question'), (Post.Kind.SPROUT, 'Sprout')),
        widget=forms.RadioSelect,
        initial=Post.Kind.UPDATE,
    )
    title = forms.CharField(max_length=120, widget=forms.TextInput(attrs={'placeholder': 'Give it a title'}))

    class Meta:
        model = Post
        fields = ('kind', 'title', 'caption', 'media')
        labels = {'caption': 'Description', 'media': 'Photo or video'}
        widgets = {
            'caption': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Tell us a little more'}),
            'media': forms.FileInput(attrs={'accept': '.jpg,.jpeg,.png,.webp,.mp4,.webm'}),
        }
        help_texts = {'media': 'Optional photo up to 8 MB, or a Sprout video in MP4 or WebM up to 30 MB.'}

    def clean(self):
        data = super().clean()
        upload = data.get('media')
        sprout = data.get('kind') == Post.Kind.SPROUT
        if not upload:
            if sprout:
                self.add_error('media', 'Choose a video for your Sprout.')
            return data

        extension = Path(upload.name).suffix.lower()
        limit = 30 if sprout else 8
        if upload.size > limit * 1024 * 1024:
            self.add_error('media', f'Choose a file up to {limit} MB.')
            return data

        if sprout:
            header = upload.read(16)
            upload.seek(0)
            valid = (extension == '.mp4' and header[4:8] == b'ftyp') or (
                extension == '.webm' and header.startswith(b'\x1a\x45\xdf\xa3')
            )
            if not valid:
                self.add_error('media', 'Choose an MP4 or WebM video.')
            else:
                data['media_type'] = VIDEO_TYPES[extension]
            return data

        try:
            with Image.open(upload) as image:
                if IMAGE_TYPES.get(extension) != image.format or image.width * image.height > 24_000_000:
                    raise ValueError
                image.verify()
            data['media_type'] = Image.MIME[IMAGE_TYPES[extension]]
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
            self.add_error('media', 'Choose a valid JPEG, PNG, or WebP photo up to 24 megapixels.')
        finally:
            upload.seek(0)
        return data

    def save_for(self, profile):
        post = self.save(commit=False)
        post.author_id = profile['id']
        post.author_username = profile['username']
        post.topic = {
            Post.Kind.UPDATE: Post.Topic.GROWING,
            Post.Kind.QUESTION: Post.Topic.PLANT_CARE,
            Post.Kind.SPROUT: Post.Topic.GARDENS,
        }[post.kind]
        post.media_type = self.cleaned_data.get('media_type', '')
        post.save()
        return post


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ('body',)
        widgets = {'body': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Share a helpful reply'})}


class PostTextForm(forms.Form):
    title = forms.CharField(max_length=120, required=False)
    caption = forms.CharField(max_length=2000)
