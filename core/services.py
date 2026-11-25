from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import OnCredit, Product, Sale, SaleProduct, WasteRecord

MONEY = Decimal("0.01")


def _as_decimal(value):
    return Decimal(value)


def _normalize_items(items):
    """Valida los ítems de una venta y completa precio y unidad por defecto."""
    if not items:
        raise ValidationError("La venta debe tener al menos un producto.")

    normalized = []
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

        unit_price = item.get("unit_price")
        if unit_price is None:
            unit_price = product.current_price

        normalized.append(
            {
                "product": product,
                "quantity": quantity,
                "unit_type": item.get("unit_type") or product.unit_type,
                "unit_price": unit_price,
            }
        )

    return normalized


def _check_stock(items):
    for item in items:
        product = item["product"]
        quantity = item["quantity"]
        if product.stock_quantity < quantity:
            raise ValidationError(
                f"No hay stock suficiente de {product.name} "
                f"(disponible: {product.stock_quantity})."
            )


def _save_items(sale, items):
    """Crea los ítems de la venta, descuenta stock y devuelve el total."""
    total = Decimal("0.00")

    for item in items:
        product = item["product"]
        quantity = item["quantity"]

        sale_product = SaleProduct.objects.create(
            sale=sale,
            product=product,
            quantity=quantity,
            unit_type=item["unit_type"],
            unit_price=item["unit_price"],
            unit_cost=product.cost_price,
        )
        total += sale_product.subtotal

        product.stock_quantity -= quantity
        product.save(update_fields=["stock_quantity"])

    return total.quantize(MONEY, rounding=ROUND_HALF_UP)


@transaction.atomic
def create_sale(*, payment_method, items, customer=None):
    """Crea una venta, descuenta stock, calcula el total y genera el fiado."""
    items = _normalize_items(items)

    if payment_method == Sale.PaymentMethod.CREDIT and customer is None:
        raise ValidationError("Una venta fiada debe tener un cliente.")

    _check_stock(items)

    sale = Sale.objects.create(payment_method=payment_method)
    sale.total_price = _save_items(sale, items)
    sale.save(update_fields=["total_price"])

    if payment_method == Sale.PaymentMethod.CREDIT:
        OnCredit.objects.create(customer=customer, sale=sale)

    return sale


@transaction.atomic
def update_sale(sale, *, payment_method, items, customer=None):
    """Corrige una venta: devuelve stock, recarga ítems y ajusta el fiado."""
    credit = OnCredit.objects.filter(sale=sale).first()

    if credit is not None and credit.pay:
        raise ValidationError("No se puede editar una venta fiada ya pagada.")

    items = _normalize_items(items)

    if payment_method == Sale.PaymentMethod.CREDIT and customer is None:
        raise ValidationError("Una venta fiada debe tener un cliente.")

    # Trabajar con instancias frescas y bloqueadas: las que vienen del form
    # tienen el stock previo a la devolución.
    old_items = list(sale.items.all())
    product_ids = {item.product_id for item in old_items}
    product_ids.update(item["product"].pk for item in items)
    products = {
        product.pk: product
        for product in Product.objects.select_for_update().filter(pk__in=product_ids)
    }

    # Devolver el stock viejo antes de validar el nuevo, así el mismo producto
    # no choca contra su propio stock.
    for old_item in old_items:
        product = products[old_item.product_id]
        product.stock_quantity += old_item.quantity
        product.save(update_fields=["stock_quantity"])

    for item in items:
        item["product"] = products[item["product"].pk]

    sale.items.all().delete()

    _check_stock(items)

    sale.payment_method = payment_method
    sale.total_price = _save_items(sale, items)
    sale.save(update_fields=["payment_method", "total_price"])

    if payment_method == Sale.PaymentMethod.CREDIT:
        if credit is None:
            OnCredit.objects.create(customer=customer, sale=sale)
        else:
            credit.customer = customer
            credit.save(update_fields=["customer"])
    elif credit is not None:
        credit.delete()

    return sale


@transaction.atomic
def delete_sale(sale):
    """Borra una venta y devuelve el stock de sus productos."""
    credit = OnCredit.objects.filter(sale=sale).first()

    if credit is not None and credit.pay:
        raise ValidationError("No se puede borrar una venta fiada ya pagada.")

    items = list(sale.items.all())
    products = {
        product.pk: product
        for product in Product.objects.select_for_update().filter(
            pk__in={item.product_id for item in items}
        )
    }

    for item in items:
        product = products[item.product_id]
        product.stock_quantity += item.quantity
        product.save(update_fields=["stock_quantity"])

    sale.delete()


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
