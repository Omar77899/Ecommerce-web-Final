from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from .models import User,Address

class RegisterSerializer(serializers.ModelSerializer):
    password=serializers.CharField(write_only=True,validators=[validate_password])
    class Meta: model=User; fields=("email","first_name","last_name","password")
    def create(self,data): return User.objects.create_user(**data)


# এখানে কয়েকটি গুরুত্বপূর্ণ বিষয়:
# ১. ModelSerializer:   এটি Model-এর সঙ্গে Serializer-এর কাজ সহজ করে।

# ২. write_only=True:  Password API Response-এ ফেরত পাঠাবে না।

# ৩. validate_password:  Django-এর Password Validation Rules অনুযায়ী Password Check করবে।

# ৪. create():  Validation সফল হলে User তৈরি করবে।

# এখানে:
# User.objects.create_user(**data)

# ব্যবহার করার কারণে Password সাধারণ Text হিসেবে Database-এ Save হয় না। set_password() দিয়ে Hash করে Save করা হয়।

# স্যার জিজ্ঞেস করলে: Serializer কেন ব্যবহার করেছ?

# উত্তর: Frontend থেকে আসা JSON Data Validate করার জন্য এবং Python Object-কে JSON-এ ও JSON-কে Python Object-এ Convert করার জন্য Serializer ব্যবহার করেছি।


class LoginSerializer(serializers.Serializer):
    email=serializers.EmailField(); password=serializers.CharField(write_only=True)
    def validate(self,attrs):
        user=authenticate(request=self.context.get("request"),email=attrs["email"],password=attrs["password"])
        if not user: raise serializers.ValidationError("Invalid email or password.")
        if not user.is_active: raise serializers.ValidationError("Account is inactive.")
        if not user.is_verified: raise serializers.ValidationError("Please verify your email first.")
        attrs["user"]=user; return attrs
        
class OTPSerializer(serializers.Serializer): email=serializers.EmailField(); code=serializers.RegexField(regex=r"^\d{6}$")

class EmailSerializer(serializers.Serializer): email=serializers.EmailField()
class ResetPasswordSerializer(serializers.Serializer):
    email=serializers.EmailField(); code=serializers.RegexField(regex=r"^\d{6}$"); new_password=serializers.CharField(write_only=True,validators=[validate_password])
class ChangePasswordSerializer(serializers.Serializer): old_password=serializers.CharField(write_only=True); new_password=serializers.CharField(write_only=True,validators=[validate_password])
class ProfileSerializer(serializers.ModelSerializer):
    class Meta: model=User; fields=("email","first_name","last_name"); read_only_fields=("email",)
class AddressSerializer(serializers.ModelSerializer):
    class Meta: model=Address; fields=("id","label","full_name","phone","address_line","city","postal_code","is_default"); read_only_fields=("id",)


class GoogleLoginSerializer(serializers.Serializer):
    id_token = serializers.CharField(trim_whitespace=True)
