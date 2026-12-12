from rest_framework import generics
from rest_framework.response import Response
from rest_framework import status
from rest_framework import serializers
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from django.contrib.auth import authenticate
from .models import UserDetail
from .serializers import UserDetailSerializer


class LoginThrottle(AnonRateThrottle):
    scope = 'account_login'
    rate = '30/min'


class LoginCredentials(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class AccountLogin(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    def post(self, request):
        credentials = LoginCredentials(data=request.data)
        credentials.is_valid(raise_exception=True)
        user = authenticate(request=request, **credentials.validated_data)
        if user is None:
            return Response({'detail': 'Invalid username or password.'}, status=status.HTTP_401_UNAUTHORIZED)
        return Response({'id': user.pk, 'username': user.get_username(), 'first_name': user.first_name})

class UserRegistration(generics.CreateAPIView):
    serializer_class = UserDetailSerializer

    def post(self, request, *args, **kwargs):
        user_detail_serializer = self.get_serializer(data=request.data)
        if user_detail_serializer.is_valid():
            user_detail_serializer.save()
            return Response(user_detail_serializer.data, status=status.HTTP_201_CREATED)
        return Response(user_detail_serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class RetrieveUser(generics.ListAPIView):
    queryset = UserDetail.objects.all()
    serializer_class = UserDetailSerializer
    permission_classes = [IsAdminUser]

