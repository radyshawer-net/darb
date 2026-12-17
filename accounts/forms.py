from django import forms
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from codeforces.validators import validate_cf_handle

from .models import User


class StaffUserCreationForm(UserCreationForm):
    """Admin 'add user' form for our email-based User (the stock form targets auth.User)."""

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("email",)


class StaffUserChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"


class StartHandleForm(forms.Form):
    """POST /handle/start/ — validates the handle BEFORE anything touches Codeforces or the DB."""

    handle = forms.CharField(max_length=64, strip=True, validators=[validate_cf_handle])
