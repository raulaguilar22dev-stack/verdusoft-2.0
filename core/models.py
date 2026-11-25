from decimal import Decimal

from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name = "categoría"
        verbose_name_plural = "categorías"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    class UnitType(models.TextChoices):
        UNIT = "unit", "Unidad"
        KG = "kg", "Kilogramo"
        LITER = "liter", "Litro"

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
        verbose_name="categoría",
    )
    name = models.CharField(max_length=150, verbose_name="nombre")
    current_price = models.PositiveIntegerField(verbose_name="precio de venta")
    cost_price = models.PositiveIntegerField(
        default=0,
        verbose_name="precio de costo",
    )
    stock_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name="stock",
    )
    unit_type = models.CharField(
        max_length=10,
        choices=UnitType.choices,
        default=UnitType.UNIT,
        verbose_name="unidad",
    )

    class Meta:
        verbose_name = "producto"
        verbose_name_plural = "productos"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def active_offers(self):
        return [offer for offer in self.offers.all() if offer.is_active]


class ProductOffer(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="offers",
        verbose_name="producto",
    )
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="cantidad",
    )
    price = models.PositiveIntegerField(verbose_name="precio de la oferta")
    is_active = models.BooleanField(default=True, verbose_name="activa")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="fecha")

    class Meta:
        verbose_name = "oferta"
        verbose_name_plural = "ofertas"
        ordering = ["product", "quantity"]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "quantity"],
                name="unique_product_offer_quantity",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="product_offer_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(price__gt=0),
                name="product_offer_price_positive",
            ),
        ]

    def __str__(self):
        return f"{self.product} - {self.label}"

    @property
    def quantity_display(self):
        text = f"{self.quantity:f}"
        if "." in text:
            return text.rstrip("0").rstrip(".")
        return text

    @property
    def label(self):
        quantity = self.quantity_display
        if self.product.unit_type == Product.UnitType.KG:
            quantity = f"{quantity} kg"
        elif self.product.unit_type == Product.UnitType.LITER:
            quantity = f"{quantity} L"
        return f"{quantity} x ${self.price}"


class Sale(models.Model):
    class PaymentMethod(models.TextChoices):
        CASH = "cash", "Efectivo"
        TRANSFER = "transfer", "Transferencia"
        CREDIT = "credit", "Fiado"

    total_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="total",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="fecha")
    payment_method = models.CharField(
        max_length=10,
        choices=PaymentMethod.choices,
        verbose_name="forma de pago",
    )

    class Meta:
        verbose_name = "venta"
        verbose_name_plural = "ventas"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Venta #{self.pk} - {self.created_at:%d/%m/%Y %H:%M}"

    @property
    def is_credit(self):
        return self.payment_method == self.PaymentMethod.CREDIT


class SaleProduct(models.Model):
    sale = models.ForeignKey(
        Sale,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="venta",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="sale_items",
        verbose_name="producto",
    )
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="cantidad",
    )
    unit_type = models.CharField(
        max_length=10,
        choices=Product.UnitType.choices,
        default=Product.UnitType.UNIT,
        verbose_name="unidad",
    )
    unit_price = models.PositiveIntegerField(verbose_name="precio unitario")
    unit_cost = models.PositiveIntegerField(
        default=0,
        verbose_name="costo unitario",
    )

    class Meta:
        verbose_name = "producto de venta"
        verbose_name_plural = "productos de venta"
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
        verbose_name="producto",
    )
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="cantidad",
    )
    reason = models.CharField(max_length=255, verbose_name="motivo")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="fecha")

    class Meta:
        verbose_name = "merma"
        verbose_name_plural = "mermas"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.product} - {self.quantity} ({self.reason})"


class Customer(models.Model):
    name = models.CharField(max_length=150, verbose_name="nombre")
    phone_number = models.IntegerField(verbose_name="teléfono")
    home_address = models.CharField(max_length=255, verbose_name="dirección")

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        ordering = ["name"]

    def __str__(self):
        return self.name


class OnCredit(models.Model):
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="credits",
        verbose_name="cliente",
    )
    sale = models.OneToOneField(
        Sale,
        on_delete=models.CASCADE,
        related_name="credit",
        verbose_name="venta",
    )
    description = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="descripción",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="fecha")
    pay = models.BooleanField(default=False, verbose_name="pagado")

    class Meta:
        verbose_name = "fiado"
        verbose_name_plural = "fiados"
        ordering = ["-created_at"]

    def __str__(self):
        estado = "pagado" if self.pay else "pendiente"
        return f"{self.customer} - Venta #{self.sale_id} ({estado})"
