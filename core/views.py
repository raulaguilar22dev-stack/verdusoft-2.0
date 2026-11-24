from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import (
    CustomerForm,
    ProductForm,
    SaleForm,
    SaleItemFormSet,
    WasteRecordForm,
)
from .models import Customer, OnCredit, Product, Sale, WasteRecord
from .services import create_sale, register_waste


@staff_member_required
def home(request):
    return render(request, "core/home.html")


@staff_member_required
def product_list(request):
    products = Product.objects.select_related("category")
    return render(request, "core/product_list.html", {"products": products})


@staff_member_required
def product_create(request):
    form = ProductForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Producto creado correctamente.")
        return redirect("core:product_list")
    return render(
        request,
        "core/product_form.html",
        {"form": form, "title": "Nuevo producto"},
    )


@staff_member_required
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, instance=product)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Producto actualizado correctamente.")
        return redirect("core:product_list")
    return render(
        request,
        "core/product_form.html",
        {"form": form, "title": "Editar producto", "product": product},
    )


@staff_member_required
def sale_list(request):
    sales = Sale.objects.select_related("credit__customer")
    return render(request, "core/sale_list.html", {"sales": sales})


@staff_member_required
def sale_create(request):
    form = SaleForm(request.POST or None)
    formset = SaleItemFormSet(request.POST or None, prefix="items")

    if request.method == "POST" and form.is_valid() and formset.is_valid():
        items = []
        for item_form in formset.forms:
            data = item_form.cleaned_data
            if not data or data.get("DELETE"):
                continue
            product = data.get("product")
            if product is None:
                continue
            items.append(
                {
                    "product": product,
                    "quantity": data["quantity"],
                    "unit_price": data.get("unit_price"),
                    "unit_type": data.get("unit_type") or product.unit_type,
                }
            )

        try:
            create_sale(
                payment_method=form.cleaned_data["payment_method"],
                items=items,
                customer=form.cleaned_data.get("customer"),
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, "Venta registrada correctamente.")
            return redirect("core:sale_list")

    return render(
        request,
        "core/sale_form.html",
        {"form": form, "formset": formset, "title": "Nueva venta"},
    )


@staff_member_required
def waste_list(request):
    wastes = WasteRecord.objects.select_related("product")
    return render(request, "core/waste_list.html", {"wastes": wastes})


@staff_member_required
def waste_create(request):
    form = WasteRecordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            register_waste(
                product=form.cleaned_data["product"],
                quantity=form.cleaned_data["quantity"],
                reason=form.cleaned_data["reason"],
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, "Merma registrada correctamente.")
            return redirect("core:waste_list")
    return render(
        request,
        "core/waste_form.html",
        {"form": form, "title": "Nueva merma"},
    )


@staff_member_required
def customer_list(request):
    customers = Customer.objects.all()
    return render(request, "core/customer_list.html", {"customers": customers})


@staff_member_required
def customer_create(request):
    form = CustomerForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Cliente creado correctamente.")
        return redirect("core:customer_list")
    return render(
        request,
        "core/customer_form.html",
        {"form": form, "title": "Nuevo cliente"},
    )


@staff_member_required
def credit_list(request):
    credits = OnCredit.objects.select_related("customer", "sale")
    return render(request, "core/credit_list.html", {"credits": credits})


@staff_member_required
@require_POST
def credit_mark_paid(request, pk):
    credit = get_object_or_404(OnCredit, pk=pk)
    if not credit.pay:
        credit.pay = True
        credit.save(update_fields=["pay"])
        messages.success(request, "Fiado marcado como pagado.")
    return redirect("core:credit_list")
