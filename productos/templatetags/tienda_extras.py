from django import template

register = template.Library()


@register.filter
def cuota(precio, cantidad):
    try:
        cant = int(cantidad)
        if cant <= 0:
            return ""
        valor = round(float(precio) / cant)
        return f"{valor:,}".replace(",", ".")
    except (ValueError, TypeError, ZeroDivisionError):
        return ""