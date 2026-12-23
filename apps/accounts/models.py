from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone
from datetime import timedelta

class UserManager(BaseUserManager):
    use_in_migrations = True
    def create_user(self, email, password=None, **extra_fields):
        if not email: raise ValueError("Email is required")
        user=self.model(email=self.normalize_email(email), **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user
    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True); extra_fields.setdefault("is_superuser", True); extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True or extra_fields.get("is_superuser") is not True: raise ValueError("Superuser flags must be True")
        return self.create_user(email,password,**extra_fields)

class User(AbstractUser):
    username=None
    email=models.EmailField(unique=True)
    first_name=models.CharField(max_length=150,blank=True)
    last_name=models.CharField(max_length=150,blank=True)
    role=models.CharField(max_length=10,choices=[("customer","Customer"),("admin","Admin")],default="customer")
    is_verified=models.BooleanField(default=False)
    google_sub=models.CharField(max_length=255, unique=True, null=True, blank=True)
    USERNAME_FIELD="email"; REQUIRED_FIELDS=[]; objects=UserManager()
    def __str__(self): return self.email

class Address(models.Model):
    user=models.ForeignKey(User,on_delete=models.CASCADE,related_name="addresses")
    label=models.CharField(max_length=50,blank=True,default="Home")
    full_name=models.CharField(max_length=150); phone=models.CharField(max_length=20)
    address_line=models.CharField(max_length=255); city=models.CharField(max_length=100)
    postal_code=models.CharField(max_length=20,blank=True); is_default=models.BooleanField(default=False)
    created_at=models.DateTimeField(auto_now_add=True)
    def __str__(self): return f"{self.label}: {self.user.email}"

class EmailOTP(models.Model):
    PURPOSE_CHOICES=[("verify","Verify account"),("reset","Reset password")]
    user=models.ForeignKey(User,on_delete=models.CASCADE,related_name="otps")
    code=models.CharField(max_length=6); purpose=models.CharField(max_length=10,choices=PURPOSE_CHOICES)
    expires_at=models.DateTimeField(); attempts=models.PositiveSmallIntegerField(default=0); created_at=models.DateTimeField(auto_now_add=True)
    @classmethod
    def expiry(cls): return timezone.now()+timedelta(minutes=10)
    def is_expired(self): return timezone.now()>=self.expires_at
