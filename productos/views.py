import json
from decimal import Decimal
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404
from django.views.decorators.http import require_POST
from .models import Producto, Cupon, Pedido, ItemPedido, ConfiguracionTienda
from django.db.models import F

def catalogo(request):
    config = ConfiguracionTienda.obtener()
    categoria_actual = request.GET.get('categoria', '')
    busqueda = request.GET.get('q', '').strip()
    orden = request.GET.get('orden', 'recientes')
    talle_actual = request.GET.get('talle', '').strip()

    orden_talles = ['XS', 'S', 'M', 'L', 'XL', 'XXL', 'ÚNICO']
    talles_set = set()
    for p in Producto.objects.filter(activo=True, stock__gt=0):
        st = p.stock_talles.filter(stock__gt=0)
        if st.exists():
            for t in st:
                talles_set.add(t.talle.strip().upper())
        else:
            for t in p.talles.split(','):
                limpio = t.strip().upper()
                if limpio and limpio != 'SIN STOCK':
                    talles_set.add(limpio)
    talles_disponibles = sorted(
        talles_set,
        key=lambda x: (orden_talles.index(x) if x in orden_talles else 99, x)
    )

    prendas = Producto.objects.filter(activo=True)

    if categoria_actual:
        prendas = prendas.filter(categoria=categoria_actual)
    if busqueda:
        prendas = prendas.filter(nombre__icontains=busqueda)
    if orden == 'ofertas':
        prendas = prendas.filter(descuento__gt=0)

    if talle_actual:
        talle_buscado = talle_actual.upper()
        prendas_filtradas = []
        for p in prendas:
            st = p.stock_talles.filter(stock__gt=0)
            if st.exists():
                if any(t.talle.strip().upper() == talle_buscado for t in st):
                    prendas_filtradas.append(p)
            elif p.stock > 0:
                lista_t = [t.strip().upper() for t in p.talles.split(',') if t.strip()]
                if talle_buscado in lista_t:
                    prendas_filtradas.append(p)
        prendas = prendas_filtradas

    if orden == 'menor':
        prendas = sorted(prendas, key=lambda p: p.precio_final)
    elif orden == 'mayor':
        prendas = sorted(prendas, key=lambda p: p.precio_final, reverse=True)
    elif orden == 'ofertas':
        prendas = sorted(prendas, key=lambda p: (p.descuento, p.creado), reverse=True)
    else:
        prendas = sorted(prendas, key=lambda p: p.creado, reverse=True)

    sin_filtros = not categoria_actual and not busqueda and not talle_actual and orden == 'recientes'
    destacadas = (
        Producto.objects.filter(activo=True, destacado=True, stock__gt=0).order_by('-creado')[:4]
        if sin_filtros else []
    )

    contexto = {
        'config': config,
        'prendas': prendas,
        'destacadas': destacadas,
        'categorias': Producto.CATEGORIAS,
        'categoria_actual': categoria_actual,
        'busqueda': busqueda,
        'orden': orden,
        'talles_disponibles': talles_disponibles,
        'talle_actual': talle_actual.upper(),
    }
    return render(request, 'productos/catalogo.html', contexto)

def detalle_producto(request, pk):
    config = ConfiguracionTienda.obtener()
    prenda = get_object_or_404(Producto, pk=pk, activo=True)

    stock_talles = prenda.stock_talles.all()
    if stock_talles.exists():
        talles_info = [{'nombre': t.talle, 'stock': t.stock} for t in stock_talles]
    else:
        lista_talles = [t.strip() for t in prenda.talles.split(',') if t.strip()]
        talles_info = [{'nombre': t, 'stock': prenda.stock} for t in lista_talles]

    relacionados = Producto.objects.filter(
        activo=True, categoria=prenda.categoria
    ).exclude(pk=prenda.pk)[:4]

    contexto = {
        'config': config,
        'prenda': prenda,
        'talles_info': talles_info,
        'relacionados': relacionados,
    }
    return render(request, 'productos/detalle.html', contexto)

# validar cupon desde el carrito
def validar_cupon(request):
    codigo = (request.GET.get('codigo') or '').strip().upper()
    if not codigo:
        return JsonResponse({'ok': False, 'error': 'Ingresá un código.'})
    cupon = Cupon.objects.filter(codigo__iexact=codigo, activo=True).first()
    if not cupon:
        return JsonResponse({'ok': False, 'error': 'Cupón inválido o inactivo.'})
    return JsonResponse({'ok': True, 'codigo': cupon.codigo, 'descuento': cupon.descuento})

