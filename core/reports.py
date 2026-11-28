from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.utils import timezone

from .models import Product, Sale

DEFAULT_WEEKS = 8
DAY_NAMES = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")


def _week_bounds(start):
    tz = timezone.get_current_timezone()
    return (
        timezone.make_aware(datetime.combine(start, time.min), tz),
        timezone.make_aware(
            datetime.combine(start + timedelta(days=7), time.min),
            tz,
        ),
    )


def _week_label(start, end):
    if start.year == end.year:
        return f"{start:%d/%m} al {end:%d/%m}"
    return f"{start:%d/%m/%Y} al {end:%d/%m/%Y}"


def _quantity_display(quantity, unit_type):
    text = f"{quantity:f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if unit_type == Product.UnitType.KG:
        text = f"{text} kg"
    elif unit_type == Product.UnitType.LITER:
        text = f"{text} L"
    return text


def weekly_sales_detail(weeks=DEFAULT_WEEKS, today=None):
    """Devuelve el resumen semanal y el detalle diario de las ventas."""
    today = today or timezone.localdate()
    current_week_start = today - timedelta(days=today.weekday())

    result = {
        "weeks": [],
        "total_count": 0,
        "total_revenue": Decimal("0.00"),
    }

    for offset in range(weeks):
        start = current_week_start - timedelta(weeks=offset)
        end = start + timedelta(days=6)
        start_dt, end_dt = _week_bounds(start)

        days = [
            {
                "date": start + timedelta(days=index),
                "label": f"{DAY_NAMES[index]} {start + timedelta(days=index):%d/%m}",
                "count": 0,
                "revenue": Decimal("0.00"),
                "products": defaultdict(Decimal),
            }
            for index in range(7)
        ]
        days_by_date = {day["date"]: day for day in days}

        week_count = 0
        week_revenue = Decimal("0.00")
        sales = Sale.objects.filter(
            created_at__gte=start_dt,
            created_at__lt=end_dt,
        ).prefetch_related("items__product")

        for sale in sales:
            local_date = timezone.localtime(sale.created_at).date()
            day = days_by_date.get(local_date)
            if day is None:
                continue

            week_count += 1
            week_revenue += sale.total_price
            day["count"] += 1
            day["revenue"] += sale.total_price

            for item in sale.items.all():
                key = (item.product.name, item.unit_type)
                day["products"][key] += item.quantity

        for day in days:
            day["products"] = [
                {
                    "name": name,
                    "quantity_display": _quantity_display(quantity, unit_type),
                }
                for (name, unit_type), quantity in sorted(day["products"].items())
            ]

        result["weeks"].append(
            {
                "start": start,
                "end": end,
                "label": _week_label(start, end),
                "is_current": offset == 0,
                "count": week_count,
                "revenue": week_revenue,
                "days": days,
            }
        )
        result["total_count"] += week_count
        result["total_revenue"] += week_revenue

    return result
