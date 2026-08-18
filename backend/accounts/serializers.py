from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


class UserLiteSerializer(serializers.ModelSerializer):
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "display_name", "avatar_url"]

    def get_avatar_url(self, obj):
        if not obj.avatar:
            return None
        url = obj.avatar.url
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url


class UserPublicSerializer(UserLiteSerializer):
    class Meta(UserLiteSerializer.Meta):
        fields = UserLiteSerializer.Meta.fields + [
            "title",
            "status_text",
            "status_emoji",
            "timezone",
            "last_seen_at",
        ]


class MeSerializer(UserPublicSerializer):
    avatar = serializers.ImageField(write_only=True, required=False, allow_null=True)

    class Meta(UserPublicSerializer.Meta):
        fields = UserPublicSerializer.Meta.fields + ["email", "avatar"]
        read_only_fields = ["id", "username", "email", "last_seen_at"]


# Aliases matching the shape names used in the project spec, so other apps may
# import these serializers under either naming convention.
UserLite = UserLiteSerializer
UserPublic = UserPublicSerializer
Me = MeSerializer


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    display_name = serializers.CharField(
        max_length=80, required=False, allow_blank=True, default=""
    )

    class Meta:
        model = User
        fields = ["username", "email", "password", "display_name"]

    def validate(self, attrs):
        candidate = User(
            username=attrs.get("username", ""),
            email=attrs.get("email", ""),
            display_name=attrs.get("display_name", ""),
        )
        try:
            validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
            display_name=validated_data.get("display_name", ""),
        )


class EmailOrUsernameTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Accepts either a username or an email address in the username field."""

    def validate(self, attrs):
        identifier = attrs.get(self.username_field) or ""
        if "@" in identifier:
            match = User.objects.filter(email__iexact=identifier).first()
            if match is not None:
                attrs[self.username_field] = match.username
        return super().validate(attrs)
