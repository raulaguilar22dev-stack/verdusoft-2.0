from django.contrib import admin

from .models import (
    Category,
    CreditCostumer,
    OnCredit,
    Product,
    Sale,
    SaleProduct,
    WasteRecord,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "category", "current_price", "stock_quantity", "unit_type")
    list_filter = ("category", "unit_type")
    search_fields = ("name",)


class SaleProductInline(admin.TabularInline):
    model = SaleProduct
    extra = 1


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ("id", "total_price", "payment_method", "created_at")
    list_filter = ("payment_method",)
    inlines = [SaleProductInline]


@admin.register(WasteRecord)
class WasteRecordAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "quantity", "reason", "created_at")
    list_filter = ("product",)


@admin.register(CreditCostumer)
class CreditCostumerAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "phone_number", "home_address")
    search_fields = ("name",)


@admin.register(OnCredit)
class OnCreditAdmin(admin.ModelAdmin):
    list_display = ("id", "costumer", "sale", "pay", "created_at")
    list_filter = ("pay",)
