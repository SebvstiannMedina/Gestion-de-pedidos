from django.urls import path
from . import views

app_name = 'pedidos'

urlpatterns = [
    # ========== PÁGINAS PRINCIPALES ==========
    path('', views.index, name='index'),
    path('admin-panel/', views.admin_panel, name='admin_panel'),
    
    # ========== APIS (para JavaScript) ==========
    path('api/vendedores/', views.get_vendedores, name='get_vendedores'),
    path('api/clientes/', views.get_clientes, name='get_clientes'),
    
    # ========== ACCIONES ==========
    path('guardar/', views.guardar_pedido, name='guardar_pedido'),
    path('descargar-todos/', views.descargar_todos_pdf, name='descargar_todos_pdf'),
    
    # ========== GESTIÓN DE CLIENTES ==========
    path('clientes/', views.lista_clientes, name='lista_clientes'),
    path('clientes/nuevo/', views.crear_cliente, name='crear_cliente'),
    path('clientes/editar/<int:cliente_id>/', views.editar_cliente, name='editar_cliente'),
    path('clientes/eliminar/<int:cliente_id>/', views.eliminar_cliente, name='eliminar_cliente'),
    
    # ========== ELIMINAR PEDIDO ==========
    path('pedido/eliminar/<int:pedido_id>/', views.eliminar_pedido, name='eliminar_pedido'),
    
    # ========== ADMINISTRACIÓN DE VENDEDORES ==========
    # Opción 1: Usar 'vendedores/' directamente
    path('vendedores/', views.admin_vendedores, name='admin_vendedores'),
    path('api/vendedor/<int:vendedor_id>/', views.ver_vendedor, name='ver_vendedor'),
    path('vendedor/<int:vendedor_id>/resetear-password/', views.resetear_password_vendedor, name='resetear_password_vendedor'),
    path('vendedor/<int:vendedor_id>/cambiar-password/', views.cambiar_password_vendedor, name='cambiar_password_vendedor'),
    path('vendedor/<int:vendedor_id>/desactivar/', views.desactivar_vendedor, name='desactivar_vendedor'),
    # ========== ADMINISTRACIÓN DE VENDEDORES ==========
    path('vendedores/', views.admin_vendedores, name='admin_vendedores'),
    path('vendedores/nuevo/', views.crear_vendedor, name='crear_vendedor'),  # ← AGREGAR ESTA LÍNEA
    path('api/vendedor/<int:vendedor_id>/', views.ver_vendedor, name='ver_vendedor'),
    path('vendedor/<int:vendedor_id>/resetear-password/', views.resetear_password_vendedor, name='resetear_password_vendedor'),
    path('vendedor/<int:vendedor_id>/cambiar-password/', views.cambiar_password_vendedor, name='cambiar_password_vendedor'),
    path('vendedor/<int:vendedor_id>/desactivar/', views.desactivar_vendedor, name='desactivar_vendedor'),
    path('pedido/<int:pedido_id>/', views.ver_pedido, name='ver_pedido'),
    path('descargar-seleccionados/', views.descargar_seleccionados_pdf, name='descargar_seleccionados_pdf'),
    
    # ========== CERRAR SESIÓN ==========
    path('logout/', views.custom_logout, name='logout'),
]