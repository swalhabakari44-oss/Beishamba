
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import quote_plus

from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    login,
    logout,
    get_user_model,
)
from django.contrib.auth.decorators import (
    login_required,
    user_passes_test,
)
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction, IntegrityError
from django.shortcuts import (
    render,
    redirect,
    get_object_or_404,
)
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
)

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

    if (
        not phone.isdigit()
        or len(phone) != 12
        or not phone.startswith("255")
    ):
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
# KUSAIDIA LOGIN KWA EMAIL AU NAMBA YA SIMU
# =====================================================

def authenticate_login_identifier(request, identifier, password):

    user = authenticate(
        request,
        username=identifier,
        password=password,
    )

    if user is not None:
        return user

    if "@" in identifier:

        matching_users = User.objects.filter(
            email__iexact=identifier
        )

        if matching_users.count() != 1:
            return None

        email_user = matching_users.first()

        return authenticate(
            request,
            username=email_user.get_username(),
            password=password,
        )

    try:
        phone = clean_phone(identifier)
    except ValueError:
        return None

    return authenticate(
        request,
        username=phone,
        password=password,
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

        except (
            ValueError,
            InvalidOperation,
            IntegrityError,
        ) as error:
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
# EMAIL + NAMBA YA SIMU
# =====================================================

@require_http_methods(["GET", "POST"])
def register(request):

    if request.user.is_authenticated:
        return redirect("dashboard")

    error_message = ""

    role = request.GET.get("role", "farmer").strip().lower()

    if role not in ["farmer", "buyer"]:
        role = "farmer"

    if request.method == "POST":

        role = request.POST.get("role", "").strip().lower()

        full_name = request.POST.get("full_name", "").strip()
        email_input = request.POST.get("email", "").strip().lower()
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
                email_input,
                phone_input,
                region,
                district,
                password1,
                password2,
            ]):
                raise ValueError(
                    "Tafadhali jaza sehemu zote zinazohitajika."
                )

            try:
                validate_email(email_input)
            except ValidationError:
                raise ValueError(
                    "Tafadhali ingiza barua pepe sahihi."
                )

            if User.objects.filter(
                email__iexact=email_input
            ).exists():
                raise ValueError(
                    "Barua pepe hii tayari imesajiliwa. "
                    "Tumia email nyingine au ingia kwenye akaunti yako."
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
                    email=email_input,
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
# LOGIN: EMAIL + SIMU + ADMIN USERNAME
# KISWAHILI + ENGLISH
# =====================================================

@require_http_methods(["GET", "POST"])
def login_view(request):

    error_message = ""

    is_english = request.LANGUAGE_CODE == "en"

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        login_input = (
            request.POST.get("phone")
            or request.POST.get("login_input")
            or ""
        ).strip()

        password = request.POST.get("password", "")

        if not login_input or not password:

            error_message = (
                "Please enter your email/phone number and password."
                if is_english else
                "Tafadhali jaza email/namba ya simu na password."
            )

        else:

            user = authenticate_login_identifier(
                request,
                login_input,
                password,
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
                    "This account does not have a user profile."
                    if is_english else
                    "Akaunti hii haina taarifa za mtumiaji."
                )

            else:

                error_message = (
                    "Incorrect email, username/phone number or password."
                    if is_english else
                    "Email, username/namba ya simu au password si sahihi."
                )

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

    if user.is_superuser:

        context = {
            "role": "admin",
            "profile": user,
            "user": user,

            "total_users": User.objects.count(),
            "total_farmers": Farmer.objects.count(),
            "total_buyers": Buyer.objects.count(),
            "total_transporters": Transporter.objects.count(),

            "total_listings": CropListing.objects.count(),

            "approved_listings": CropListing.objects.filter(
                is_approved=True
            ).count(),

            "pending_listings": CropListing.objects.filter(
                is_approved=False,
                is_available=True
            ).count(),

            "pending_transporters": Transporter.objects.filter(
                is_approved=False,
                is_available=True
            ).count(),

            "total_market_prices": MarketPrice.objects.filter(
                is_published=True
            ).count(),

            "latest_listings": CropListing.objects.select_related(
                "farmer"
            ).order_by("-created_at")[:5],
        }

        return render(
            request,
            "marketplace/dashboard.html",
            context
        )

    farmer = Farmer.objects.filter(user=user).first()

    if farmer:

        my_listings = CropListing.objects.filter(
            farmer=farmer
        ).order_by("-created_at")

        marketplace_listings = CropListing.objects.filter(
            is_available=True,
            is_approved=True
        ).exclude(
            farmer=farmer
        ).select_related(
            "farmer"
        ).order_by("-created_at")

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
                    is_available=True
                ).count(),

                "pending_listings": my_listings.filter(
                    is_approved=False,
                    is_available=True
                ).count(),
            }
        )

    buyer = Buyer.objects.filter(user=user).first()

    if buyer:

        available_listings = CropListing.objects.filter(
            is_available=True,
            is_approved=True
        ).select_related(
            "farmer"
        ).order_by("-created_at")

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

@require_POST
def logout_view(request):

    logout(request)

    return redirect("welcome")


# =====================================================
# USAJILI WA TRANSPORTER
# EMAIL + NAMBA YA SIMU
# =====================================================

