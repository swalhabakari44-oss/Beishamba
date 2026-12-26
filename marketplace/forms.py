
import re

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction

from allauth.socialaccount.forms import SignupForm

from .models import Farmer, Buyer, Transporter


User = get_user_model()


class BeiShambaSocialSignupForm(SignupForm):
    """
    Google signup form for Farmer, Buyer and Transporter.
    """

    ROLE_CHOICES = [
        ("farmer", "Mkulima (Farmer)"),
        ("buyer", "Mnunuzi (Buyer)"),
        ("transporter", "Msafirishaji (Transporter)"),
    ]

    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        label="Aina ya akaunti",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    phone = forms.CharField(
        max_length=20,
        label="Namba ya simu",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Mfano: 0712345678",
        }),
    )

    region = forms.CharField(
        max_length=100,
        required=False,
        label="Mkoa",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    district = forms.CharField(
        max_length=100,
        required=False,
        label="Wilaya",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    village = forms.CharField(
        max_length=100,
        required=False,
        label="Kijiji / Kata",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    vehicle_type = forms.ChoiceField(
        choices=Transporter.VEHICLE_CHOICES,
        required=False,
        label="Aina ya gari",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    capacity = forms.CharField(
        max_length=100,
        required=False,
        label="Uwezo wa kubeba",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Mfano: Tani 5",
        }),
    )

    origin_region = forms.CharField(
        max_length=100,
        required=False,
        label="Mkoa wa kuanzia",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    origin_district = forms.CharField(
        max_length=100,
        required=False,
        label="Wilaya ya kuanzia",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    destination_regions = forms.CharField(
        required=False,
        label="Mikoa unayohudumia",
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 3,
            "placeholder": "Mfano: Dar es Salaam, Dodoma, Morogoro",
        }),
    )

    cost_type = forms.ChoiceField(
        choices=Transporter.COST_CHOICES,
        required=False,
        label="Aina ya malipo",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    cost_amount = forms.DecimalField(
        required=False,
        min_value=0,
        max_digits=12,
        decimal_places=2,
        label="Gharama ya usafiri (TZS)",
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "placeholder": "Mfano: 150000",
        }),
    )

    description = forms.CharField(
        required=False,
        label="Maelezo ya ziada",
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 3,
        }),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Get email and username from Google's social login.
        social_user = getattr(self.sociallogin, "user", None)

        if social_user:
            google_email = (social_user.email or "").strip().lower()

            if google_email and "email" in self.fields:
                self.fields["email"].initial = google_email
                self.fields["email"].required = False

            if "username" in self.fields:
                google_username = (
                    social_user.username
                    or google_email.split("@")[0]
                    if google_email
                    else ""
                )

                self.fields["username"].initial = google_username
                self.fields["username"].required = False

    def clean_email(self):
        email = (
            self.cleaned_data.get("email")
            or getattr(self.sociallogin.user, "email", "")
            or ""
        ).strip().lower()

        if not email:
            raise ValidationError(
                "Akaunti ya Google lazima iwe na email."
            )

        try:
            validate_email(email)
        except ValidationError:
            raise ValidationError(
                "Barua pepe ya Google si sahihi."
            )

        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(
                "Barua pepe hii tayari ina akaunti ya BeiShamba. "
                "Tafadhali ingia kwenye akaunti yako ya zamani."
            )

        return email

    def clean_username(self):
        username = (
            self.cleaned_data.get("username")
            or getattr(self.sociallogin.user, "username", "")
            or ""
        ).strip()

        if not username:
            email = self.cleaned_data.get("email", "")
            username = email.split("@")[0] if "@" in email else ""

        if not username:
            raise ValidationError(
                "Username haikuweza kupatikana."
            )

        # Username is temporary here; the phone becomes
        # the final username when the account is saved.
        return username

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "")
        digits = re.sub(r"\D", "", phone)

        if digits.startswith("0") and len(digits) == 10:
            digits = "255" + digits[1:]
        elif len(digits) == 9:
            digits = "255" + digits

        if len(digits) != 12 or not digits.startswith("255"):
            raise ValidationError(
                "Tafadhali weka namba sahihi ya Tanzania."
            )

        if User.objects.filter(username=digits).exists():
            raise ValidationError(
                "Namba hii tayari imetumika kwenye akaunti nyingine."
            )

        if Farmer.objects.filter(phone=digits).exists():
            raise ValidationError("Namba hii tayari imesajiliwa.")

        if Buyer.objects.filter(phone=digits).exists():
            raise ValidationError("Namba hii tayari imesajiliwa.")

        if Transporter.objects.filter(phone=digits).exists():
            raise ValidationError("Namba hii tayari imesajiliwa.")

        return digits

    def clean_cost_amount(self):
        amount = self.cleaned_data.get("cost_amount")

        if amount is not None and amount <= 0:
            raise ValidationError(
                "Gharama lazima iwe kubwa kuliko sifuri."
            )

        return amount

    def clean(self):
        cleaned_data = super().clean()

        role = cleaned_data.get("role")

        if role in ("farmer", "buyer"):
            if not cleaned_data.get("region"):
                self.add_error("region", "Weka mkoa.")

            if not cleaned_data.get("district"):
                self.add_error("district", "Weka wilaya.")

        elif role == "transporter":
            required_fields = [
                "vehicle_type",
                "capacity",
                "origin_region",
                "origin_district",
                "destination_regions",
                "cost_type",
            ]

            for field in required_fields:
                if not cleaned_data.get(field):
                    self.add_error(
                        field,
                        "Tafadhali jaza sehemu hii.",
                    )

            if (
                cleaned_data.get("cost_type") == "Fixed"
                and cleaned_data.get("cost_amount") is None
            ):
                self.add_error(
                    "cost_amount",
                    "Weka gharama ya usafiri.",
                )

        return cleaned_data

    @transaction.atomic
    def save(self, request):
        # Let allauth create the Google-connected user.
        user = super().save(request)

        data = self.cleaned_data
        role = data["role"]
        phone = data["phone"]

        if User.objects.filter(username=phone).exclude(
            pk=user.pk
        ).exists():
            raise ValidationError(
                "Namba hii tayari inatumika kwenye akaunti nyingine."
            )

        user.username = phone

        # Preserve Google's email and name.
        if not user.email:
            user.email = data["email"]

        full_name = user.get_full_name().strip()

        if not full_name:
            full_name = (
                user.email.split("@")[0]
                if user.email and "@" in user.email
                else phone
            )

        user.save(update_fields=["username", "email"])

        if role == "farmer":
            Farmer.objects.create(
                user=user,
                full_name=full_name,
                phone=phone,
                region=data["region"].strip(),
                district=data["district"].strip(),
                village=data.get("village", "").strip(),
            )

        elif role == "buyer":
            Buyer.objects.create(
                user=user,
                full_name=full_name,
                phone=phone,
                region=data["region"].strip(),
                district=data["district"].strip(),
            )

        elif role == "transporter":
            Transporter.objects.create(
                user=user,
                full_name=full_name,
                phone=phone,
                vehicle_type=data["vehicle_type"],
                capacity=data["capacity"].strip(),
                origin_region=data["origin_region"].strip(),
                origin_district=data["origin_district"].strip(),
                destination_regions=data[
                    "destination_regions"
                ].strip(),
                cost_type=data["cost_type"],
                cost_amount=data.get("cost_amount"),
                description=data.get("description", "").strip(),
                is_available=True,
                is_approved=False,
            )

        return user
