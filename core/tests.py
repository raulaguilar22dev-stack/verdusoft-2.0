from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from .forms import ProductOfferFormSet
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
from .reports import weekly_sales_detail
from .services import create_sale, delete_sale, register_waste, update_sale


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


class SaleUpdateServiceTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Almacén")
        self.product = Product.objects.create(
            category=self.category,
            name="Arroz",
            current_price=1000,
            cost_price=700,
            stock_quantity=Decimal("10.00"),
        )
        self.customer = Customer.objects.create(
            name="Juan Pérez",
            phone_number=123456,
            home_address="Calle 1",
        )
        self.sale = create_sale(
            payment_method=Sale.PaymentMethod.CASH,
            items=[{"product": self.product, "quantity": Decimal("2.00")}],
        )

    def test_update_adjusts_stock_and_total(self):
        update_sale(
            self.sale,
            payment_method=Sale.PaymentMethod.CASH,
            items=[{"product": self.product, "quantity": Decimal("3.00")}],
        )

        self.sale.refresh_from_db()
        self.assertEqual(self.sale.total_price, Decimal("3000.00"))
        self.assertEqual(self.sale.items.count(), 1)
        self.assertEqual(self.sale.items.first().quantity, Decimal("3.00"))

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("7.00"))

    def test_update_back_to_smaller_quantity_returns_stock(self):
        update_sale(
            self.sale,
            payment_method=Sale.PaymentMethod.CASH,
            items=[{"product": self.product, "quantity": Decimal("1.00")}],
        )

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("9.00"))

        self.sale.refresh_from_db()
        self.assertEqual(self.sale.total_price, Decimal("1000.00"))

    def test_update_to_credit_creates_credit(self):
        update_sale(
            self.sale,
            payment_method=Sale.PaymentMethod.CREDIT,
            items=[{"product": self.product, "quantity": Decimal("2.00")}],
            customer=self.customer,
        )

        credit = OnCredit.objects.get(sale=self.sale)
        self.assertEqual(credit.customer, self.customer)
        self.assertFalse(credit.pay)

    def test_update_from_credit_to_cash_removes_credit(self):
        credit_sale = create_sale(
            payment_method=Sale.PaymentMethod.CREDIT,
            items=[{"product": self.product, "quantity": Decimal("1.00")}],
            customer=self.customer,
        )

        update_sale(
            credit_sale,
            payment_method=Sale.PaymentMethod.CASH,
            items=[{"product": self.product, "quantity": Decimal("1.00")}],
        )

        self.assertFalse(OnCredit.objects.filter(sale=credit_sale).exists())

    def test_paid_credit_cannot_be_updated(self):
        credit_sale = create_sale(
            payment_method=Sale.PaymentMethod.CREDIT,
            items=[{"product": self.product, "quantity": Decimal("1.00")}],
            customer=self.customer,
        )
        credit = OnCredit.objects.get(sale=credit_sale)
        credit.pay = True
        credit.save(update_fields=["pay"])

        with self.assertRaises(ValidationError):
            update_sale(
                credit_sale,
                payment_method=Sale.PaymentMethod.CASH,
                items=[{"product": self.product, "quantity": Decimal("1.00")}],
            )

        credit_sale.refresh_from_db()
        self.assertEqual(credit_sale.payment_method, Sale.PaymentMethod.CREDIT)
        self.assertTrue(OnCredit.objects.filter(sale=credit_sale).exists())

    def test_update_with_insufficient_stock_rolls_back(self):
        with self.assertRaises(ValidationError):
            update_sale(
                self.sale,
                payment_method=Sale.PaymentMethod.CASH,
                items=[{"product": self.product, "quantity": Decimal("20.00")}],
            )

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("8.00"))

        self.sale.refresh_from_db()
        self.assertEqual(self.sale.total_price, Decimal("2000.00"))
        self.assertEqual(
            self.sale.items.first().quantity,
            Decimal("2.00"),
        )

    def test_update_without_items_is_rejected(self):
        with self.assertRaises(ValidationError):
            update_sale(
                self.sale,
                payment_method=Sale.PaymentMethod.CASH,
                items=[],
            )

    def test_transfer_payment_method_label(self):
        self.assertEqual(
            Sale.PaymentMethod.TRANSFER.label,
            "Transferencia",
        )
        self.assertIn(
            ("transfer", "Transferencia"),
            Sale.PaymentMethod.choices,
        )


class SaleViewTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Almacén")
        self.product = Product.objects.create(
            category=self.category,
            name="Arroz",
            current_price=1000,
            cost_price=700,
            stock_quantity=Decimal("10.00"),
        )
        self.sale = create_sale(
            payment_method=Sale.PaymentMethod.CASH,
            items=[{"product": self.product, "quantity": Decimal("2.00")}],
        )
        user = get_user_model().objects.create_user(
            username="staff",
            password="secret",
            is_staff=True,
        )
        self.client.force_login(user)

    def test_sale_form_has_add_item_button(self):
        response = self.client.get("/ventas/nueva/")

        self.assertContains(response, 'id="add-item"')
        self.assertContains(response, "__prefix__")

    def test_sale_form_renders_customer_field_wrapper(self):
        response = self.client.get("/ventas/nueva/")

        self.assertContains(response, 'id="customer-field"')
        self.assertContains(response, 'id="id_customer"')

    def test_sale_create_view_saves_credit_with_customer(self):
        customer = Customer.objects.create(
            name="Ana",
            phone_number=555,
            home_address="Calle 2",
        )
        data = {
            "payment_method": Sale.PaymentMethod.CREDIT,
            "customer": customer.pk,
            "items-TOTAL_FORMS": "1",
            "items-INITIAL_FORMS": "0",
            "items-MIN_NUM_FORMS": "0",
            "items-MAX_NUM_FORMS": "1000",
            "items-0-product": self.product.pk,
            "items-0-quantity": "1",
            "items-0-unit_price": "",
            "items-0-unit_type": Product.UnitType.UNIT,
        }

        response = self.client.post("/ventas/nueva/", data)

        self.assertRedirects(response, "/ventas/")
        credit = OnCredit.objects.get()
        self.assertEqual(credit.customer, customer)
        self.assertEqual(credit.sale.payment_method, Sale.PaymentMethod.CREDIT)

    def test_sale_create_view_rejects_customer_without_credit(self):
        customer = Customer.objects.create(
            name="Ana",
            phone_number=555,
            home_address="Calle 2",
        )
        data = {
            "payment_method": Sale.PaymentMethod.CASH,
            "customer": customer.pk,
            "items-TOTAL_FORMS": "1",
            "items-INITIAL_FORMS": "0",
            "items-MIN_NUM_FORMS": "0",
            "items-MAX_NUM_FORMS": "1000",
            "items-0-product": self.product.pk,
            "items-0-quantity": "1",
            "items-0-unit_price": "",
            "items-0-unit_type": Product.UnitType.UNIT,
        }

        response = self.client.post("/ventas/nueva/", data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Sale.objects.count(), 1)
        self.assertFalse(OnCredit.objects.exists())
        self.assertIn("customer", response.context["form"].errors)

    def test_sale_update_view_prefills_customer_for_credit_sale(self):
        customer = Customer.objects.create(
            name="Ana",
            phone_number=555,
            home_address="Calle 2",
        )
        credit_sale = create_sale(
            payment_method=Sale.PaymentMethod.CREDIT,
            items=[{"product": self.product, "quantity": Decimal("1.00")}],
            customer=customer,
        )

        response = self.client.get(f"/ventas/{credit_sale.pk}/editar/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].initial["customer"],
            customer.pk,
        )
        self.assertContains(
            response,
            f'<option value="{customer.pk}" selected>',
        )

    def test_sale_update_view_prefills_existing_items(self):
        response = self.client.get(f"/ventas/{self.sale.pk}/editar/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["formset"].initial_forms), 1)
        self.assertEqual(
            response.context["formset"].initial_forms[0].initial["quantity"],
            Decimal("2.00"),
        )

    def test_sale_update_view_saves_changes(self):
        data = {
            "payment_method": Sale.PaymentMethod.TRANSFER,
            "items-TOTAL_FORMS": "1",
            "items-INITIAL_FORMS": "1",
            "items-MIN_NUM_FORMS": "0",
            "items-MAX_NUM_FORMS": "1000",
            "items-0-product": self.product.pk,
            "items-0-quantity": "5",
            "items-0-unit_price": "1000",
            "items-0-unit_type": Product.UnitType.UNIT,
        }

        response = self.client.post(
            f"/ventas/{self.sale.pk}/editar/",
            data,
        )

        self.assertRedirects(response, "/ventas/")

        self.sale.refresh_from_db()
        self.assertEqual(self.sale.total_price, Decimal("5000.00"))
        self.assertEqual(
            self.sale.payment_method,
            Sale.PaymentMethod.TRANSFER,
        )

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("5.00"))

    def test_paid_credit_sale_edit_redirects(self):
        customer = Customer.objects.create(
            name="Ana",
            phone_number=555,
            home_address="Calle 2",
        )
        credit_sale = create_sale(
            payment_method=Sale.PaymentMethod.CREDIT,
            items=[{"product": self.product, "quantity": Decimal("1.00")}],
            customer=customer,
        )
        credit = OnCredit.objects.get(sale=credit_sale)
        credit.pay = True
        credit.save(update_fields=["pay"])

        response = self.client.get(f"/ventas/{credit_sale.pk}/editar/")

        self.assertRedirects(response, "/ventas/")


class SaleDeleteTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Almacén")
        self.product = Product.objects.create(
            category=self.category,
            name="Arroz",
            current_price=1000,
            cost_price=700,
            stock_quantity=Decimal("10.00"),
        )
        self.customer = Customer.objects.create(
            name="Juan Pérez",
            phone_number=123456,
            home_address="Calle 1",
        )
        self.sale = create_sale(
            payment_method=Sale.PaymentMethod.CASH,
            items=[{"product": self.product, "quantity": Decimal("2.00")}],
        )
        user = get_user_model().objects.create_user(
            username="staff",
            password="secret",
            is_staff=True,
        )
        self.client.force_login(user)

    def test_delete_sale_returns_stock_and_removes_items(self):
        sale_id = self.sale.pk

        delete_sale(self.sale)

        self.assertFalse(Sale.objects.filter(pk=sale_id).exists())
        self.assertFalse(SaleProduct.objects.filter(sale_id=sale_id).exists())

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("10.00"))

    def test_delete_credit_sale_removes_credit(self):
        credit_sale = create_sale(
            payment_method=Sale.PaymentMethod.CREDIT,
            items=[{"product": self.product, "quantity": Decimal("1.00")}],
            customer=self.customer,
        )

        delete_sale(credit_sale)

        self.assertFalse(OnCredit.objects.filter(sale_id=credit_sale.pk).exists())

    def test_delete_paid_credit_sale_is_rejected(self):
        credit_sale = create_sale(
            payment_method=Sale.PaymentMethod.CREDIT,
            items=[{"product": self.product, "quantity": Decimal("1.00")}],
            customer=self.customer,
        )
        credit = OnCredit.objects.get(sale=credit_sale)
        credit.pay = True
        credit.save(update_fields=["pay"])

        with self.assertRaises(ValidationError):
            delete_sale(credit_sale)

        self.assertTrue(Sale.objects.filter(pk=credit_sale.pk).exists())
        self.assertTrue(OnCredit.objects.filter(sale=credit_sale).exists())

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("7.00"))

    def test_sale_delete_view_deletes_and_redirects(self):
        response = self.client.post(f"/ventas/{self.sale.pk}/borrar/")

        self.assertRedirects(response, "/ventas/")
        self.assertFalse(Sale.objects.filter(pk=self.sale.pk).exists())

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("10.00"))

    def test_sale_delete_view_rejects_get(self):
        response = self.client.get(f"/ventas/{self.sale.pk}/borrar/")

        self.assertEqual(response.status_code, 405)
        self.assertTrue(Sale.objects.filter(pk=self.sale.pk).exists())

    def test_sale_list_shows_delete_button(self):
        response = self.client.get("/ventas/")

        self.assertContains(response, "Borrar")
        self.assertContains(
            response,
            f"/ventas/{self.sale.pk}/borrar/",
        )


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


class ProductOfferTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Verdulería")
        self.product = Product.objects.create(
            category=self.category,
            name="Tomate",
            current_price=300,
            cost_price=200,
            stock_quantity=Decimal("50.00"),
            unit_type=Product.UnitType.KG,
        )

    def test_label_includes_unit_for_kg_products(self):
        offer = ProductOffer.objects.create(
            product=self.product,
            quantity=Decimal("2.00"),
            price=2500,
        )

        self.assertEqual(offer.label, "2 kg x $2500")

    def test_label_without_unit_for_unit_products(self):
        self.product.unit_type = Product.UnitType.UNIT
        self.product.save(update_fields=["unit_type"])
        offer = ProductOffer.objects.create(
            product=self.product,
            quantity=Decimal("4.00"),
            price=1000,
        )

        self.assertEqual(offer.label, "4 x $1000")

    def test_label_keeps_decimals_when_needed(self):
        offer = ProductOffer.objects.create(
            product=self.product,
            quantity=Decimal("1.50"),
            price=800,
        )

        self.assertEqual(offer.label, "1.5 kg x $800")

    def test_same_quantity_twice_is_rejected(self):
        ProductOffer.objects.create(
            product=self.product,
            quantity=Decimal("4.00"),
            price=1000,
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductOffer.objects.create(
                product=self.product,
                quantity=Decimal("4.00"),
                price=1200,
            )

    def test_zero_quantity_is_rejected(self):
        offer = ProductOffer(
            product=self.product,
            quantity=Decimal("0.00"),
            price=1000,
        )

        with self.assertRaises(ValidationError):
            offer.full_clean()

    def test_formset_rejects_duplicate_quantities(self):
        data = {
            "offers-TOTAL_FORMS": "2",
            "offers-INITIAL_FORMS": "0",
            "offers-MIN_NUM_FORMS": "0",
            "offers-MAX_NUM_FORMS": "1000",
            "offers-0-quantity": "4",
            "offers-0-price": "1000",
            "offers-1-quantity": "4",
            "offers-1-price": "1200",
        }

        formset = ProductOfferFormSet(
            data,
            instance=self.product,
            prefix="offers",
        )

        self.assertFalse(formset.is_valid())
        self.assertIn(
            "No podés cargar dos ofertas con la misma cantidad.",
            formset.non_form_errors(),
        )

    def test_product_list_shows_active_offers_only(self):
        ProductOffer.objects.create(
            product=self.product,
            quantity=Decimal("2.00"),
            price=2500,
        )
        ProductOffer.objects.create(
            product=self.product,
            quantity=Decimal("5.00"),
            price=5000,
            is_active=False,
        )
        user = get_user_model().objects.create_user(
            username="staff",
            password="secret",
            is_staff=True,
        )
        self.client.force_login(user)

        response = self.client.get("/productos/")

        self.assertContains(response, "2 kg x $2500")
        self.assertNotContains(response, "5 kg x $5000")

    def test_product_form_renders_offer_formset(self):
        user = get_user_model().objects.create_user(
            username="staff",
            password="secret",
            is_staff=True,
        )
        self.client.force_login(user)

        response = self.client.get("/productos/nuevo/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "offers-TOTAL_FORMS")

    def test_product_create_saves_offers(self):
        user = get_user_model().objects.create_user(
            username="staff",
            password="secret",
            is_staff=True,
        )
        self.client.force_login(user)
        data = {
            "category": self.category.pk,
            "name": "Papa",
            "current_price": "250",
            "cost_price": "150",
            "stock_quantity": "20",
            "unit_type": Product.UnitType.KG,
            "offers-TOTAL_FORMS": "2",
            "offers-INITIAL_FORMS": "0",
            "offers-MIN_NUM_FORMS": "0",
            "offers-MAX_NUM_FORMS": "1000",
            "offers-0-quantity": "2",
            "offers-0-price": "2500",
            "offers-0-is_active": "on",
            "offers-1-quantity": "5",
            "offers-1-price": "5500",
            "offers-1-is_active": "on",
        }

        response = self.client.post("/productos/nuevo/", data)

        self.assertRedirects(response, "/productos/")
        product = Product.objects.get(name="Papa")
        self.assertEqual(product.offers.count(), 2)
        self.assertEqual(
            product.offers.get(quantity=Decimal("2.00")).price,
            2500,
        )


class DashboardReportTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Almacén")
        self.product = Product.objects.create(
            category=self.category,
            name="Arroz",
            current_price=1000,
            cost_price=700,
            stock_quantity=Decimal("100.00"),
        )
        self.other_product = Product.objects.create(
            category=self.category,
            name="Papa",
            current_price=500,
            cost_price=300,
            stock_quantity=Decimal("100.00"),
            unit_type=Product.UnitType.KG,
        )
        user = get_user_model().objects.create_user(
            username="staff",
            password="secret",
            is_staff=True,
        )
        self.client.force_login(user)

    def _at(self, day, hour=12):
        return timezone.make_aware(
            datetime.combine(day, time(hour, 0)),
            timezone.get_current_timezone(),
        )

    def _create_sale_at(self, when, items):
        sale = create_sale(
            payment_method=Sale.PaymentMethod.CASH,
            items=items,
        )
        Sale.objects.filter(pk=sale.pk).update(created_at=when)
        return sale

    def test_weekly_detail_groups_sales_by_day(self):
        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        self._create_sale_at(
            self._at(week_start),
            [{"product": self.product, "quantity": Decimal("2.00")}],
        )
        self._create_sale_at(
            self._at(week_start + timedelta(days=1)),
            [{"product": self.product, "quantity": Decimal("1.00")}],
        )

        report = weekly_sales_detail(weeks=1, today=today)
        week = report["weeks"][0]

        self.assertEqual(week["count"], 2)
        self.assertEqual(week["revenue"], Decimal("3000.00"))
        self.assertEqual(week["days"][0]["revenue"], Decimal("2000.00"))
        self.assertEqual(week["days"][1]["revenue"], Decimal("1000.00"))
        self.assertEqual(week["days"][2]["revenue"], Decimal("0.00"))

    def test_weekly_detail_aggregates_product_quantities(self):
        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        self._create_sale_at(
            self._at(week_start),
            [
                {"product": self.product, "quantity": Decimal("2.00")},
                {"product": self.other_product, "quantity": Decimal("1.50")},
            ],
        )
        self._create_sale_at(
            self._at(week_start, hour=18),
            [{"product": self.product, "quantity": Decimal("3.00")}],
        )

        report = weekly_sales_detail(weeks=1, today=today)
        products = report["weeks"][0]["days"][0]["products"]

        self.assertEqual(
            products,
            [
                {"name": "Arroz", "quantity_display": "5"},
                {"name": "Papa", "quantity_display": "1.5 kg"},
            ],
        )

    def test_weekly_detail_includes_empty_days_and_weeks(self):
        today = timezone.localdate()

        report = weekly_sales_detail(weeks=2, today=today)

        self.assertEqual(len(report["weeks"]), 2)
        self.assertEqual(len(report["weeks"][0]["days"]), 7)
        self.assertEqual(report["total_count"], 0)
        self.assertEqual(report["total_revenue"], Decimal("0.00"))
        self.assertTrue(
            all(
                day["revenue"] == Decimal("0.00")
                for week in report["weeks"]
                for day in week["days"]
            )
        )

    def test_home_view_shows_summary_and_detail(self):
        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        self._create_sale_at(
            self._at(week_start),
            [{"product": self.product, "quantity": Decimal("2.00")}],
        )

        response = self.client.get("/")

        self.assertContains(response, "Resumen semanal")
        self.assertContains(response, "Detalle diario")
        self.assertContains(response, "Arroz × 2")
        self.assertContains(response, "$2000,00")

    def test_home_view_shows_empty_message_without_sales(self):
        response = self.client.get("/")

        self.assertContains(response, "Todavía no hay ventas registradas")
