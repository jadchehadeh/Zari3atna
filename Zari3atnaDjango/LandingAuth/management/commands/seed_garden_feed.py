from django.contrib.staticfiles import finders
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from LandingAuth.models import Post
from LandingAuth.social_data import sync_hashtags


DEMO_POSTS = (
    ('carousel-1.jpg', 'update', 'gardens', 'A gardener tending a colorful container garden',
     'A container garden in full color. What flowers would you pair in a sunny balcony planter?'),
    ('service-5.jpg', 'update', 'growing', 'A gardener sowing seeds into trays in a greenhouse',
     'Seed-tray day. Label each variety as you sow it so you can tell the seedlings apart later. What are you starting this season?'),
    ('service-2.jpg', 'question', 'plant-care', 'Hands arranging succulents in a planter',
     'I’m putting several succulents in one planter. How do you decide which plants can share a pot?'),
    ('carousel-2.jpg', 'update', 'gardens', 'Two gardeners working in a raised bed',
     'A morning in the raised beds. What would you plant first if you could start a community garden with your neighbors?'),
    ('service-4.jpg', 'question', 'watering', 'A gardener watering plants with a hose',
     'I’m trying to keep better track of watering. What do you write down besides the date?'),
    ('ZARI3ATNA3.png', 'update', 'growing', 'ZARI3ATNA Lebanon artwork showing four stages of a sprouting seed',
     'From seed coat to first leaves. Take a photo from the same angle each week to make small changes easier to see.'),
    ('service-1.jpg', 'update', 'gardens', 'A group planting flowers along a brick wall',
     'Turning a narrow strip beside a wall into a flower bed. Before choosing plants, watch how much direct light the spot gets.'),
    ('service-3.jpg', 'question', 'harvest', 'A gardener working in a row of leafy vegetables',
     'What signs do you look for before harvesting leafy greens? Share the crop you grow and how you decide it’s ready.'),
    ('service-6.jpg', 'update', 'plant-care', 'A gardener working with soil near several plants',
     'Repotting day. Write down the date and check in on the plant over the following weeks so you can see how it responds.'),
    ('about.jpg', 'update', 'gardens', 'A gardener planting in a flower bed with a hand trowel',
     'A little space goes a long way. Show us a garden corner you’ve made your own.'),
    ('ZARI3ATNAa.png', 'update', 'growing', 'Original ZARI3ATNA Lebanon banner with a seedling and a hand holding soil',
     'From the ZARI3ATNA artwork archive. What was the first plant you grew from seed?'),
    ('ZARI3ATNA2.png', 'update', 'growing', 'ZARI3ATNA Lebanon artwork showing three young plants at different heights',
     'Three seedlings, three different growth stages. What do you measure when you’re tracking a young plant?'),
    ('Green fingers.png', 'update', 'plant-care', 'Green Fingers poster with a young plant held in cupped hands',
     'From the original Green Fingers collection. Share one planting tip you wish you knew when you started.'),
    ('zari3atna.png', 'update', 'gardens', 'Alternate ZARI3ATNA Lebanon banner showing a seedling in soil',
     'Another early design from the ZARI3ATNA Lebanon archive. What would you like to grow next?'),
    ('team-1.jpg', 'question', 'gardens', 'Portrait from the website’s original imagery',
     'Gardener introductions: do you grow on a balcony, in a yard, or somewhere else entirely?'),
    ('team-2.jpg', 'question', 'plant-care', 'Portrait from the website’s original imagery',
     'What’s one gardening mistake that taught you something you still use today?'),
    ('team-3.jpg', 'question', 'growing', 'Portrait from the website’s original imagery',
     'If a friend wanted to grow their first edible plant, what would you suggest and why?'),
    ('testimonial-1.jpg', 'question', 'watering', 'Portrait from the website’s original image collection',
     'When your plants grow in different places, how do you keep their watering routines straight?'),
    ('testimonial-2.jpg', 'question', 'harvest', 'Portrait from the website’s original image collection',
     'What do you do when you harvest more than you can use? Share an idea that has worked for you.'),
)
DEMO_TAGS = {
    'gardens': '#balconygarden #gardenideas',
    'growing': '#seedlings #planting',
    'plant-care': '#plantcare #gardeningtips',
    'watering': '#watering #plantcare',
    'harvest': '#harvest #growingfood',
}


class Command(BaseCommand):
    help = 'Create or refresh the labeled demo posts using the original site image collection.'

    @transaction.atomic
    def handle(self, *args, **options):
        created = 0
        for filename, kind, topic, alt, caption in reversed(DEMO_POSTS):
            image = f'assets/img/{filename}'
            if not finders.find(image):
                raise CommandError(f'Missing demo image: {image}')
            post, is_new = Post.objects.update_or_create(
                demo_image=image,
                defaults={
                    'author_id': 0,
                    'author_username': 'zari3atna-demo',
                    'kind': kind,
                    'topic': topic,
                    'caption': f'{caption} {DEMO_TAGS[topic]}',
                    'demo_image_alt': alt,
                },
            )
            sync_hashtags(post)
            created += is_new
        self.stdout.write(self.style.SUCCESS(f'{len(DEMO_POSTS)} demo posts available ({created} new).'))
