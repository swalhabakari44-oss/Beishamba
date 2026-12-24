
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import quote_plus

from django.contrib.auth import (
    authenticate,
    login,
    logout,
    get_user_model,
)
from django.contrib.auth.decorators import login_required
from django.db import transaction, IntegrityError
from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods

from .models import (
    Farmer,
    Buyer,
    CropListing,
    Transporter,
    MarketPrice,
)

User = get_user_model()


# =====================================================
# UKURASA WA KARIBU
# =====================================================

def welcome(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    return render(request, "marketplace/welcome.html")


# =====================================================
# KUSAIDIA KUSAFISHA NAMBA ZA SIMU
# =====================================================

def clean_phone(phone):
    phone = re.sub(r"[\s\-+]", "", phone)

    if phone.startswith("0"):
        phone = "255" + phone[1:]

    if not phone.isdigit() or len(phone) != 12 or not phone.startswith("255"):
        raise ValueError(
            "Namba ya simu si sahihi. Tumia mfano 0712345678."
        )

    return phone


# =====================================================
# KUHAKIKI NAMBA KAMA IMETUMIKA
# =====================================================

def phone_already_used(phone):
    return (
        User.objects.filter(username=phone).exists()
        or Farmer.objects.filter(phone=phone).exists()
        or Buyer.objects.filter(phone=phone).exists()
        or Transporter.objects.filter(phone=phone).exists()
    )


# =====================================================
# UKURASA MKUU WA SOKO
# =====================================================

@require_http_methods(["GET", "POST"])
def home(request):

    success_message = ""
    error_message = ""

    if request.method == "POST":

        if not request.user.is_authenticated:
            return redirect("login")

        try:
            farmer = Farmer.objects.get(user=request.user)

            crop = request.POST.get("sellerCrop", "").strip()
            location = request.POST.get("sellerRegion", "").strip()
            quantity_text = request.POST.get("sellerQty", "").strip()
            price_text = request.POST.get("sellerPrice", "").strip()
            notes = request.POST.get("sellerNotes", "").strip()
            crop_image = request.FILES.get("sellerImage")

            if not all([crop, location, quantity_text, price_text]):
                raise ValueError(
                    "Tafadhali jaza sehemu zote zinazohitajika."
                )

            if crop not in dict(CropListing.CROP_CHOICES):
                raise ValueError("Tafadhali chagua zao sahihi.")

            location_parts = [
                part.strip()
                for part in location.split("/", 1)
            ]

            region = location_parts[0]
            district = (
                location_parts[1]
                if len(location_parts) > 1
                else ""
            )

            match = re.match(
                r"^\s*(?:(kg|kilo|gunia|magunia|kreti)\s*)?"
                r"(\d+(?:[.,]\d+)?)\s*"
                r"(kg|kilo|gunia|magunia|kreti)?\s*$",
                quantity_text,
                re.IGNORECASE,
            )

            if not match:
                raise ValueError(
                    "Kiasi si sahihi. Mfano: Magunia 50, "
                    "Kreti 20 au Kg 100."
                )

            first_unit, number, last_unit = match.groups()

            quantity = Decimal(number.replace(",", "."))

            entered_unit = (
                last_unit or first_unit or "gunia"
            ).lower()

            unit_mapping = {
                "kg": "Kg",
                "kilo": "Kg",
                "gunia": "Gunia",
                "magunia": "Gunia",
                "kreti": "Kreti",
            }

            unit = unit_mapping[entered_unit]
            price = Decimal(price_text.replace(",", "."))

            if quantity <= 0 or price <= 0:
                raise ValueError(
                    "Kiasi na bei lazima ziwe zaidi ya sifuri."
                )

            farmer.region = region
            farmer.district = district
            farmer.save(update_fields=["region", "district"])

            CropListing.objects.create(
                farmer=farmer,
                crop_name=crop,
                image=crop_image,
                quantity_amount=quantity,
                quantity_unit=unit,
                price_amount=price,
                price_unit=unit,
                description=notes,
                quantity_kg=(
                    quantity if unit == "Kg" else Decimal("0")
                ),
                price_per_kg=(
                    price if unit == "Kg" else Decimal("0")
                ),
            )

            success_message = (
                "Asante! Taarifa za zao lako zimehifadhiwa "
                "kwa ajili ya uhakiki."
            )

        except Farmer.DoesNotExist:
            error_message = (
                "Akaunti yako haina taarifa za mkulima."
            )

        except (ValueError, InvalidOperation, IntegrityError) as error:
            error_message = (
                "Taarifa hazijahifadhiwa. " + str(error)
            )

    listings = (
        CropListing.objects
        .filter(is_available=True, is_approved=True)
        .select_related("farmer")
        .order_by("-created_at")
    )

    market_prices = (
        MarketPrice.objects
        .filter(is_published=True)
        .order_by("-recorded_on", "crop_name", "region")
    )

    return render(
        request,
        "marketplace/index.html",
        {
            "listings": listings,
            "market_prices": market_prices,
            "success_message": success_message,
            "error_message": error_message,
        }
    )


# =====================================================
# MATANGAZO YA USAFIRISHAJI
# =====================================================

def transport_list(request):

    transporters = (
        Transporter.objects
        .filter(is_approved=True, is_available=True)
        .order_by("-created_at")
    )

    for transporter in transporters:

        phone = re.sub(r"\D", "", transporter.phone)

        if phone.startswith("0"):
            phone = "255" + phone[1:]
        elif len(phone) == 9:
            phone = "255" + phone

        message = (
            f"Habari {transporter.full_name}, nimeona tangazo lako "
            f"kwenye BeiShamba. Naomba maelezo kuhusu usafirishaji."
        )

        transporter.whatsapp_url = (
            f"https://wa.me/{phone}?text={quote_plus(message)}"
            if phone.startswith("255") and len(phone) == 12
            else None
        )

    return render(
        request,
        "marketplace/transport.html",
        {
            "transporters": transporters,
        }
    )


# =====================================================
# USAJILI WA MKULIMA NA MNUNUZI
# =====================================================

@require_http_methods(["GET", "POST"])
def register(request):

    if request.user.is_authenticated:
        return redirect("dashboard")

    error_message = ""

    # Pokea aina ya akaunti kutoka kwenye URL
    role = request.GET.get("role", "farmer").strip().lower()

    if role not in ["farmer", "buyer"]:
        role = "farmer"

    if request.method == "POST":

        # Role inatoka kwenye hidden input ya form
        role = request.POST.get("role", "").strip().lower()

        full_name = request.POST.get("full_name", "").strip()
        phone_input = request.POST.get("phone", "").strip()
        region = request.POST.get("region", "").strip()
        district = request.POST.get("district", "").strip()
        village = request.POST.get("village", "").strip()

        password1 = request.POST.get("password1", "")
        password2 = request.POST.get("password2", "")

        try:

            if role not in ["farmer", "buyer"]:
                raise ValueError("Aina ya akaunti si sahihi.")

            if not all([
                full_name,
                phone_input,
                region,
                district,
                password1,
                password2,
            ]):
                raise ValueError(
                    "Tafadhali jaza sehemu zote zinazohitajika."
                )

            phone = clean_phone(phone_input)

            if password1 != password2:
                raise ValueError(
                    "Password ulizoingiza hazifanani."
                )

            if len(password1) < 8:
                raise ValueError(
                    "Password lazima iwe na angalau herufi 8."
                )

            if phone_already_used(phone):
                raise ValueError(
                    "Namba hii tayari imesajiliwa. "
                    "Tafadhali tumia akaunti yako ya zamani."
                )

            with transaction.atomic():

                user = User.objects.create_user(
                    username=phone,
                    password=password1,
                    first_name=full_name,
                )

                if role == "farmer":

                    Farmer.objects.create(
                        user=user,
                        full_name=full_name,
                        phone=phone,
                        region=region,
                        district=district,
                        village=village,
                    )

                else:

                    Buyer.objects.create(
                        user=user,
                        full_name=full_name,
                        phone=phone,
                        region=region,
                        district=district,
                    )

            authenticated_user = authenticate(
                request,
                username=phone,
                password=password1,
            )

            if authenticated_user:
                login(request, authenticated_user)

            return redirect("dashboard")

        except (
            ValueError,
            InvalidOperation,
            IntegrityError,
        ) as error:
            error_message = str(error)

    return render(
        request,
        "marketplace/register.html",
        {
            "error_message": error_message,
            "role": role,
        }
    )


# =====================================================
# KUINGIA KWENYE AKAUNTI
# =====================================================

@require_http_methods(["GET", "POST"])
def login_view(request):

    error_message = ""

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        phone_input = request.POST.get("phone", "").strip()
        password = request.POST.get("password", "")

        try:

            phone = clean_phone(phone_input)

            user = authenticate(
                request,
                username=phone,
                password=password,
            )

            if user is not None:

                has_profile = (
                    Farmer.objects.filter(user=user).exists()
                    or Buyer.objects.filter(user=user).exists()
                    or Transporter.objects.filter(user=user).exists()
                    or user.is_staff
                    or user.is_superuser
                )

                if has_profile:
                    login(request, user)
                    return redirect("dashboard")

                error_message = (
                    "Akaunti hii haina taarifa za mtumiaji."
                )

            else:
                error_message = (
                    "Namba ya simu au password si sahihi."
                )

        except ValueError as error:
            error_message = str(error)

    return render(
        request,
        "marketplace/login.html",
        {
            "error_message": error_message,
        }
    )


# =====================================================
# DASHBOARD YA WATUMIAJI WOTE
# =====================================================

@login_required(login_url="login")
def dashboard(request):

    user = request.user

    # ADMIN
    if user.is_staff or user.is_superuser:

        return render(
            request,
            "marketplace/dashboard.html",
            {
                "role": "admin",
                "profile": user,
                "user": user,
            }
        )

    # FARMER
    farmer = Farmer.objects.filter(user=user).first()

    if farmer:

        my_listings = (
            CropListing.objects
            .filter(farmer=farmer)
            .order_by("-created_at")
        )

        marketplace_listings = (
            CropListing.objects
            .filter(is_available=True, is_approved=True)
            .exclude(farmer=farmer)
            .select_related("farmer")
            .order_by("-created_at")
        )

        return render(
            request,
            "marketplace/dashboard.html",
            {
                "role": "farmer",
                "profile": farmer,
                "farmer": farmer,
                "listings": my_listings,
                "marketplace_listings": marketplace_listings,
                "total_listings": my_listings.count(),
                "approved_listings": my_listings.filter(
                    is_approved=True,
                    is_available=True,
                ).count(),
                "pending_listings": my_listings.filter(
                    is_approved=False
                ).count(),
            }
        )

    # BUYER
    buyer = Buyer.objects.filter(user=user).first()

    if buyer:

        available_listings = (
            CropListing.objects
            .filter(is_available=True, is_approved=True)
            .select_related("farmer")
            .order_by("-created_at")
        )

        return render(
            request,
            "marketplace/dashboard.html",
            {
                "role": "buyer",
                "profile": buyer,
                "buyer": buyer,
                "marketplace_listings": available_listings,
                "total_listings": available_listings.count(),
            }
        )

    # TRANSPORTER
    transporter = Transporter.objects.filter(user=user).first()

    if transporter:

        return render(
            request,
            "marketplace/dashboard.html",
            {
                "role": "transporter",
                "profile": transporter,
                "transporter": transporter,
            }
        )

    return redirect("login")


# =====================================================
# KUTOKA KWENYE AKAUNTI
# =====================================================

@require_http_methods(["POST"])
def logout_view(request):

    logout(request)

    return redirect("welcome")


# =====================================================
# USAJILI WA TRANSPORTER
# =====================================================

@require_http_methods(["GET", "POST"])
def transporter_register(request):

    error_message = ""

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        full_name = request.POST.get("full_name", "").strip()
        phone_input = request.POST.get("phone", "").strip()

        vehicle_type = request.POST.get(
            "vehicle_type", ""
        ).strip()

        capacity = request.POST.get("capacity", "").strip()

        origin_region = request.POST.get(
            "origin_region", ""
        ).strip()

        origin_district = request.POST.get(
            "origin_district", ""
        ).strip()

        destination_regions = request.POST.get(
            "destination_regions", ""
        ).strip()

        cost_type = request.POST.get(
            "cost_type", ""
        ).strip()

        cost_text = request.POST.get(
            "cost_amount", ""
        ).strip()

        description = request.POST.get(
            "description", ""
        ).strip()

        vehicle_image = request.FILES.get("vehicle_image")

        password1 = request.POST.get("password1", "")
        password2 = request.POST.get("password2", "")

        try:

            if not all([
                full_name,
                phone_input,
                vehicle_type,
                capacity,
                origin_region,
                origin_district,
                destination_regions,
                cost_type,
                password1,
                password2,
            ]):
                raise ValueError(
                    "Tafadhali jaza sehemu zote zinazohitajika."
                )

            phone = clean_phone(phone_input)

            if phone_already_used(phone):
                raise ValueError(
                    "Namba hii tayari imesajiliwa."
                )

            if password1 != password2:
                raise ValueError(
                    "Password ulizoingiza hazifanani."
                )

            if len(password1) < 8:
                raise ValueError(
                    "Password lazima iwe na angalau herufi 8."
                )

            if vehicle_type not in dict(Transporter.VEHICLE_CHOICES):
                raise ValueError("Aina ya gari si sahihi.")

            if cost_type not in dict(Transporter.COST_CHOICES):
                raise ValueError("Aina ya gharama si sahihi.")

            cost_amount = None

            if cost_text:

                cost_amount = Decimal(
                    cost_text.replace(",", ".")
                )

                if cost_amount <= 0:
                    raise ValueError(
                        "Bei lazima iwe kubwa kuliko sifuri."
                    )

            if cost_type == "Fixed" and cost_amount is None:
                raise ValueError(
                    "Tafadhali weka bei ya usafirishaji."
                )

            with transaction.atomic():

                user = User.objects.create_user(
                    username=phone,
                    password=password1,
                    first_name=full_name,
                )

                Transporter.objects.create(
                    user=user,
                    full_name=full_name,
                    phone=phone,
                    vehicle_type=vehicle_type,
                    vehicle_image=vehicle_image,
                    capacity=capacity,
                    origin_region=origin_region,
                    origin_district=origin_district,
                    destination_regions=destination_regions,
                    cost_type=cost_type,
                    cost_amount=cost_amount,
                    description=description,
                    is_available=True,
                    is_approved=False,
                )

            authenticated_user = authenticate(
                request,
                username=phone,
                password=password1,
            )

            if authenticated_user:
                login(request, authenticated_user)

            return redirect("dashboard")

        except (
            ValueError,
            InvalidOperation,
            IntegrityError,
        ) as error:
            error_message = str(error)

    return render(
        request,
        "marketplace/transporter_register.html",
        {
            "error_message": error_message,
        }
    )
