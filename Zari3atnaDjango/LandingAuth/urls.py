from django.urls import path
from django.views.generic import TemplateView
from LandingAuth.views.landing.landing_page import loadLandingPage
from LandingAuth.views.auth.new_user_auth import register_user, view_user_registration
from LandingAuth.views.auth.account import sign_in, sign_out
from LandingAuth.views.dashboard import dashboard, notification_action, notification_count, post_action, post_media
from LandingAuth.views.social import chat, follow_gardener, people, tag_interest

urlpatterns = [
     path('', loadLandingPage,name="landing-page"),
     path('new-user-auth-reg/',view_user_registration,name="user-auth-registration"),
     path('form_submit/', register_user, name="user_registrations"),
     path('login/', sign_in, name='sign-in'),
     path('logout/', sign_out, name='sign-out'),
     path('account/', dashboard, name='account'),
     path('account/posts/<int:post_id>/action/', post_action, name='post-action'),
     path('account/posts/<int:post_id>/media/', post_media, name='post-media'),
     path('account/notifications/read/', notification_action, name='notification-action'),
     path('account/notifications/count/', notification_count, name='notification-count'),
     path('account/people/', people, name='people'),
     path('account/people/<int:gardener_id>/follow/', follow_gardener, name='follow-gardener'),
     path('account/chat/', chat, name='chat'),
     path('account/chat/<int:gardener_id>/', chat, name='chat-thread'),
     path('account/interests/', tag_interest, name='tag-interest'),
     path('terms/', TemplateView.as_view(template_name='landing/terms.html'), name='terms'),

    ]
