from datetime import timedelta
from django.db import models
from django.core.validators import MaxValueValidator
from django.utils import timezone


class Producto(models.Model):
    CATEGORIAS = [
        ('FEMENINA', 'Indumentaria Femenina'),
        ('VESTIDOS', 'Vestidos y Monos'),
        ('TOPS', 'Tops, Blusas y Remeras'),
        ('SASTRERIA', 'Blazers y Sastrería'),
        ('PANTALONES', 'Pantalones, Jeans y Polleras'),
        ('BUZOS', 'Buzos, Sweaters y Camperas'),
        ('UNISEX', 'Básicos Unisex'),
        ('VINTAGE', 'Selección Vintage ✦'),
        ('ACCESORIOS', 'Accesorios y Carteras'),
    ]

    nombre = models.CharField(max_length=150)
    categoria = models.CharField(max_length=20, choices=CATEGORIAS, default='FEMENINA')
    descripcion = models.TextField(blank=True)
    precio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Escribí el número sin puntos (ej: 15000). En la tienda se muestra como $15.000."
    )
    descuento = models.PositiveIntegerField(
        default=0,
        validators=[MaxValueValidator(99)],
        verbose_name="Descuento (% OFF)",
        help_text="Ej: 20 para 20% OFF. Dejá en 0 si no tiene oferta."
    )
    talles = models.CharField(max_length=100, blank=True, help_text="Se completa solo si cargás el stock por talle abajo")
    stock = models.PositiveIntegerField(default=0)
    imagen = models.ImageField(upload_to='prendas/', blank=True, null=True)
    activo = models.BooleanField(default=True)
    destacado = models.BooleanField(default=False, verbose_name="Destacada")
    creado = models.DateTimeField(auto_now_add=True)

    @property
    def precio_final(self):
        if self.descuento > 0:
            return round(float(self.precio) * (100 - self.descuento) / 100)
        return round(float(self.precio))

    @property
    def precio_formateado(self):
        return f"{round(float(self.precio)):,}".replace(",", ".")

    @property
    def precio_final_formateado(self):
        return f"{self.precio_final:,}".replace(",", ".")

    @property
    def es_nuevo(self):
        return self.creado >= timezone.now() - timedelta(days=7)

    def __str__(self):
        return f"{self.nombre} (${self.precio_final_formateado})"


class TalleProducto(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='stock_talles')
    talle = models.CharField(max_length=20)
    stock = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('producto', 'talle')
        verbose_name = 'Talle y stock'
        verbose_name_plural = 'Stock por talle'

    def __str__(self):
        return f"{self.producto.nombre} - {self.talle} ({self.stock})"


class ImagenProducto(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='imagenes')
    imagen = models.ImageField(upload_to='prendas/galeria/')
    orden = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['orden', 'id']
        verbose_name = 'Imagen adicional'
        verbose_name_plural = 'Galería de imágenes'

    def __str__(self):
        return f"Foto de {self.producto.nombre}"


class Cupon(models.Model):
    codigo = models.CharField(
        max_length=40,
        unique=True,
        help_text="Ej: BIENVENIDO15, LUCAS20 (se guarda en mayúsculas)."
    )
    descuento = models.PositiveIntegerField(
        validators=[MaxValueValidator(99)],
        verbose_name="Descuento (% OFF)"
    )
    un_solo_uso = models.BooleanField(
        default=True,
        verbose_name="1 solo uso (se desactiva al canjear)"
    )
    veces_usado = models.PositiveIntegerField(
        default=0,
        verbose_name="Veces canjeado"
    )
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Cupón de descuento'
        verbose_name_plural = 'Cupones de descuento'

    def save(self, *args, **kwargs):
        self.codigo = self.codigo.strip().upper().replace(' ', '')
        super().save(*args, **kwargs)

    def __str__(self):
        estado = "Activo" if self.activo else "Canjeado / Inactivo"
        return f"{self.codigo} ({self.descuento}% OFF — {estado})"


class Pedido(models.Model):
    ESTADOS = [
        ('PENDIENTE', 'Pendiente'),
        ('PAGADO', 'Pagado'),
        ('ENTREGADO', 'Entregado'),
        ('CANCELADO', 'Cancelado'),
    ]

    cliente_nombre = models.CharField(max_length=150, default='Cliente sin nombre')
    entrega = models.CharField(max_length=150, default='Retiro en local')
    medio_pago = models.CharField(max_length=60, default='Transferencia')
    cupon_usado = models.CharField(max_length=40, blank=True, default='')
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='PENDIENTE')
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creado']
        verbose_name = 'Pedido'
        verbose_name_plural = 'Pedidos'

    @property
    def total_formateado(self):
        return f"{round(float(self.total)):,}".replace(",", ".")

    def __str__(self):
        return f"Pedido #{self.pk} - {self.cliente_nombre} (${self.total_formateado})"


