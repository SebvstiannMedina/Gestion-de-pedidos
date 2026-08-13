from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

# ==================== MODELOS PRINCIPALES ====================

class Sucursal(models.Model):
    nombre = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.nombre


class Vendedor(models.Model):
    nombre = models.CharField(max_length=100)
    sucursal = models.ForeignKey(Sucursal, on_delete=models.CASCADE, related_name='vendedores')
    email = models.EmailField(blank=True, null=True)
    
    # NUEVOS CAMPOS PARA ADMINISTRACIÓN
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True, related_name='vendedor')
    telefono = models.CharField(max_length=20, blank=True, null=True)
    activo = models.BooleanField(default=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.nombre
    
    def get_username(self):
        """Obtener el nombre de usuario asociado"""
        if self.user:
            return self.user.username
        return self.nombre.lower().replace(' ', '_')
    
    def get_email(self):
        """Obtener email del usuario o del vendedor"""
        if self.user and self.user.email:
            return self.user.email
        return self.email
    
    class Meta:
        ordering = ['nombre']


class Cliente(models.Model):
    nombre = models.CharField(max_length=200)
    rut = models.CharField(max_length=20, unique=True)
    direccion = models.CharField(max_length=200, blank=True, null=True)
    telefono = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)  # NUEVO: email del cliente
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nombre} ({self.rut})"
    
    class Meta:
        ordering = ['nombre']


class Pedido(models.Model):
    TIPO_PEDIDO_CHOICES = [
        ('NORMAL', 'Pedido Normal'),
        ('REPOSICION', 'Reposición'),
        ('URGENCIA', 'Urgencia'),
    ]
    
    TIPO_PROCESO_CHOICES = [
        ('TERMOPANEL', 'Termopanel'),
        ('TEMPLADO', 'Templado'),
        ('DIMENSIONADO', 'Dimensionado'),
        ('EVA', 'EVA'),
    ]
    
    MOTIVO_REPOSICION_CHOICES = [
        ('ROTURA', 'Rotura'),
        ('PERDIDA', 'Pérdida'),
        ('GARANTIA', 'Garantía'),
        ('OTRO', 'Otro'),
    ]
    
    nota_venta = models.CharField(max_length=20, unique=True)
    sucursal = models.ForeignKey(Sucursal, on_delete=models.CASCADE)
    vendedor = models.ForeignKey(Vendedor, on_delete=models.CASCADE)
    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE)
    tipo_pedido = models.CharField(max_length=20, choices=TIPO_PEDIDO_CHOICES)
    motivo = models.CharField(max_length=50, choices=MOTIVO_REPOSICION_CHOICES, blank=True, null=True)
    tipo_proceso = models.CharField(max_length=20, choices=TIPO_PROCESO_CHOICES)
    valvula = models.BooleanField(default=False)
    gas_argon = models.BooleanField(default=False)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    archivo_nota_venta = models.FileField(upload_to='notas_venta/', null=True, blank=True)
    archivo_nota_herraje = models.FileField(upload_to='notas_herraje/', null=True, blank=True)
    
    # NUEVO: estado del pedido
    ESTADO_CHOICES = [
        ('PENDIENTE', 'Pendiente'),
        ('EN_PROCESO', 'En Proceso'),
        ('COMPLETADO', 'Completado'),
        ('RECHAZADO', 'Rechazado'),
    ]
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='PENDIENTE')
    
    # NUEVO: observaciones
    observaciones = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"Pedido {self.nota_venta} - {self.cliente.nombre}"
    
    def get_total_planos(self):
        return self.planos.count()
    
    class Meta:
        ordering = ['-fecha_creacion']


