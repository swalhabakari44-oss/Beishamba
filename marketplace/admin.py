
from django.contrib import admin
from .models import Farmer, Buyer, CropListing, Transporter, MarketPrice


@admin.register(Farmer)
class FarmerAdmin(admin.ModelAdmin):

    list_display = (
        "full_name",
        "phone",
        "region",
        "district",
        "created_at",
    )

    search_fields = (
        "full_name",
        "phone",
        "region",
        "district",
    )


@admin.register(Buyer)
class BuyerAdmin(admin.ModelAdmin):

    list_display = (
        "full_name",
        "phone",
        "region",
        "district",
        "created_at",
    )

    search_fields = (
        "full_name",
        "phone",
        "region",
        "district",
    )

    readonly_fields = ("created_at",)


@admin.register(CropListing)
class CropListingAdmin(admin.ModelAdmin):

    list_display = (
        "crop_name",
        "farmer",
        "quantity_amount",
        "quantity_unit",
        "price_amount",
        "price_unit",
        "is_approved",
        "is_available",
        "created_at",
    )

    list_filter = (
        "is_approved",
        "is_available",
        "crop_name",
    )

    search_fields = (
        "farmer__full_name",
        "farmer__phone",
        "crop_name",
    )

    list_editable = (
        "is_approved",
        "is_available",
    )

    readonly_fields = ("created_at",)

    fieldsets = (
        (
            "Taarifa za Zao",
            {
                "fields": (
                    "farmer",
                    "crop_name",
                    "image",
                    "quantity_amount",
                    "quantity_unit",
                    "price_amount",
                    "price_unit",
                    "description",
                )
            }
        ),
        (
            "Usimamizi wa Bidhaa",
            {
                "fields": (
                    "is_approved",
                    "is_available",
                )
            }
        ),
        (
            "Tarehe ya Usajili",
            {
                "fields": ("created_at",)
            }
        ),
    )

    def save_model(self, request, obj, form, change):

        if change:
            old_listing = CropListing.objects.get(pk=obj.pk)

            important_fields = (
                "farmer_id",
                "crop_name",
                "quantity_amount",
                "quantity_unit",
                "price_amount",
                "price_unit",
                "description",
            )

            has_changed = any(
                getattr(old_listing, field) != getattr(obj, field)
                for field in important_fields
            )

            if has_changed:
                obj.is_approved = False

        super().save_model(request, obj, form, change)


@admin.register(Transporter)
class TransporterAdmin(admin.ModelAdmin):

    list_display = (
        "full_name",
        "phone",
        "vehicle_type",
        "capacity",
        "origin_region",
        "origin_district",
        "cost_type",
        "is_approved",
        "is_available",
        "created_at",
    )

    list_filter = (
        "vehicle_type",
        "origin_region",
        "cost_type",
        "is_approved",
        "is_available",
    )

    search_fields = (
        "full_name",
        "phone",
        "origin_region",
        "origin_district",
        "destination_regions",
    )

    list_editable = (
        "is_approved",
        "is_available",
    )

    readonly_fields = ("created_at",)

    fieldsets = (
        (
            "Taarifa za Msafirishaji",
            {
                "fields": (
                    "full_name",
                    "phone",
                )
            }
        ),
        (
            "Taarifa za Gari",
            {
                "fields": (
                    "vehicle_type",
                    "vehicle_image",
                    "capacity",
                )
            }
        ),
        (
            "Maeneo ya Huduma",
            {
                "fields": (
                    "origin_region",
                    "origin_district",
                    "destination_regions",
                )
            }
        ),
        (
            "Gharama za Usafirishaji",
            {
                "fields": (
                    "cost_type",
                    "cost_amount",
                    "description",
                )
            }
        ),
        (
            "Uthibitishaji",
            {
                "fields": (
                    "is_approved",
                    "is_available",
                )
            }
        ),
        (
            "Tarehe ya Usajili",
            {
                "fields": ("created_at",)
            }
        ),
    )


@admin.register(MarketPrice)
class MarketPriceAdmin(admin.ModelAdmin):

    list_display = (
        "crop_name",
        "region",
        "district",
        "market_name",
        "price_min",
        "price_max",
        "price_unit",
        "recorded_on",
        "source",
        "is_published",
    )

    list_filter = (
        "crop_name",
        "region",
        "price_unit",
        "source",
        "is_published",
        "recorded_on",
    )

    search_fields = (
        "crop_name",
        "region",
        "district",
        "market_name",
    )

    list_editable = (
        "is_published",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    date_hierarchy = "recorded_on"

    ordering = (
        "-recorded_on",
        "region",
        "crop_name",
    )

    fieldsets = (
        (
            "Taarifa za Zao na Soko",
            {
                "fields": (
                    "crop_name",
                    "region",
                    "district",
                    "market_name",
                )
            }
        ),
        (
            "Taarifa za Bei",
            {
                "fields": (
                    "price_min",
                    "price_max",
                    "price_unit",
                    "recorded_on",
                )
            }
        ),
        (
            "Chanzo cha Taarifa",
            {
                "fields": (
                    "source",
                    "notes",
                )
            }
        ),
        (
            "Uchapishaji",
            {
                "fields": (
                    "is_published",
                )
            }
        ),
        (
            "Taarifa za Mfumo",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                )
            }
        ),
    )
