from django import forms
from django.contrib.auth.forms import AuthenticationForm


class FormAccesso(AuthenticationForm):
    username = forms.CharField(
        label="Email o nome utente",
        widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username", "autocapitalize": "none"}),
    )
    password = forms.CharField(
        label="Password", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"})
    )
    error_messages = {
        "invalid_login": "Email, nome utente o password non corretti.",
        "inactive": "Questo account è disattivato.",
    }