@require_http_methods(["GET", "POST"])
def transporter_register(request):

    error_message = ""

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        full_name = request.POST.get("full_name", "").strip()

        email_input = request.POST.get(
            "email", ""
        ).strip().lower()

        phone_input = request.POST.get(
            "phone", ""
        ).strip()

        vehicle_type = request.POST.get(
            "vehicle_type", ""
        ).strip()

        capacity = request.POST.get(
            "capacity", ""
        ).strip()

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
                email_input,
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

            try:
                validate_email(email_input)
            except ValidationError:
                raise ValueError(
                    "Tafadhali ingiza barua pepe sahihi."
                )

            if User.objects.filter(
                email__iexact=email_input
            ).exists():
                raise ValueError(
                    "Barua pepe hii tayari imesajiliwa. "
                    "Tumia email nyingine au ingia kwenye akaunti yako."
                )

            phone = clean_phone(phone_input)

            if phone_already_used(phone):
                raise ValueError(
                    "Namba hii tayari imesajiliwa. "
                    "Tafadhali tumia akaunti yako ya zamani."
                )

            if password1 != password2:
                raise ValueError(
                    "Password ulizoingiza hazifanani."
                )

            if len(password1) < 8:
                raise ValueError(
                    "Password lazima iwe na angalau herufi 8."
                )

            if vehicle_type not in dict(
                Transporter.VEHICLE_CHOICES
            ):
                raise ValueError(
                    "Aina ya gari si sahihi."
                )

            if cost_type not in dict(
                Transporter.COST_CHOICES
            ):
                raise ValueError(
                    "Aina ya gharama si sahihi."
                )

            cost_amount = None

            if cost_text:

                try:
                    cost_amount = Decimal(
                        cost_text.replace(",", ".")
                    )
                except InvalidOperation:
                    raise ValueError(
                        "Bei uliyoingiza si sahihi."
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
                    email=email_input,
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


# =====================================================
# ADMIN SECURITY
# SUPERUSER PEKEE
# =====================================================

def is_admin(user):
    return user.is_authenticated and user.is_superuser


# =====================================================
# ADMIN APPROVALS DASHBOARD
# =====================================================

@user_passes_test(is_admin, login_url="login")
def admin_approvals(request):

    pending_listings = (
        CropListing.objects
        .filter(
            is_approved=False,
            is_available=True
        )
        .select_related("farmer")
        .order_by("-created_at")
    )

    pending_transporters = (
        Transporter.objects
        .filter(
            is_approved=False,
            is_available=True
        )
        .order_by("-created_at")
    )

    rejected_listings = (
        CropListing.objects
        .filter(
            is_approved=False,
            is_available=False
        )
        .select_related("farmer")
        .order_by("-created_at")
    )

    rejected_transporters = (
        Transporter.objects
        .filter(
            is_approved=False,
            is_available=False
        )
        .order_by("-created_at")
    )

    return render(
        request,
        "marketplace/admin_approvals.html",
        {
            "pending_listings": pending_listings,
            "pending_transporters": pending_transporters,
            "rejected_listings": rejected_listings,
            "rejected_transporters": rejected_transporters,
        }
    )


# =====================================================
# APPROVE / REJECT CROP LISTING
# =====================================================

@user_passes_test(is_admin, login_url="login")
@require_POST
def approve_listing(request, listing_id):

    listing = get_object_or_404(
        CropListing,
        id=listing_id
    )

    action = request.POST.get("action", "").strip()

    if action == "approve":

        listing.is_approved = True
        listing.is_available = True

        listing.save(
            update_fields=[
                "is_approved",
                "is_available"
            ]
        )

        messages.success(
            request,
            f"Tangazo la {listing.crop_name} limeidhinishwa."
        )

    elif action == "reject":

        listing.is_approved = False
        listing.is_available = False

        listing.save(
            update_fields=[
                "is_approved",
                "is_available"
            ]
        )

        messages.success(
            request,
            f"Tangazo la {listing.crop_name} limekataliwa."
        )

    else:
        messages.error(
            request,
            "Kitendo ulichochagua si sahihi."
        )

    return redirect("admin_approvals")


# =====================================================
# APPROVE / REJECT TRANSPORTER
# =====================================================

@user_passes_test(is_admin, login_url="login")
@require_POST
def approve_transporter(request, transporter_id):

    transporter = get_object_or_404(
        Transporter,
        id=transporter_id
    )

    action = request.POST.get("action", "").strip()

    if action == "approve":

        transporter.is_approved = True
        transporter.is_available = True

        transporter.save(
            update_fields=[
                "is_approved",
                "is_available"
            ]
        )

        messages.success(
            request,
            f"Msafirishaji {transporter.full_name} ameidhinishwa."
        )

    elif action == "reject":

        transporter.is_approved = False
        transporter.is_available = False

        transporter.save(
            update_fields=[
                "is_approved",
                "is_available"
            ]
        )

        messages.success(
            request,
            f"Msafirishaji {transporter.full_name} amekataliwa."
        )

    else:
        messages.error(
            request,
            "Kitendo ulichochagua si sahihi."
        )

    return redirect("admin_approvals")