@require_POST
def crear_pedido(request):
    try:
        datos = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Datos inválidos'}, status=400)

    items = datos.get('items', [])
    if not items:
        return JsonResponse({'ok': False, 'error': 'El carrito está vacío'}, status=400)

    config = ConfiguracionTienda.obtener()
    nombre = (datos.get('nombre') or '').strip() or 'Cliente sin nombre'
    entrega = (datos.get('entrega') or 'Retiro en local').strip()
    pago = (datos.get('pago') or 'Transferencia').strip()
    codigo_cupon = (datos.get('cupon') or '').strip().upper()
    cupon_obj = Cupon.objects.filter(codigo__iexact=codigo_cupon, activo=True).first() if codigo_cupon else None

    pedido = Pedido.objects.create(
        cliente_nombre=nombre,
        entrega=entrega,
        medio_pago=pago,
        cupon_usado=cupon_obj.codigo if cupon_obj else '',
        estado='PENDIENTE',
        total=0,
    )

    subtotal = Decimal('0')
    for item in items:
        cantidad = max(1, int(item.get('cantidad', 1)))
        talle = str(item.get('talle', 'Único'))[:50]
        producto = Producto.objects.filter(pk=item.get('id')).first()

        if producto:
            precio_unit = Decimal(str(producto.precio_final))
            nombre_prod = producto.nombre
        else:
            precio_unit = Decimal(str(item.get('precio', 0)))
            nombre_prod = str(item.get('nombre', 'Prenda'))[:150]

        ItemPedido.objects.create(
            pedido=pedido,
            producto=producto,
            nombre_producto=nombre_prod,
            talle=talle,
            cantidad=cantidad,
            precio_unitario=precio_unit,
        )
        subtotal += precio_unit * cantidad

    total_calculado = subtotal

# aplicar cupon si sigue activo y desactivarlo al instante si es de 1 solo uso
    if cupon_obj and cupon_obj.descuento > 0:
        if cupon_obj.un_solo_uso:
            canjeado = Cupon.objects.filter(pk=cupon_obj.pk, activo=True).update(
                activo=False,
                veces_usado=F('veces_usado') + 1
            )
        else:
            canjeado = Cupon.objects.filter(pk=cupon_obj.pk, activo=True).update(
                veces_usado=F('veces_usado') + 1
            )

        if canjeado:
            monto_cupon = Decimal(str(round(float(subtotal) * cupon_obj.descuento / 100)))
            total_calculado = subtotal - monto_cupon
        else:
            pedido.cupon_usado = ''
            pedido.save(update_fields=['cupon_usado'])

    # aplicar descuento por transferencia
    if pago == 'Transferencia' and config.descuento_transferencia > 0:
        factor = (100 - config.descuento_transferencia) / 100
        total_calculado = Decimal(str(round(float(total_calculado) * factor)))

    # sumar costo de envio si corresponde
    es_envio = entrega.startswith('Envío')
    envio_gratis = config.envio_gratis_desde > 0 and subtotal >= Decimal(str(config.envio_gratis_desde))
    if es_envio and config.costo_envio > 0 and not envio_gratis:
        total_calculado += Decimal(str(config.costo_envio))

    pedido.total = total_calculado
    pedido.save(update_fields=['total'])

    return JsonResponse({'ok': True, 'pedido_id': pedido.pk})

@staff_member_required
def comprobante_pedido(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk)
    config = ConfiguracionTienda.obtener()

    items_detalle = []
    for item in pedido.items.all():
        sub = round(float(item.precio_unitario) * item.cantidad)
        items_detalle.append({
            'nombre': item.nombre_producto,
            'talle': item.talle,
            'cantidad': item.cantidad,
            'subtotal_fmt': f"{sub:,}".replace(",", "."),
        })

    return render(request, 'productos/comprobante.html', {
        'pedido': pedido,
        'config': config,
        'items_detalle': items_detalle,
    })
# consulta publica de estado de pedido
def seguimiento_pedido(request):
    config = ConfiguracionTienda.obtener()
    numero_buscado = (request.GET.get('pedido') or '').strip().lstrip('#')
    nombre_buscado = (request.GET.get('nombre') or '').strip()
    pedido = None
    error = ''

    if numero_buscado or nombre_buscado:
        if not numero_buscado.isdigit() or not nombre_buscado:
            error = 'Completá el número de pedido y tu nombre para consultar.'
        else:
            pedido = Pedido.objects.prefetch_related('items').filter(
                pk=int(numero_buscado),
                cliente_nombre__icontains=nombre_buscado
            ).first()
            if not pedido:
                error = 'No encontramos ningún pedido con ese número y nombre. Verificá los datos.'

    return render(request, 'productos/seguimiento.html', {
        'config': config,
        'pedido': pedido,
        'error': error,
        'numero_buscado': numero_buscado,
        'nombre_buscado': nombre_buscado,
    })