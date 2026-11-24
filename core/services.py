from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import OnCredit, Sale, SaleProduct, WasteRecord

MONEY = Decimal("0.01")


def _as_decimal(value):
    return Decimal(value)


@transaction.atomic
def create_sale(*, payment_method, items, customer=None):
    """Crea una venta, descuenta stock, calcula el total y genera el fiado."""
    if not items:
        raise ValidationError("La venta debe tener al menos un producto.")

    if payment_method == Sale.PaymentMethod.CREDIT and customer is None:
        raise ValidationError("Una venta fiada debe tener un cliente.")

    sale = Sale.objects.create(payment_method=payment_method)
    total = Decimal("0.00")
    seen = set()

    for item in items:
        product = item["product"]
        quantity = _as_decimal(item["quantity"])

        if quantity <= 0:
            raise ValidationError(
                f"La cantidad de {product.name} debe ser mayor a cero."
            )
        if product.pk in seen:
            raise ValidationError(
                f"El producto {product.name} está repetido en la venta."
            )
        seen.add(product.pk)

        if product.stock_quantity < quantity:
            raise ValidationError(
                f"No hay stock suficiente de {product.name} "
                f"(disponible: {product.stock_quantity})."
            )

        unit_price = item.get("unit_price")
        if unit_price is None:
            unit_price = product.current_price

        sale_product = SaleProduct.objects.create(
            sale=sale,
            product=product,
            quantity=quantity,
            unit_type=item.get("unit_type") or product.unit_type,
            unit_price=unit_price,
            unit_cost=product.cost_price,
        )
        total += sale_product.subtotal

        product.stock_quantity -= quantity
        product.save(update_fields=["stock_quantity"])

    sale.total_price = total.quantize(MONEY, rounding=ROUND_HALF_UP)
    sale.save(update_fields=["total_price"])

    if payment_method == Sale.PaymentMethod.CREDIT:
        OnCredit.objects.create(customer=customer, sale=sale)

    return sale


@transaction.atomic
def register_waste(*, product, quantity, reason):
    """Registra una merma y descuenta el stock del producto."""
    quantity = _as_decimal(quantity)

    if quantity <= 0:
        raise ValidationError("La cantidad debe ser mayor a cero.")

    if product.stock_quantity < quantity:
        raise ValidationError(
            f"No hay stock suficiente de {product.name} "
            f"(disponible: {product.stock_quantity})."
        )

    waste = WasteRecord.objects.create(
        product=product,
        quantity=quantity,
        reason=reason,
    )

    product.stock_quantity -= quantity
    product.save(update_fields=["stock_quantity"])

    return waste
