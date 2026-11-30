from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from productos.views import (
    catalogo, detalle_producto, crear_pedido,
    comprobante_pedido, validar_cupon, seguimiento_pedido
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', catalogo, name='catalogo'),
    path('prenda/<int:pk>/', detalle_producto, name='detalle_producto'),
    path('seguimiento/', seguimiento_pedido, name='seguimiento_pedido'),
    path('api/pedidos/crear/', crear_pedido, name='crear_pedido'),
    path('api/cupon/validar/', validar_cupon, name='validar_cupon'),
    path('comprobante/<int:pk>/', comprobante_pedido, name='comprobante_pedido'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)