class Plano(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='planos')
    archivo = models.FileField(upload_to='planos/')
    nombre_original = models.CharField(max_length=255)
    fecha_subida = models.DateTimeField(auto_now_add=True)
    
    # NUEVO: descripción del plano
    descripcion = models.CharField(max_length=255, blank=True, null=True)
    
    def __str__(self):
        return f"Plano {self.id} - {self.nombre_original}"
    
    def get_tamaño(self):
        """Obtener tamaño del archivo en KB"""
        if self.archivo:
            return round(self.archivo.size / 1024, 2)
        return 0


class HistorialDescarga(models.Model):
    """Registro de qué pedidos se descargaron y cuándo"""
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='descargas')
    fecha_descarga = models.DateTimeField(auto_now_add=True)
    usuario = models.CharField(max_length=100, blank=True, null=True)
    archivos_descargados = models.TextField(blank=True, null=True)
    
    # NUEVO: IP del usuario que descargó
    ip_usuario = models.GenericIPAddressField(blank=True, null=True)
    
    class Meta:
        ordering = ['-fecha_descarga']
    
    def __str__(self):
        return f"Pedido {self.pedido.nota_venta} descargado el {self.fecha_descarga}"


# ==================== SEÑALES ====================

@receiver(post_save, sender=Vendedor)
def crear_usuario_vendedor(sender, instance, created, **kwargs):
    """
    Crear usuario de Django automáticamente al crear un vendedor
    """
    if created and not instance.user:
        # Generar username a partir del nombre
        username = instance.nombre.lower().replace(' ', '_')
        # Eliminar caracteres especiales
        username = ''.join(c for c in username if c.isalnum() or c == '_')
        
        # Verificar si ya existe el username
        if User.objects.filter(username=username).exists():
            username = f"{username}_{instance.id}"
        
        # Crear usuario
        user = User.objects.create_user(
            username=username,
            email=instance.email or '',
            password='Vendedor2024!'  # Contraseña por defecto
        )
        instance.user = user
        instance.save()


@receiver(post_save, sender=Vendedor)
def actualizar_usuario_vendedor(sender, instance, **kwargs):
    """
    Actualizar datos del usuario cuando se actualiza el vendedor
    """
    if instance.user:
        # Actualizar email si cambió
        if instance.email and instance.user.email != instance.email:
            instance.user.email = instance.email
            instance.user.save()
        
        # Actualizar estado activo
        if instance.user.is_active != instance.activo:
            instance.user.is_active = instance.activo
            instance.user.save()


@receiver(post_save, sender=User)
def actualizar_vendedor_usuario(sender, instance, **kwargs):
    """
    Actualizar vendedor cuando se actualiza el usuario
    """
    if hasattr(instance, 'vendedor'):
        vendedor = instance.vendedor
        if vendedor.email != instance.email:
            vendedor.email = instance.email
            vendedor.save()


# ==================== FUNCIONES DE UTILIDAD ====================

def crear_vendedor_con_usuario(nombre, sucursal_id, email=None, telefono=None):
    """
    Función helper para crear un vendedor con usuario automáticamente
    """
    from django.contrib.auth.models import User
    
    sucursal = Sucursal.objects.get(id=sucursal_id)
    
    # Crear vendedor
    vendedor = Vendedor.objects.create(
        nombre=nombre,
        sucursal=sucursal,
        email=email,
        telefono=telefono,
        activo=True
    )
    
    # La señal creará el usuario automáticamente
    return vendedor


def resetear_password_vendedor(vendedor_id, nueva_password=None):
    """
    Función helper para resetear contraseña de un vendedor
    """
    import random
    import string
    
    vendedor = Vendedor.objects.get(id=vendedor_id)
    
    if not nueva_password:
        # Generar contraseña automática
        caracteres = string.ascii_letters + string.digits + '!@#$%^&*'
        nueva_password = ''.join(random.choice(caracteres) for _ in range(10))
    
    if vendedor.user:
        vendedor.user.set_password(nueva_password)
        vendedor.user.save()
        return nueva_password
    else:
        raise ValueError(f"El vendedor {vendedor.nombre} no tiene usuario asociado")
