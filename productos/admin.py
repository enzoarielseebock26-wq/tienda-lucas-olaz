import csv
from django.contrib import admin
from django.http import HttpResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from .models import Producto, TalleProducto, ImagenProducto, Cupon, Pedido, ItemPedido, ConfiguracionTienda

admin.site.site_header = "Panel de Gestión — Lucas Olaz"
admin.site.site_title = "Lucas Olaz"
admin.site.index_title = "Administración de la Tienda"

def sincronizar_stock_producto(producto):
    talles = producto.stock_talles.all()
    if talles.exists():
        producto.stock = sum(t.stock for t in talles)
        disponibles = [t.talle for t in talles if t.stock > 0]
        producto.talles = ", ".join(disponibles) if disponibles else "Sin stock"
        producto.save(update_fields=['stock', 'talles'])

def descontar_stock_pedido(pedido):
    for item in pedido.items.all():
        if item.producto:
            talle_limpio = item.talle.strip()
            talle_obj = TalleProducto.objects.filter(
                producto=item.producto,
                talle__iexact=talle_limpio
            ).first()
            if talle_obj:
                talle_obj.stock = max(0, talle_obj.stock - item.cantidad)
                talle_obj.save(update_fields=['stock'])
                sincronizar_stock_producto(item.producto)
            else:
                item.producto.stock = max(0, item.producto.stock - item.cantidad)
                item.producto.save(update_fields=['stock'])

def devolver_stock_pedido(pedido):
    for item in pedido.items.all():
        if item.producto:
            talle_limpio = item.talle.strip()
            talle_obj = TalleProducto.objects.filter(
                producto=item.producto,
                talle__iexact=talle_limpio
            ).first()
            if talle_obj:
                talle_obj.stock += item.cantidad
                talle_obj.save(update_fields=['stock'])
                sincronizar_stock_producto(item.producto)
            else:
                item.producto.stock += item.cantidad
                item.producto.save(update_fields=['stock'])

class TalleProductoInline(admin.TabularInline):
    model = TalleProducto
    extra = 4

class ImagenProductoInline(admin.TabularInline):
    model = ImagenProducto
    extra = 3

@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'categoria', 'precio', 'descuento', 'talles', 'stock', 'destacado', 'activo')
    list_filter = ('categoria', 'destacado', 'activo')
    search_fields = ('nombre', 'descripcion')
    list_editable = ('categoria', 'precio', 'descuento', 'stock', 'destacado', 'activo')
    inlines = [TalleProductoInline, ImagenProductoInline]

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        sincronizar_stock_producto(form.instance)


@admin.register(Cupon)
class CuponAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'descuento', 'un_solo_uso', 'veces_usado', 'activo')
    list_editable = ('descuento', 'un_solo_uso', 'activo')
    readonly_fields = ('veces_usado',)
    search_fields = ('codigo',)

class ItemPedidoInline(admin.TabularInline):
    model = ItemPedido
    extra = 0
    readonly_fields = ('ver_foto', 'producto', 'nombre_producto', 'talle', 'cantidad', 'precio_unitario')
    can_delete = False

    @admin.display(description='Foto')
    def ver_foto(self, obj):
        img_url = ''
        if obj.producto:
            if obj.producto.imagen:
                img_url = obj.producto.imagen.url
            else:
                primera = obj.producto.imagenes.first()
                if primera:
                    img_url = primera.imagen.url
        if img_url:
            return format_html(
                '<img src="{}" style="width:42px;height:52px;object-fit:cover;border-radius:6px;">',
                img_url
            )
        return "-"