class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey(Producto, on_delete=models.SET_NULL, null=True, blank=True)
    nombre_producto = models.CharField(max_length=150)
    talle = models.CharField(max_length=50)
    cantidad = models.PositiveIntegerField(default=1)
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = 'Prenda del pedido'
        verbose_name_plural = 'Prendas del pedido'

    def __str__(self):
        return f"{self.cantidad}x {self.nombre_producto} (Talle {self.talle})"


class ConfiguracionTienda(models.Model):
    logo = models.ImageField(
        upload_to='tienda/',
        blank=True,
        null=True,
        help_text="Opcional. Si subís un logo reemplaza el texto LUCAS OLAZ."
    )
    imagen_portada = models.ImageField(
        upload_to='tienda/',
        blank=True,
        null=True,
        help_text="Foto de fondo para la portada principal."
    )
    whatsapp = models.CharField(
        max_length=30,
        default='5493834000000',
        help_text="Número sin espacios ni +. Ej: 5493834123456"
    )
    instagram = models.CharField(
        max_length=100,
        default='lucasolaz',
        blank=True,
        help_text="Usuario de Instagram sin @. Dejalo vacío para ocultarlo."
    )
    facebook = models.CharField(
        max_length=120,
        default='lucasolaz',
        blank=True,
        help_text="Usuario o enlace de Facebook (ej: lucasolaz). Dejalo vacío para ocultarlo."
    )
    barra_anuncios = models.CharField(
        max_length=200,
        default='10% OFF abonando por transferencia · Envíos a todo el país',
        blank=True,
        help_text="Texto de la franja negra superior. Dejalo vacío para ocultarla."
    )
    oferta_flash_texto = models.CharField(
        max_length=120,
        default='Oferta Flash — Termina en:',
        blank=True,
        help_text="Texto que acompaña al contador de oferta flash."
    )
    oferta_flash_fin = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name="Fin de oferta flash",
        help_text="Fecha y hora límite para mostrar la cuenta regresiva. Dejalo vacío para ocultarla."
    )
    portada_etiqueta = models.CharField(max_length=80, default='Nueva Temporada', blank=True)
    portada_titulo = models.CharField(max_length=160, default='Prendas pensadas para todos los días.')
    portada_subtitulo = models.CharField(
        max_length=250,
        default='Elegí tus prendas, seleccioná tu talle y enviá el pedido completo por WhatsApp.',
        blank=True
    )
    descuento_transferencia = models.PositiveIntegerField(
        default=10,
        validators=[MaxValueValidator(99)],
        verbose_name="Descuento transferencia (%)",
        help_text="Poné 0 para desactivar el descuento por transferencia."
    )
    cuotas_sin_interes = models.PositiveIntegerField(
        default=3,
        validators=[MaxValueValidator(24)],
        verbose_name="Cuotas sin interés",
        help_text="Ej: 3 o 6. Poné 0 para ocultar el cálculo de cuotas en los precios."
    )
    alias_transferencia = models.CharField(
        max_length=100,
        blank=True,
        help_text="Ej: lucasolaz.mp (si está vacío no aparece en el carrito)."
    )
    titular_cuenta = models.CharField(
        max_length=120,
        blank=True,
        help_text="Nombre del titular para mostrar debajo del alias."
    )
    costo_envio = models.PositiveIntegerField(
        default=0,
        help_text="Costo fijo de envío a domicilio sin puntos (0 = a coordinar)."
    )
    envio_gratis_desde = models.PositiveIntegerField(
        default=0,
        help_text="Monto mínimo para envío gratis sin puntos (0 = desactivado)."
    )

    class Meta:
        verbose_name = 'Configuración de la tienda'
        verbose_name_plural = 'Configuración de la tienda'

    def save(self, *args, **kwargs):
        self.whatsapp = self.whatsapp.replace(' ', '').replace('+', '').replace('-', '')
        self.instagram = self.instagram.strip().lstrip('@')
        self.facebook = self.facebook.strip()
        super().save(*args, **kwargs)

    @classmethod
    def obtener(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return "Configuración general — Lucas Olaz"