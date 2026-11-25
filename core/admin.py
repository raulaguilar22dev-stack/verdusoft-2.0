from django.contrib import admin

from .models import (
    Category,
    Customer,
    OnCredit,
    Product,
    ProductOffer,
    Sale,
    SaleProduct,
    WasteRecord,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)


class ProductOfferInline(admin.TabularInline):
    model = ProductOffer
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "category",
        "current_price",
        "cost_price",
        "stock_quantity",
        "unit_type",
    )
    list_filter = ("category", "unit_type")
    search_fields = ("name",)
    autocomplete_fields = ("category",)
    inlines = (ProductOfferInline,)


@admin.register(ProductOffer)
class ProductOfferAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "quantity", "price", "is_active")
    list_filter = ("is_active", "product__category")
    search_fields = ("product__name",)
    autocomplete_fields = ("product",)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "phone_number", "home_address")
    search_fields = ("name", "home_address")


class SaleProductInline(admin.TabularInline):
    model = SaleProduct
    extra = 0
    autocomplete_fields = ("product",)
    readonly_fields = ("unit_cost",)


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ("id", "created_at", "payment_method", "total_price")
    list_filter = ("payment_method",)
    date_hierarchy = "created_at"
    search_fields = ("id",)
    inlines = (SaleProductInline,)
    readonly_fields = ("total_price",)

    def has_add_permission(self, request):
        # Las ventas se crean desde la página de ventas para descontar stock.
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(SaleProduct)
class SaleProductAdmin(admin.ModelAdmin):
    list_display = ("id", "sale", "product", "quantity", "unit_price", "unit_cost")
    list_filter = ("product",)
    search_fields = ("product__name",)
    autocomplete_fields = ("sale", "product")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(WasteRecord)
class WasteRecordAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "quantity", "reason", "created_at")
    list_filter = ("product",)
    search_fields = ("reason", "product__name")
    autocomplete_fields = ("product",)
    date_hierarchy = "created_at"


@admin.register(OnCredit)
class OnCreditAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "sale", "created_at", "pay")
    list_filter = ("pay",)
    date_hierarchy = "created_at"
    search_fields = ("customer__name",)
    autocomplete_fields = ("customer", "sale")

    def has_add_permission(self, request):
        # El fiado se genera automáticamente al registrar una venta fiada.
        return False
