from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("productos/", views.product_list, name="product_list"),
    path("productos/nuevo/", views.product_create, name="product_create"),
    path("productos/<int:pk>/editar/", views.product_update, name="product_update"),
    path("ventas/", views.sale_list, name="sale_list"),
    path("ventas/nueva/", views.sale_create, name="sale_create"),
    path("ventas/<int:pk>/editar/", views.sale_update, name="sale_update"),
    path("ventas/<int:pk>/borrar/", views.sale_delete, name="sale_delete"),
    path("mermas/", views.waste_list, name="waste_list"),
    path("mermas/nueva/", views.waste_create, name="waste_create"),
    path("clientes/", views.customer_list, name="customer_list"),
    path("clientes/nuevo/", views.customer_create, name="customer_create"),
    path("creditos/", views.credit_list, name="credit_list"),
    path("creditos/<int:pk>/pagar/", views.credit_mark_paid, name="credit_mark_paid"),
]
