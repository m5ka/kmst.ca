from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import PasswordChangeForm
from django.utils.translation import gettext

from citizenship import citizen_id as cid
from citizenship import services
from kmstca import throttle
from kmstca.text import text_lazy

GENERIC_REGISTRATION_ERROR = text_lazy("register.not_verified")
ALREADY_REGISTERED_ERROR = text_lazy("register.already_registered")
TOO_MANY_ATTEMPTS_ERROR = text_lazy("login.too_many_attempts")
GENERIC_LOGIN_ERROR = text_lazy("login.failed")


def password_help_text() -> str:
    """Password advice in the active language.

    Built per form instance, not at import: Django's validators translate their
    help text eagerly, so a class-level value would be frozen in whichever
    language was active when the module was first imported (possibly English,
    if the first request after a restart hit an admin portal).
    """
    return password_validation.password_validators_help_text_html()


class CitizenPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].help_text = password_help_text()


class CitizenIdField(forms.CharField):
    def __init__(self, **kwargs):
        kwargs.setdefault("label", text_lazy("field.citizen_id"))
        kwargs.setdefault("max_length", 20)
        super().__init__(**kwargs)
        self.widget.attrs.update(
            {"inputmode": "numeric", "autocomplete": "username", "spellcheck": "false"}
        )

    def to_python(self, value):
        return cid.normalise(super().to_python(value))


class RegistrationForm(forms.Form):
    citizen_id = CitizenIdField()
    code = forms.CharField(
        label=text_lazy("field.code"),
        max_length=32,
        help_text=text_lazy("field.code_help"),
        widget=forms.TextInput(
            attrs={"autocomplete": "one-time-code", "spellcheck": "false"}
        ),
    )
    email = forms.EmailField(
        label=text_lazy("field.email"),
        required=False,
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    password1 = forms.CharField(
        label=text_lazy("field.password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label=text_lazy("field.password_again"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, *args, request=None, **kwargs):
        self.request = request
        self.registration_code = None
        super().__init__(*args, **kwargs)
        self.fields["password1"].help_text = password_help_text()

    def clean(self):
        data = super().clean()
        citizen_id, code = data.get("citizen_id"), data.get("code")
        password1, password2 = data.get("password1"), data.get("password2")
        if self.errors or not (citizen_id and code and password1):
            return data

        if password1 != password2:
            # Django's own message, as shown when changing a password.
            self.add_error(
                "password2", gettext("The two password fields didn’t match.")
            )
            return data
        User = get_user_model()
        try:
            password_validation.validate_password(
                password1, User(username=citizen_id, email=data.get("email") or "")
            )
        except forms.ValidationError as e:
            self.add_error("password1", e)
            return data

        ip = throttle.client_ip(self.request)
        if throttle.REGISTER_BY_IP.is_blocked(
            ip
        ) or throttle.REGISTER_BY_CITIZEN.is_blocked(citizen_id):
            raise forms.ValidationError(TOO_MANY_ATTEMPTS_ERROR, code="throttled")

        try:
            self.registration_code = services.verify_identity(citizen_id, code)
        except services.IdentityNotVerified:
            throttle.REGISTER_BY_IP.record_failure(ip)
            throttle.REGISTER_BY_CITIZEN.record_failure(citizen_id)
            raise forms.ValidationError(GENERIC_REGISTRATION_ERROR, code="unverified")
        except services.AccountAlreadyExists:
            raise forms.ValidationError(ALREADY_REGISTERED_ERROR, code="exists")
        return data

    def save(self):
        return services.create_account(
            self.registration_code,
            self.cleaned_data["password1"],
            self.cleaned_data.get("email") or "",
        )


class LoginForm(forms.Form):
    citizen_id = CitizenIdField()
    password = forms.CharField(
        label=text_lazy("field.password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def __init__(self, *args, request=None, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        data = super().clean()
        citizen_id, password = data.get("citizen_id"), data.get("password")
        if not (citizen_id and password):
            return data

        # Per-account and per-IP limits are enforced by the auth backend
        # (kmstca.auth). This one counts per citizen ID typed, existing or not,
        # so "too many attempts" reveals nothing about which IDs have accounts.
        ip = throttle.client_ip(self.request)
        if throttle.LOGIN_BY_IP.is_blocked(
            ip
        ) or throttle.LOGIN_BY_CITIZEN_ID.is_blocked(citizen_id):
            raise forms.ValidationError(TOO_MANY_ATTEMPTS_ERROR, code="throttled")

        self.user = services.authenticate_citizen(self.request, citizen_id, password)
        if self.user is None:
            throttle.LOGIN_BY_CITIZEN_ID.record_failure(citizen_id)
            raise forms.ValidationError(GENERIC_LOGIN_ERROR, code="invalid_login")
        throttle.LOGIN_BY_CITIZEN_ID.reset(citizen_id)
        return data
