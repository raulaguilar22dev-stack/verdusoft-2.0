# Verdusoft

Sistema de gestión para una verdulería. Permite administrar productos y ofertas,
registrar ventas (efectivo, transferencia o fiado), controlar stock, cargar mermas
y llevar la cuenta de los fiados por cliente.

## Stack

- Python 3.11+
- Django 5.2
- SQLite (base de datos de desarrollo)
- [uv](https://docs.astral.sh/uv/) para el manejo del entorno y dependencias
- Ruff para linting y el runner de tests de Django

## Requisitos

- Python 3.11 o superior
- uv instalado

## Puesta en marcha

```bash
# Instalar dependencias y crear el entorno virtual
uv sync

# Aplicar migraciones
uv run python manage.py migrate

# Crear un usuario administrador
uv run python manage.py createsuperuser

# Levantar el servidor de desarrollo
uv run python manage.py runserver
```

La aplicación queda disponible en <http://127.0.0.1:8000/> y el panel de
administración de Django en <http://127.0.0.1:8000/admin/>.

> Todas las vistas requieren un usuario con permisos de staff (`is_staff`), por eso
> es necesario crear un superusuario antes de entrar.

## Funcionalidades

- **Productos**: alta y edición con categoría, precio de venta, precio de costo,
  stock y unidad (unidad, kilogramo o litro). Cada producto puede tener ofertas
  por cantidad (por ejemplo, `3 x $1000`).
- **Ventas**: registro de ventas con múltiples productos, descuento automático de
  stock, cálculo del total y edición/borrado con devolución de stock.
- **Mermas**: registro de pérdidas con motivo, descontando stock del producto.
- **Clientes y fiados**: ventas a crédito asociadas a un cliente, con estado
  pendiente/pagado.
- **Panel**: resumen de ventas de las últimas 8 semanas con detalle diario y
  productos vendidos.

## Estructura del proyecto

```
.
├── config/              # Configuración del proyecto Django (settings, urls, wsgi/asgi)
├── core/                # Aplicación principal
│   ├── models.py        # Category, Product, ProductOffer, Sale, SaleProduct,
│   │                    # WasteRecord, Customer, OnCredit
│   ├── views.py         # Vistas del panel
│   ├── forms.py         # Formularios y formsets
│   ├── services.py      # Lógica de negocio (ventas, stock, mermas)
│   ├── reports.py       # Reporte semanal de ventas
│   ├── admin.py         # Registro de modelos en el admin
│   ├── templates/       # Templates HTML
│   ├── static/          # CSS y JS
│   └── tests.py         # Tests
├── src/verdusoft/       # Paquete instalable del proyecto
├── diagrama.Mermaid     # Diagrama entidad-relación
├── manage.py
└── pyproject.toml
```

## Rutas principales

| Ruta                        | Descripción                     |
| --------------------------- | ------------------------------- |
| `/`                         | Panel con resumen de ventas     |
| `/productos/`               | Listado de productos            |
| `/productos/nuevo/`         | Alta de producto                |
| `/ventas/`                  | Listado de ventas               |
| `/ventas/nueva/`            | Registrar venta                 |
| `/mermas/`                  | Listado de mermas               |
| `/clientes/`                | Listado de clientes             |
| `/creditos/`                | Fiados pendientes y pagados     |

## Tests

```bash
uv run python manage.py test
```

## Linting

```bash
uv run ruff check .
```
