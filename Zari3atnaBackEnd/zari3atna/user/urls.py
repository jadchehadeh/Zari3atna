from django.urls import path
from .user_auth_view import AccountLogin, RetrieveUser, UserRegistration

urlpatterns = [
    path('register-and-detail/', UserRegistration.as_view(), name='user_registration_and_detail'),
    path('retrieve-user/',RetrieveUser.as_view(),name='user_retrieve_data'),
    path('register-user/', UserRegistration.as_view(), name='user_registration'),
    path('login/', AccountLogin.as_view(), name='account_login'),
]
