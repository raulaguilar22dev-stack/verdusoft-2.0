from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    class UnitType(models.TextChoices):
        UNIT = "unit", "Unit"
        KG = "kg", "Kilogram"
        LITER = "liter", "Liter"

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )
    name = models.CharField(max_length=150)
    current_price = models.PositiveIntegerField()
    stock_quantity = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    unit_type = models.CharField(
        max_length=10,
        choices=UnitType.choices,
        default=UnitType.UNIT,
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Sale(models.Model):
    class PaymentMethod(models.TextChoices):
        CASH = "cash", "Cash"
        CARD = "card", "Card"
        CREDIT = "credit", "Credit"

    total_price = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Sale #{self.pk} - {self.created_at:%Y-%m-%d %H:%M}"


class SaleProduct(models.Model):
    sale = models.ForeignKey(
        Sale,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="sale_items",
    )
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit_type = models.CharField(
        max_length=10,
        choices=Product.UnitType.choices,
        default=Product.UnitType.UNIT,
    )
    unit_price = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["sale", "product"],
                name="unique_sale_product",
            )
        ]
        ordering = ["sale", "product"]

    def __str__(self):
        return f"{self.product} x {self.quantity}"

    @property
    def subtotal(self):
        return self.quantity * self.unit_price


class WasteRecord(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="waste_records",
    )
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.product} - {self.quantity} ({self.reason})"


class CreditCostumer(models.Model):
    name = models.CharField(max_length=150)
    phone_number = models.IntegerField()
    home_address = models.CharField(max_length=255)

    class Meta:
        ordering = ["name"]
        verbose_name = "credit customer"
        verbose_name_plural = "credit customers"

    def __str__(self):
        return self.name


class OnCredit(models.Model):
    costumer = models.ForeignKey(
        CreditCostumer,
        on_delete=models.PROTECT,
        related_name="credits",
    )
    sale = models.OneToOneField(
        Sale,
        on_delete=models.CASCADE,
        related_name="credit",
    )
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    pay = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "on credit"

    def __str__(self):
        return f"{self.costumer} - Sale #{self.sale_id} ({'paid' if self.pay else 'pending'})"
