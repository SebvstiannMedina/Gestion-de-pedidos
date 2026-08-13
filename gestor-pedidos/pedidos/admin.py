from django.contrib import admin
from .models import Sucursal, Vendedor, Cliente, Pedido

@admin.register(Sucursal)
class SucursalAdmin(admin.ModelAdmin):
    list_display = ['nombre']

@admin.register(Vendedor)
class VendedorAdmin(admin.ModelAdmin):
    list_display = ['nombre', 'sucursal']
    list_filter = ['sucursal']

@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ['nombre', 'rut', 'telefono']
    search_fields = ['nombre', 'rut']

@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ['nota_venta', 'cliente', 'sucursal', 'vendedor', 'tipo_pedido', 'fecha_creacion']
    list_filter = ['sucursal', 'tipo_pedido', 'tipo_proceso']
    search_fields = ['nota_venta', 'cliente__nombre']
    readonly_fields = ['fecha_creacion']