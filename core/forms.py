from decimal import Decimal

from django import forms
from django.forms import formset_factory

from .models import Customer, Product, Sale, WasteRecord


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "category",
            "name",
            "current_price",
            "cost_price",
            "stock_quantity",
            "unit_type",
        ]
        labels = {
            "category": "Categoría",
            "name": "Nombre",
            "current_price": "Precio de venta",
            "cost_price": "Precio de costo",
            "stock_quantity": "Stock",
            "unit_type": "Unidad",
        }


class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ["name", "phone_number", "home_address"]
        labels = {
            "name": "Nombre",
            "phone_number": "Teléfono",
            "home_address": "Dirección",
        }


class WasteRecordForm(forms.ModelForm):
    class Meta:
        model = WasteRecord
        fields = ["product", "quantity", "reason"]
        labels = {
            "product": "Producto",
            "quantity": "Cantidad",
            "reason": "Motivo",
        }


class SaleForm(forms.ModelForm):
    customer = forms.ModelChoiceField(
        queryset=Customer.objects.all(),
        required=False,
        label="Cliente (solo para fiado)",
        empty_label="---------",
    )

    class Meta:
        model = Sale
        fields = ["payment_method"]
        labels = {"payment_method": "Forma de pago"}

    def clean(self):
        cleaned = super().clean()
        payment_method = cleaned.get("payment_method")
        customer = cleaned.get("customer")

        if payment_method == Sale.PaymentMethod.CREDIT and customer is None:
            self.add_error(
                "customer",
                "Seleccioná un cliente para una venta fiada.",
            )

        if payment_method and payment_method != Sale.PaymentMethod.CREDIT:
            cleaned["customer"] = None

        return cleaned


class SaleItemForm(forms.Form):
    product = forms.ModelChoiceField(
        queryset=Product.objects.order_by("name"),
        label="Producto",
    )
    quantity = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=10,
        decimal_places=2,
        label="Cantidad",
    )
    unit_price = forms.IntegerField(
        min_value=0,
        required=False,
        label="Precio unitario",
        help_text="Si se deja vacío se usa el precio actual del producto.",
    )
    unit_type = forms.ChoiceField(
        choices=Product.UnitType.choices,
        required=False,
        label="Unidad",
    )


class BaseSaleItemFormSet(forms.BaseFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return

        items = [
            form.cleaned_data
            for form in self.forms
            if form.cleaned_data and not form.cleaned_data.get("DELETE")
        ]
        if not items:
            raise forms.ValidationError("Agregá al menos un producto a la venta.")


SaleItemFormSet = formset_factory(
    SaleItemForm,
    formset=BaseSaleItemFormSet,
    extra=3,
    can_delete=True,
)
