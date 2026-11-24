from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import (
    Category,
    Customer,
    OnCredit,
    Product,
    Sale,
    SaleProduct,
    WasteRecord,
)
from .services import create_sale, register_waste


class SaleServiceTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Almacén")
        self.product = Product.objects.create(
            category=self.category,
            name="Arroz",
            current_price=1000,
            cost_price=700,
            stock_quantity=Decimal("10.00"),
        )

    def test_create_sale_calculates_total_and_decrements_stock(self):
        sale = create_sale(
            payment_method=Sale.PaymentMethod.CASH,
            items=[{"product": self.product, "quantity": Decimal("2.00")}],
        )

        self.assertEqual(sale.total_price, Decimal("2000.00"))
        self.assertEqual(sale.items.count(), 1)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("8.00"))

        item = sale.items.first()
        self.assertEqual(item.unit_cost, 700)
        self.assertEqual(item.subtotal, Decimal("2000.00"))

    def test_credit_sale_requires_customer(self):
        with self.assertRaises(ValidationError):
            create_sale(
                payment_method=Sale.PaymentMethod.CREDIT,
                items=[{"product": self.product, "quantity": Decimal("1.00")}],
            )

        self.assertEqual(Sale.objects.count(), 0)

    def test_credit_sale_creates_on_credit(self):
        customer = Customer.objects.create(
            name="Juan Pérez",
            phone_number=123456,
            home_address="Calle 1",
        )

        sale = create_sale(
            payment_method=Sale.PaymentMethod.CREDIT,
            items=[{"product": self.product, "quantity": Decimal("1.00")}],
            customer=customer,
        )

        credit = OnCredit.objects.get(sale=sale)
        self.assertEqual(credit.customer, customer)
        self.assertFalse(credit.pay)

    def test_sale_without_enough_stock_rolls_back(self):
        with self.assertRaises(ValidationError):
            create_sale(
                payment_method=Sale.PaymentMethod.CASH,
                items=[{"product": self.product, "quantity": Decimal("11.00")}],
            )

        self.assertEqual(Sale.objects.count(), 0)
        self.assertEqual(SaleProduct.objects.count(), 0)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("10.00"))


class WasteServiceTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Almacén")
        self.product = Product.objects.create(
            category=self.category,
            name="Leche",
            current_price=900,
            cost_price=600,
            stock_quantity=Decimal("5.00"),
        )

    def test_register_waste_decrements_stock(self):
        waste = register_waste(
            product=self.product,
            quantity=Decimal("1.50"),
            reason="Vencido",
        )

        self.assertEqual(waste.reason, "Vencido")
        self.assertEqual(WasteRecord.objects.count(), 1)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("3.50"))

    def test_register_waste_without_stock_rolls_back(self):
        with self.assertRaises(ValidationError):
            register_waste(
                product=self.product,
                quantity=Decimal("6.00"),
                reason="Roto",
            )

        self.assertEqual(WasteRecord.objects.count(), 0)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("5.00"))
