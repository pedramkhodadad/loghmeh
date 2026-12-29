
from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User


class RegisterForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        label="ایمیل"
    )

    class Meta:
        model = User
        fields = ["username", "email", "password1", "password2"]

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.CUSTOMER

        if commit:
            user.save()

        return user


class LoginForm(forms.Form):
    """فرم ورود (مشتری و صاحب رستوران). خود احراز هویت در view انجام می‌شود."""

    username = forms.CharField(
        label="نام کاربری",
        error_messages={"required": "نام کاربری را وارد کنید."},
    )
    password = forms.CharField(
        label="رمز عبور",
        strip=False,
        widget=forms.PasswordInput,
        error_messages={"required": "رمز عبور را وارد کنید."},
    )