@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ('id', 'cliente_nombre', 'prendas_compradas', 'entrega', 'medio_pago', 'cupon_usado', 'total_formateado_admin', 'estado', 'creado', 'ver_comprobante')
    list_filter = ('estado', 'medio_pago', 'entrega', 'creado')
    search_fields = ('id', 'cliente_nombre', 'cupon_usado', 'items__nombre_producto')
    list_editable = ('estado',)
    readonly_fields = ('creado', 'total', 'cupon_usado')
    inlines = [ItemPedidoInline]
    actions = ['confirmar_pago_y_descontar_stock', 'ver_resumen_caja', 'exportar_pedidos_excel']

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('items__producto__imagenes')

    # mostrar foto, cantidad, nombre y talle de cada prenda comprada
    @admin.display(description='Prendas')
    def prendas_compradas(self, obj):
        items = obj.items.all()
        if not items:
            return "-"
        filas = []
        for item in items:
            img_url = ''
            if item.producto:
                if item.producto.imagen:
                    img_url = item.producto.imagen.url
                else:
                    primera = item.producto.imagenes.first()
                    if primera:
                        img_url = primera.imagen.url
            if img_url:
                filas.append(format_html(
                    '<div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">'
                    '<img src="{}" style="width:28px;height:34px;object-fit:cover;border-radius:4px;border:1px solid #e5e5e5;flex-shrink:0;">'
                    '<span><strong>{}x</strong> {} <span style="color:#666;">({})</span></span>'
                    '</div>',
                    img_url, item.cantidad, item.nombre_producto, item.talle
                ))
            else:
                filas.append(format_html(
                    '<div style="margin-bottom:4px;"><strong>{}x</strong> {} <span style="color:#666;">({})</span></div>',
                    item.cantidad, item.nombre_producto, item.talle
                ))
        return format_html_join('', '{}', ((f,) for f in filas))

    @admin.display(description='Total')
    def total_formateado_admin(self, obj):
        return f"${obj.total_formateado}"

    @admin.display(description='Comprobante')
    def ver_comprobante(self, obj):
        url = reverse('comprobante_pedido', args=[obj.pk])
        return format_html(
            '<a href="{}" target="_blank" style="background:#171717;color:#fff;padding:4px 10px;border-radius:999px;font-size:11px;font-weight:700;text-decoration:none;white-space:nowrap;">Ver / PDF</a>',
            url
        )

    def save_model(self, request, obj, form, change):
        if change:
            anterior = Pedido.objects.filter(pk=obj.pk).first()
            estados_venta = ('PAGADO', 'ENTREGADO')
            if anterior and anterior.estado not in estados_venta and obj.estado in estados_venta:
                descontar_stock_pedido(obj)
            elif anterior and anterior.estado in estados_venta and obj.estado == 'CANCELADO':
                devolver_stock_pedido(obj)
        super().save_model(request, obj, form, change)

    @admin.action(description='Marcar como Pagado y descontar stock')
    def confirmar_pago_y_descontar_stock(self, request, queryset):
        actualizados = 0
        for pedido in queryset:
            if pedido.estado not in ('PAGADO', 'ENTREGADO'):
                descontar_stock_pedido(pedido)
                pedido.estado = 'PAGADO'
                pedido.save(update_fields=['estado'])
                actualizados += 1
        self.message_user(request, f"{actualizados} pedido(s) marcados como Pagado con stock actualizado.")

    @admin.action(description='Ver resumen de caja (sumar seleccionados)')
    def ver_resumen_caja(self, request, queryset):
        cobrado = sum(float(p.total) for p in queryset if p.estado in ('PAGADO', 'ENTREGADO'))
        pendiente = sum(float(p.total) for p in queryset if p.estado == 'PENDIENTE')
        cobrado_fmt = f"{round(cobrado):,}".replace(",", ".")
        pendiente_fmt = f"{round(pendiente):,}".replace(",", ".")
        self.message_user(
            request,
            f"Resumen ({queryset.count()} pedidos) — Cobrado (Pagado/Entregado): ${cobrado_fmt} | Pendiente: ${pendiente_fmt}"
        )

    @admin.action(description='Exportar pedidos seleccionados a Excel (CSV)')
    def exportar_pedidos_excel(self, request, queryset):
        respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
        respuesta['Content-Disposition'] = 'attachment; filename="pedidos_lucas_olaz.csv"'
        respuesta.write('\ufeff')

        writer = csv.writer(respuesta, delimiter=';')
        writer.writerow(['Pedido #', 'Fecha', 'Cliente', 'Entrega', 'Medio de pago', 'Cupón', 'Estado', 'Prendas', 'Total'])

        for pedido in queryset:
            fecha = timezone.localtime(pedido.creado).strftime('%d/%m/%Y %H:%M')
            prendas = " | ".join(
                f"{i.cantidad}x {i.nombre_producto} ({i.talle})" for i in pedido.items.all()
            )
            writer.writerow([
                pedido.pk,
                fecha,
                pedido.cliente_nombre,
                pedido.entrega,
                pedido.medio_pago,
                pedido.cupon_usado,
                pedido.get_estado_display(),
                prendas,
                round(float(pedido.total))
            ])
        return respuesta


@admin.register(ConfiguracionTienda)
class ConfiguracionTiendaAdmin(admin.ModelAdmin):
    list_display = ('whatsapp', 'instagram', 'descuento_transferencia', 'oferta_flash_fin', 'costo_envio')
    fieldsets = (
        ('Marca y Portada', {
            'fields': ('logo', 'imagen_portada', 'portada_etiqueta', 'portada_titulo', 'portada_subtitulo')
        }),
        ('Oferta Flash (Cuenta Regresiva)', {
            'fields': ('oferta_flash_texto', 'oferta_flash_fin')
        }),
       ('Contacto y Redes', {
            'fields': ('whatsapp', 'instagram', 'facebook')
        }),
     ('Pagos y Promociones', {
            'fields': ('barra_anuncios', 'descuento_transferencia', 'cuotas_sin_interes', 'alias_transferencia', 'titular_cuenta')
        }),
        ('Envíos', {
            'fields': ('costo_envio', 'envio_gratis_desde')
        }),
    )

    def has_add_permission(self, request):
        return not ConfiguracionTienda.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False