from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, Address, EmailOTP
@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering=("email",); list_display=("email","first_name","last_name","role","is_verified","is_staff"); search_fields=("email",)
    fieldsets=((None,{"fields":("email","password")}),("Personal info",{"fields":("first_name","last_name","role","is_verified")}),("Permissions",{"fields":("is_active","is_staff","is_superuser","groups","user_permissions")}),("Dates",{"fields":("last_login","date_joined")}))
    add_fieldsets=((None,{"classes":("wide",),"fields":("email","password1","password2","is_staff","is_superuser")}),)
admin.site.register(Address); admin.site.register(EmailOTP)
