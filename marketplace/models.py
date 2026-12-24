
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import F, Q
from django.utils import timezone


class Farmer(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="farmer_profile",
        null=True,
        blank=True
    )

    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, unique=True)
    region = models.CharField(max_length=100)
    district = models.CharField(max_length=100)
    village = models.CharField(
        max_length=100,
        blank=True,
        default=""
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.full_name} - {self.phone}"


class Buyer(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="buyer_profile",
        null=True,
        blank=True
    )

    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, unique=True)
    region = models.CharField(max_length=100)
    district = models.CharField(max_length=100)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.full_name} - {self.phone}"


class CropListing(models.Model):

    CROP_CHOICES = [
        ("Mahindi", "Mahindi"),
        ("Mchele", "Mchele"),
        ("Maharage", "Maharage"),
        ("Vitunguu", "Vitunguu"),
        ("Viazi Mviringo", "Viazi Mviringo"),
        ("Parachichi", "Parachichi"),
    ]

    UNIT_CHOICES = [
        ("Kg", "Kilo"),
        ("Gunia", "Gunia"),
        ("Kreti", "Kreti"),
    ]

    farmer = models.ForeignKey(
        Farmer,
        on_delete=models.CASCADE,
        related_name="listings"
    )

    crop_name = models.CharField(
        max_length=100,
        choices=CROP_CHOICES
    )

    image = models.ImageField(
        upload_to="crop_listings/",
        blank=True,
        null=True
    )

    quantity_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    quantity_unit = models.CharField(
        max_length=20,
        choices=UNIT_CHOICES,
        default="Gunia"
    )

    price_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    price_unit = models.CharField(
        max_length=20,
        choices=UNIT_CHOICES,
        default="Gunia"
    )

    description = models.TextField(blank=True)

    is_available = models.BooleanField(default=True)
    is_approved = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    # Legacy fields - zimeachwa ili kuhifadhi data za zamani.
    quantity_kg = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    price_per_kg = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    def __str__(self):
        return f"{self.crop_name} - {self.farmer.full_name}"


class Transporter(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="transporter_profile",
        null=True,
        blank=True
    )
    VEHICLE_CHOICES = [
        ("Pickup", "Pickup"),
        ("Canter", "Canter"),
        ("Lori", "Lori"),
        ("Fuso", "Fuso"),
        ("Trekta", "Trekta"),
        ("Gari Nyingine", "Gari Nyingine"),
    ]

    COST_CHOICES = [
        ("Fixed", "Bei maalumu"),
        ("Negotiable", "Kwa maelewano"),
    ]

    # Taarifa za msafirishaji
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)

    # Taarifa za gari
    vehicle_type = models.CharField(
        max_length=50,
        choices=VEHICLE_CHOICES
    )

    vehicle_image = models.ImageField(
        upload_to="transporters/",
        blank=True,
        null=True
    )

    capacity = models.CharField(
        max_length=100,
        help_text="Mfano: Tani 5 au Tani 10"
    )

    # Eneo la huduma
    origin_region = models.CharField(max_length=100)
    origin_district = models.CharField(max_length=100)

    destination_regions = models.TextField(
        help_text="Mikoa anayohudumia, mfano: Tabora, Dodoma, Dar es Salaam"
    )

    # Gharama za usafirishaji
    cost_type = models.CharField(
        max_length=20,
        choices=COST_CHOICES,
        default="Negotiable"
    )

    cost_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True
    )

    description = models.TextField(blank=True)

    # Uthibitishaji wa matangazo
    is_available = models.BooleanField(default=True)
    is_approved = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.full_name} - {self.vehicle_type}"


class MarketPrice(models.Model):
    """
    Bei za mazao kutoka masoko mbalimbali Tanzania.
    Bei hizi zinaingizwa na kusimamiwa kupitia Django Admin.
    """

    CROP_CHOICES = CropListing.CROP_CHOICES

    UNIT_CHOICES = [
        ("Kg", "Kilo"),
        ("Gunia", "Gunia"),
        ("Kreti", "Kreti"),
    ]

    SOURCE_CHOICES = [
        ("Market Survey", "Uchunguzi wa soko"),
        ("Government", "Chanzo cha serikali"),
        ("Farmer", "Mkulima au muuzaji"),
        ("Other", "Chanzo kingine"),
    ]

    crop_name = models.CharField(
        max_length=100,
        choices=CROP_CHOICES,
        verbose_name="Zao"
    )

    region = models.CharField(
        max_length=100,
        verbose_name="Mkoa"
    )

    district = models.CharField(
        max_length=100,
        blank=True,
        default="",
        verbose_name="Wilaya"
    )

    market_name = models.CharField(
        max_length=150,
        verbose_name="Jina la soko"
    )

    price_min = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Bei ya chini (TZS)"
    )

    price_max = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Bei ya juu (TZS)"
    )

    price_unit = models.CharField(
        max_length=20,
        choices=UNIT_CHOICES,
        default="Kg",
        verbose_name="Kipimo"
    )

    recorded_on = models.DateField(
        default=timezone.localdate,
        verbose_name="Tarehe ya ukusanyaji"
    )

    source = models.CharField(
        max_length=30,
        choices=SOURCE_CHOICES,
        default="Market Survey",
        verbose_name="Chanzo cha taarifa"
    )

    notes = models.TextField(
        blank=True,
        verbose_name="Maelezo ya ziada"
    )

    is_published = models.BooleanField(
        default=True,
        verbose_name="Ionyeshwe kwenye tovuti"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-recorded_on", "crop_name"]
        verbose_name = "Bei ya Soko"
        verbose_name_plural = "Bei za Masoko"

        constraints = [
            models.CheckConstraint(
                condition=Q(price_min__lte=F("price_max")),
                name="market_price_min_lte_max"
            ),
            models.CheckConstraint(
                condition=Q(price_min__gt=0) & Q(price_max__gt=0),
                name="market_price_positive_values"
            ),
            models.UniqueConstraint(
                fields=[
                    "crop_name",
                    "region",
                    "market_name",
                    "recorded_on",
                    "price_unit",
                ],
                name="unique_market_crop_price_per_day"
            ),
        ]

    def clean(self):
        super().clean()

        if self.price_min is not None and self.price_max is not None:
            if self.price_min > self.price_max:
                raise ValidationError({
                    "price_max": "Bei ya juu haiwezi kuwa chini ya bei ya chini."
                })

            if self.price_min <= 0 or self.price_max <= 0:
                raise ValidationError(
                    "Bei lazima iwe kubwa kuliko sifuri."
                )

    def __str__(self):
        return (
            f"{self.crop_name} - {self.market_name}, "
            f"{self.region} - {self.recorded_on}"
        )
