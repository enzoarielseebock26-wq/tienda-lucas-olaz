import json
from datetime import timedelta
from django.utils import timezone
from .models import Producto, Pedido


def admin_dashboard_stats(request):
    # calcular metricas solo cuando se entra a la portada del admin
    if request.path != '/admin/':
        return {}

    ahora = timezone.localtime(timezone.now())
    hoy = ahora.date()
    inicio_mes = hoy.replace(day=1)

    estados_cobrados = ('PAGADO', 'ENTREGADO')

    ventas_hoy = sum(
        float(p.total) for p in Pedido.objects.filter(
            estado__in=estados_cobrados, creado__date=hoy
        )
    )
    ventas_mes = sum(
        float(p.total) for p in Pedido.objects.filter(
            estado__in=estados_cobrados, creado__date__gte=inicio_mes
        )
    )
    pendientes_count = Pedido.objects.filter(estado='PENDIENTE').count()
    productos_activos = Producto.objects.filter(activo=True).count()

    # datos de los ultimos 7 dias para el grafico interactivo
    dias_nombres = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
    etiquetas = []
    montos_7d = []
    cantidades_7d = []

    for i in range(6, -1, -1):
        dia = hoy - timedelta(days=i)
        etiquetas.append(f"{dias_nombres[dia.weekday()]} {dia.strftime('%d/%m')}")
        pedidos_dia = Pedido.objects.filter(creado__date=dia).exclude(estado='CANCELADO')
        montos_7d.append(round(sum(float(p.total) for p in pedidos_dia if p.estado in estados_cobrados)))
        cantidades_7d.append(pedidos_dia.count())

    ultimos_pedidos = Pedido.objects.prefetch_related('items').order_by('-creado')[:8]
    stock_bajo = Producto.objects.filter(activo=True, stock__lte=2).order_by('stock', 'nombre')[:6]

    return {
        'dash': {
            'ventas_hoy': f"{round(ventas_hoy):,}".replace(",", "."),
            'ventas_mes': f"{round(ventas_mes):,}".replace(",", "."),
            'pendientes_count': pendientes_count,
            'productos_activos': productos_activos,
            'chart_labels': json.dumps(etiquetas),
            'chart_montos': json.dumps(montos_7d),
            'chart_cantidades': json.dumps(cantidades_7d),
            'ultimos_pedidos': ultimos_pedidos,
            'stock_bajo': stock_bajo,
        }
    }