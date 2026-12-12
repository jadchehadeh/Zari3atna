from rest_framework import serializers
from django.contrib.auth.models import User
from django.db import transaction
from .models import UserDetail

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "first_name", "last_name", "username", "email", "password"]
        extra_kwargs = {"password": {"write_only": True, "trim_whitespace": False}}

    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        return user

class UserDetailSerializer(serializers.ModelSerializer):
    user = UserSerializer()
    photo = serializers.ImageField(required=False)  # Add this line

    class Meta:
        model = UserDetail
        fields = ['user', 'photo']

    @transaction.atomic
    def create(self, validated_data):
        user_data = validated_data.pop('user')
        user = UserSerializer.create(UserSerializer(), validated_data=user_data)
        user_detail = UserDetail.objects.create(user=user, **validated_data)
        return user_detail

    #Maybe Here I should put update serializer because if i need to add a user profile maybe he need to add a new user#
