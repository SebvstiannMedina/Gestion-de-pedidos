from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from django.conf import settings
from django.core.mail import EmailMessage, send_mail
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth import logout
from .models import Sucursal, Vendedor, Cliente, Pedido, Plano, HistorialDescarga
import zipfile
from datetime import datetime
from io import BytesIO
import logging
import random
import string
import os

# Configurar logger
logger = logging.getLogger(__name__)

# ==================== VISTAS PRINCIPALES ====================

@login_required
def index(request):
    """Vista principal - formulario de creación de pedidos"""
    sucursales = Sucursal.objects.all()
    
    # ========== AUTO-ASIGNAR VENDEDOR SEGÚN USUARIO ==========
    vendedor_actual = None
    try:
        vendedor_actual = Vendedor.objects.get(user=request.user)
    except Vendedor.DoesNotExist:
        pass
    
    # Si es superusuario, no auto-asignar (puede ver todo)
    if request.user.is_superuser:
        vendedor_actual = None
    
    return render(request, 'pedidos/formulario.html', {
        'sucursales': sucursales,
        'tipos_pedido': Pedido.TIPO_PEDIDO_CHOICES,
        'tipos_proceso': Pedido.TIPO_PROCESO_CHOICES,
        'motivos_reposicion': Pedido.MOTIVO_REPOSICION_CHOICES,
        'vendedor_actual': vendedor_actual,  # ← NUEVO
    })

from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

@login_required
def admin_panel(request):
    """Panel de administración con filtros y paginación"""
    pedidos = Pedido.objects.all().order_by('-fecha_creacion')
    
    # ========== FILTROS AVANZADOS ==========
    nota_venta = request.GET.get('nota_venta')
    if nota_venta:
        pedidos = pedidos.filter(nota_venta__icontains=nota_venta)
    
    cliente = request.GET.get('cliente')
    if cliente:
        pedidos = pedidos.filter(cliente__nombre__icontains=cliente)
    
    vendedor_id = request.GET.get('vendedor_id')
    if vendedor_id:
        pedidos = pedidos.filter(vendedor_id=vendedor_id)
    
    tipo_pedido = request.GET.get('tipo_pedido')
    if tipo_pedido:
        pedidos = pedidos.filter(tipo_pedido=tipo_pedido)
    
    tipo_proceso = request.GET.get('tipo_proceso')
    if tipo_proceso:
        pedidos = pedidos.filter(tipo_proceso=tipo_proceso)
    
    fecha_desde = request.GET.get('fecha_desde')
    fecha_hasta = request.GET.get('fecha_hasta')
    
    if fecha_desde:
        try:
            fecha_desde_obj = datetime.strptime(fecha_desde, '%Y-%m-%d').date()
            pedidos = pedidos.filter(fecha_creacion__date__gte=fecha_desde_obj)
        except:
            pass
    
    if fecha_hasta:
        try:
            fecha_hasta_obj = datetime.strptime(fecha_hasta, '%Y-%m-%d').date()
            pedidos = pedidos.filter(fecha_creacion__date__lte=fecha_hasta_obj)
        except:
            pass
    
    hora_desde = request.GET.get('hora_desde')
    hora_hasta = request.GET.get('hora_hasta')
    
    if hora_desde:
        try:
            hora_desde_obj = datetime.strptime(hora_desde, '%H:%M').time()
            pedidos = pedidos.filter(fecha_creacion__time__gte=hora_desde_obj)
        except:
            pass
    
    if hora_hasta:
        try:
            hora_hasta_obj = datetime.strptime(hora_hasta, '%H:%M').time()
            pedidos = pedidos.filter(fecha_creacion__time__lte=hora_hasta_obj)
        except:
            pass
    
    # ========== PAGINACIÓN ==========
    paginator = Paginator(pedidos, 20)  # 20 pedidos por página
    page = request.GET.get('page')
    
    try:
        pedidos_page = paginator.page(page)
    except PageNotAnInteger:
        pedidos_page = paginator.page(1)
    except EmptyPage:
        pedidos_page = paginator.page(paginator.num_pages)
    
    # ========== DESCARGA RECIENTE ==========
    ultima_descarga = request.session.get('ultima_descarga')
    ultimos_pedidos_descargados = request.session.get('ultimos_pedidos_descargados', [])
    descarga_reciente = False
    
    if ultima_descarga:
        try:
            ultima_descarga_dt = datetime.fromisoformat(ultima_descarga)
            if (datetime.now() - ultima_descarga_dt).total_seconds() < 600:
                descarga_reciente = True
        except:
            pass
    
    # ========== HISTORIAL DE DESCARGAS ==========
    for pedido in pedidos_page:
        pedido.ultima_descarga = HistorialDescarga.objects.filter(pedido=pedido).first()
        pedido.total_descargas = HistorialDescarga.objects.filter(pedido=pedido).count()
    
    # ========== LISTAS PARA FILTROS ==========
    vendedores = Vendedor.objects.filter(activo=True).order_by('nombre')
    
    return render(request, 'pedidos/admin.html', {
        'pedidos': pedidos_page,
        'fecha_desde': fecha_desde,
        'fecha_hasta': fecha_hasta,
        'hora_desde': hora_desde,
        'hora_hasta': hora_hasta,
        'nota_venta': nota_venta,
        'cliente': cliente,
        'vendedor_id': vendedor_id,
        'tipo_pedido': tipo_pedido,
        'tipo_proceso': tipo_proceso,
        'vendedores': vendedores,
        'descarga_reciente': descarga_reciente,
        'ultima_descarga': ultima_descarga,
        'total_pedidos': pedidos.count(),
        'ultimos_pedidos_descargados': ultimos_pedidos_descargados,
        'tipos_pedido': Pedido.TIPO_PEDIDO_CHOICES,
        'tipos_proceso': Pedido.TIPO_PROCESO_CHOICES,
        'page_obj': pedidos_page,  # Para la navegación
    })
# ==================== APIS (AJAX) ====================

@login_required
def get_vendedores(request):
    """API: Retorna vendedores filtrados por sucursal"""
    sucursal_id = request.GET.get('sucursal')
    if sucursal_id:
        vendedores = Vendedor.objects.filter(
            sucursal_id=sucursal_id,
            activo=True
        ).values('id', 'nombre')
        return JsonResponse(list(vendedores), safe=False)
    return JsonResponse([], safe=False)

@login_required
def get_clientes(request):
    """API: Autocompletado de clientes"""
    q = request.GET.get('q', '')
    if len(q) >= 2:
        clientes = Cliente.objects.filter(
            nombre__icontains=q
        )[:10].values('id', 'nombre', 'rut')
        return JsonResponse(list(clientes), safe=False)
    return JsonResponse([], safe=False)

# ==================== GUARDAR PEDIDO ====================

@login_required
def guardar_pedido(request):
    """Guarda un nuevo pedido con sus archivos (incluyendo múltiples planos)"""
    if request.method != 'POST':
        return redirect('pedidos:index')
    
    try:
        # 1. Validar nota de venta única
        nota_venta = request.POST.get('nota_venta')
        if Pedido.objects.filter(nota_venta=nota_venta).exists():
            messages.error(request, f'La nota de venta {nota_venta} ya existe')
            return redirect('pedidos:index')
        
        # ========== AUTO-ASIGNAR VENDEDOR ==========
        vendedor_id = request.POST.get('vendedor')
        sucursal_id = request.POST.get('sucursal')
        
        # Si el usuario NO es superusuario, forzar su vendedor y sucursal
        if not request.user.is_superuser:
            try:
                vendedor_actual = Vendedor.objects.get(user=request.user)
                vendedor_id = vendedor_actual.id
                sucursal_id = vendedor_actual.sucursal.id
            except Vendedor.DoesNotExist:
                messages.error(request, 'No tienes un perfil de vendedor asignado. Contacta al administrador.')
                return redirect('pedidos:index')
        
        # Si es superusuario, validar que seleccionó un vendedor
        elif request.user.is_superuser and not vendedor_id:
            messages.error(request, 'Debes seleccionar un vendedor')
            return redirect('pedidos:index')
        
        # 2. Obtener datos del formulario
        cliente_id = request.POST.get('cliente_id')
        tipo_pedido = request.POST.get('tipo_pedido')
        motivo = request.POST.get('motivo') if tipo_pedido == 'REPOSICION' else None
        tipo_proceso = request.POST.get('tipo_proceso')
        valvula = request.POST.get('valvula') == 'on'
        gas_argon = request.POST.get('gas_argon') == 'on'
        
        # 3. Crear el pedido
        pedido = Pedido(
            nota_venta=nota_venta,
            sucursal_id=sucursal_id,
            vendedor_id=vendedor_id,
            cliente_id=cliente_id,
            tipo_pedido=tipo_pedido,
            motivo=motivo,
            tipo_proceso=tipo_proceso,
            valvula=valvula,
            gas_argon=gas_argon,
        )
        
        # 4. Guardar archivos (Nota de Venta y Nota de Herraje)
        archivo_nota = request.FILES.get('archivo_nota')
        if archivo_nota:
            pedido.archivo_nota_venta.save(archivo_nota.name, archivo_nota)
        
        archivo_herraje = request.FILES.get('archivo_herraje')
        if archivo_herraje:
            pedido.archivo_nota_herraje.save(archivo_herraje.name, archivo_herraje)
        
        # 5. Guardar el pedido primero (para tener un ID)
        pedido.save()
        print(f"✅ PEDIDO GUARDADO: ID={pedido.id}, Nota={pedido.nota_venta}")
        
        # 6. Guardar MÚLTIPLES PLANOS
        archivos_plano = request.FILES.getlist('archivo_plano')
        if archivos_plano:
            for archivo in archivos_plano:
                plano = Plano(
                    pedido=pedido,
                    nombre_original=archivo.name
                )
                plano.archivo.save(archivo.name, archivo)
                plano.save()
        
        # ========== 🚀 ENVIAR CORREO DE NOTIFICACIÓN ==========
        try:
            correo_enviado = enviar_correo_nuevo_pedido(pedido)
            if correo_enviado:
                messages.success(request, f'✅ Pedido {nota_venta} guardado exitosamente con {len(archivos_plano)} planos. ¡Correo enviado al administrador!')
            else:
                messages.warning(request, f'⚠️ Pedido {nota_venta} guardado pero hubo un problema al enviar el correo')
        except Exception as e:
            logger.error(f'Error al enviar correo para pedido {nota_venta}: {str(e)}')
            messages.warning(request, f'⚠️ Pedido {nota_venta} guardado pero error al enviar correo: {str(e)}')
        
        return redirect('pedidos:index')
        
    except Exception as e:
        logger.error(f'Error al guardar pedido: {str(e)}')
        messages.error(request, f'❌ Error al guardar: {str(e)}')
        return redirect('pedidos:index')

# ==================== DESCARGA DE ARCHIVOS CON FILTROS ====================

@login_required
def descargar_todos_pdf(request):
    """Descarga archivos aplicando los mismos filtros del panel admin y registra qué se descargó"""
    pedidos = Pedido.objects.all().order_by('-fecha_creacion')
    
    # Obtener los mismos filtros de la URL
    fecha_desde = request.GET.get('fecha_desde')
    fecha_hasta = request.GET.get('fecha_hasta')
    hora_desde = request.GET.get('hora_desde')
    hora_hasta = request.GET.get('hora_hasta')
    
    # Aplicar filtros
    if fecha_desde:
        try:
            fecha_desde_obj = datetime.strptime(fecha_desde, '%Y-%m-%d').date()
            pedidos = pedidos.filter(fecha_creacion__date__gte=fecha_desde_obj)
        except:
            pass
    
    if fecha_hasta:
        try:
            fecha_hasta_obj = datetime.strptime(fecha_hasta, '%Y-%m-%d').date()
            pedidos = pedidos.filter(fecha_creacion__date__lte=fecha_hasta_obj)
        except:
            pass
    
    if hora_desde:
        try:
            hora_desde_obj = datetime.strptime(hora_desde, '%H:%M').time()
            pedidos = pedidos.filter(fecha_creacion__time__gte=hora_desde_obj)
        except:
            pass
    
    if hora_hasta:
        try:
            hora_hasta_obj = datetime.strptime(hora_hasta, '%H:%M').time()
            pedidos = pedidos.filter(fecha_creacion__time__lte=hora_hasta_obj)
        except:
            pass
    
    # Guardar IDs de pedidos antes de descargar (para el historial)
    pedidos_ids = list(pedidos.values_list('id', flat=True))
    
    # Crear ZIP en memoria
    zip_buffer = BytesIO()
    archivos_descargados = []
    
    with zipfile.ZipFile(zip_buffer, 'w') as zip_file:
        for pedido in pedidos:
            # Nota de Venta
            if pedido.archivo_nota_venta:
                try:
                    nombre_archivo = f"{pedido.nota_venta}_nota_venta.pdf"
                    zip_file.write(pedido.archivo_nota_venta.path, nombre_archivo)
                    archivos_descargados.append(f"Nota Venta {pedido.nota_venta}")
                except FileNotFoundError:
                    pass
            
            # Nota de Herraje
            if pedido.archivo_nota_herraje:
                try:
                    nombre_archivo = f"{pedido.nota_venta}_nota_herraje.pdf"
                    zip_file.write(pedido.archivo_nota_herraje.path, nombre_archivo)
                    archivos_descargados.append(f"Nota Herraje {pedido.nota_venta}")
                except FileNotFoundError:
                    pass
            
            # Planos (múltiples)
            for plano in pedido.planos.all():
                try:
                    nombre_archivo = f"{pedido.nota_venta}_{plano.nombre_original}"
                    zip_file.write(plano.archivo.path, nombre_archivo)
                    archivos_descargados.append(f"Plano {pedido.nota_venta} - {plano.nombre_original}")
                except FileNotFoundError:
                    pass
    
    # Registrar en el historial de descargas
    for pedido_id in pedidos_ids:
        try:
            HistorialDescarga.objects.create(
                pedido_id=pedido_id,
                usuario=request.user.username if request.user.is_authenticated else 'Anónimo',
                archivos_descargados=', '.join(archivos_descargados[:10])
            )
        except:
            pass
    
    zip_buffer.seek(0)
    response = HttpResponse(zip_buffer, content_type='application/zip')
    nombre_archivo = f"pedidos_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    response['Content-Disposition'] = f'attachment; filename={nombre_archivo}'
    
    # Registrar descarga en sesión
    request.session['ultima_descarga'] = datetime.now().isoformat()
    request.session['ultimos_pedidos_descargados'] = pedidos_ids
    request.session.modified = True
    
    return response

# ==================== GESTIÓN DE CLIENTES ====================

@login_required
def lista_clientes(request):
    """Lista todos los clientes con paginación"""
    clientes = Cliente.objects.all().order_by('nombre')
    
    # ========== PAGINACIÓN ==========
    paginator = Paginator(clientes, 20)  # 20 clientes por página
    page = request.GET.get('page')
    
    try:
        clientes_page = paginator.page(page)
    except PageNotAnInteger:
        clientes_page = paginator.page(1)
    except EmptyPage:
        clientes_page = paginator.page(paginator.num_pages)
    
    return render(request, 'pedidos/clientes.html', {
        'clientes': clientes_page,
        'total_clientes': clientes.count(),
        'page_obj': clientes_page,
    })

@login_required
def crear_cliente(request):
    """Formulario para crear un nuevo cliente"""
    if request.method == 'POST':
        try:
            rut = request.POST.get('rut')
            if Cliente.objects.filter(rut=rut).exists():
                messages.error(request, f'Ya existe un cliente con RUT {rut}')
                return render(request, 'pedidos/cliente_form.html', {
                    'nombre': request.POST.get('nombre'),
                    'rut': rut,
                    'direccion': request.POST.get('direccion'),
                    'telefono': request.POST.get('telefono'),
                })
            
            cliente = Cliente.objects.create(
                nombre=request.POST.get('nombre'),
                rut=rut,
                direccion=request.POST.get('direccion'),
                telefono=request.POST.get('telefono')
            )
            messages.success(request, f'✅ Cliente "{cliente.nombre}" creado exitosamente')
            return redirect('pedidos:lista_clientes')
        except Exception as e:
            messages.error(request, f'❌ Error al crear cliente: {str(e)}')
    
    return render(request, 'pedidos/cliente_form.html')

@login_required
def editar_cliente(request, cliente_id):
    """Formulario para editar un cliente existente"""
    cliente = get_object_or_404(Cliente, id=cliente_id)
    
    if request.method == 'POST':
        try:
            rut = request.POST.get('rut')
            if Cliente.objects.filter(rut=rut).exclude(id=cliente_id).exists():
                messages.error(request, f'Ya existe otro cliente con RUT {rut}')
                return render(request, 'pedidos/cliente_form.html', {'cliente': cliente})
            
            cliente.nombre = request.POST.get('nombre')
            cliente.rut = rut
            cliente.direccion = request.POST.get('direccion')
            cliente.telefono = request.POST.get('telefono')
            cliente.save()
            messages.success(request, f'✅ Cliente "{cliente.nombre}" actualizado correctamente')
            return redirect('pedidos:lista_clientes')
        except Exception as e:
            messages.error(request, f'❌ Error al actualizar: {str(e)}')
    
    return render(request, 'pedidos/cliente_form.html', {'cliente': cliente})

@login_required
def eliminar_cliente(request, cliente_id):
    """Elimina un cliente"""
    cliente = get_object_or_404(Cliente, id=cliente_id)
    
    if request.method == 'POST':
        try:
            nombre = cliente.nombre
            if cliente.pedido_set.exists():
                messages.error(request, f'❌ No se puede eliminar "{nombre}" porque tiene pedidos asociados')
                return redirect('pedidos:lista_clientes')
            
            cliente.delete()
            messages.success(request, f'✅ Cliente "{nombre}" eliminado correctamente')
        except Exception as e:
            messages.error(request, f'❌ Error al eliminar: {str(e)}')
    
    return redirect('pedidos:lista_clientes')

# ==================== ELIMINAR PEDIDO ====================

@login_required
@user_passes_test(lambda u: u.is_superuser, login_url='pedidos:admin_panel')
def eliminar_pedido(request, pedido_id):
    """Elimina un pedido y todos sus archivos asociados"""
    print("=" * 50)
    print("🚨 Llamada a eliminar_pedido")
    print(f"📋 ID del pedido: {pedido_id}")
    print(f"📋 Método HTTP: {request.method}")
    print("=" * 50)
    
    pedido = get_object_or_404(Pedido, id=pedido_id)
    print(f"📄 Pedido encontrado: {pedido.nota_venta} - Cliente: {pedido.cliente.nombre}")
    
    if request.method == 'POST':
        print("✅ Es POST, procediendo a eliminar...")
        try:
            nota_venta = pedido.nota_venta
            cliente_nombre = pedido.cliente.nombre
            
            # Eliminar archivos físicos
            if pedido.archivo_nota_venta and os.path.isfile(pedido.archivo_nota_venta.path):
                os.remove(pedido.archivo_nota_venta.path)
                print(f"🗑️ Eliminado: {pedido.archivo_nota_venta.path}")
            
            if pedido.archivo_nota_herraje and os.path.isfile(pedido.archivo_nota_herraje.path):
                os.remove(pedido.archivo_nota_herraje.path)
                print(f"🗑️ Eliminado: {pedido.archivo_nota_herraje.path}")
            
            for plano in pedido.planos.all():
                if os.path.isfile(plano.archivo.path):
                    os.remove(plano.archivo.path)
                    print(f"🗑️ Eliminado plano: {plano.archivo.path}")
            
            # Eliminar historial de descargas
            historial_count = HistorialDescarga.objects.filter(pedido=pedido).count()
            HistorialDescarga.objects.filter(pedido=pedido).delete()
            print(f"🗑️ Eliminadas {historial_count} entradas de historial")
            
            # Eliminar el pedido
            pedido.delete()
            print(f"✅ Pedido {nota_venta} eliminado de la base de datos")
            
            messages.success(request, f'✅ Pedido {nota_venta} de "{cliente_nombre}" eliminado correctamente')
            
        except Exception as e:
            print(f"❌ ERROR: {str(e)}")
            messages.error(request, f'❌ Error al eliminar el pedido: {str(e)}')
        
        return redirect('pedidos:admin_panel')
    
    print("📋 No es POST, mostrando página de confirmación")
    return render(request, 'pedidos/confirmar_eliminar_pedido.html', {'pedido': pedido})

# ==================== FUNCIÓN PARA ENVIAR CORREOS ====================

def enviar_correo_nuevo_pedido(pedido):
    """
    Envía correo de notificación de nuevo pedido SOLO al administrador
    """
    print("=" * 50)
    print("📧 INTENTANDO ENVIAR CORREO AL ADMINISTRADOR")
    print("=" * 50)
    
    try:
        # Obtener datos relacionados
        vendedor = pedido.vendedor
        sucursal = pedido.sucursal
        cliente = pedido.cliente
        
        print(f"✅ Pedido ID: {pedido.id}")
        print(f"✅ Nota Venta: {pedido.nota_venta}")
        print(f"✅ Cliente: {cliente.nombre}")
        print(f"✅ Vendedor: {vendedor.nombre}")
        print(f"✅ Sucursal: {sucursal.nombre}")
        
        # Construir el cuerpo del correo
        cuerpo = f"""
📋 NUEVO PEDIDO INGRESADO

Se ingresó una nueva nota de venta.

DETALLE DE INGRESO
─────────────────────────
ID Pedido: {pedido.id}
Nota de Venta: {pedido.nota_venta}
Cliente: {cliente.nombre}
RUT Cliente: {cliente.rut if cliente.rut else 'No registrado'}
Vendedor: {vendedor.nombre}
Sucursal: {sucursal.nombre}
Tipo de Pedido: {pedido.get_tipo_pedido_display()}
Tipo de Proceso: {pedido.get_tipo_proceso_display()}
Fecha de Creación: {pedido.fecha_creacion.strftime('%d/%m/%Y %H:%M')}
"""

        # Agregar motivo si es reposición
        if pedido.tipo_pedido == 'REPOSICION' and pedido.motivo:
            cuerpo += f"Motivo de Reposición: {pedido.get_motivo_display()}\n"

        # Agregar opciones Termopanel
        if pedido.tipo_proceso == 'TERMOPANEL':
            opciones = []
            if pedido.valvula:
                opciones.append('Válvula')
            if pedido.gas_argon:
                opciones.append('Gas Argón')
            if opciones:
                cuerpo += f"Opciones Termopanel: {', '.join(opciones)}\n"

        # Información de archivos adjuntos
        cuerpo += f"""
ARCHIVOS ADJUNTOS
─────────────────────────
- Nota de Venta: {'✅ Adjuntada' if pedido.archivo_nota_venta else '❌ No adjuntada'}
- Nota de Herraje: {'✅ Adjuntada' if pedido.archivo_nota_herraje else '❌ No adjuntada'}
- Planos: {pedido.planos.count()} archivo(s) adjunto(s)
"""

        # Listar planos si existen
        if pedido.planos.count() > 0:
            cuerpo += "\nPlanos adjuntos:\n"
            for i, plano in enumerate(pedido.planos.all(), 1):
                cuerpo += f"  {i}. {plano.nombre_original}\n"

        cuerpo += f"""
─────────────────────────
Sistema de Gestión de Pedidos
Este es un mensaje automático. Por favor no responda a este correo.
"""
        
        # Destinatarios
        destinatarios = ["nicolasm@arquetipo.cl", "caraya@arquetipo.cl"]
        
        print(f"📧 Destinatarios: {destinatarios}")
        
        # Crear el correo
        correo = EmailMessage(
            subject=f"📋 Nueva Nota de Venta {pedido.nota_venta} - Pedido #{pedido.id}",
            body=cuerpo,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=destinatarios,
        )
        
        print("📎 Adjuntando archivos...")
        
        # Adjuntar archivos
        if pedido.archivo_nota_venta:
            try:
                correo.attach_file(pedido.archivo_nota_venta.path)
                print(f"✅ Adjuntado: {pedido.archivo_nota_venta.name}")
            except Exception as e:
                print(f"⚠️ Error al adjuntar nota_venta: {str(e)}")
        
        if pedido.archivo_nota_herraje:
            try:
                correo.attach_file(pedido.archivo_nota_herraje.path)
                print(f"✅ Adjuntado: {pedido.archivo_nota_herraje.name}")
            except Exception as e:
                print(f"⚠️ Error al adjuntar nota_herraje: {str(e)}")
        
        # Adjuntar planos
        for plano in pedido.planos.all():
            try:
                correo.attach_file(plano.archivo.path)
                print(f"✅ Adjuntado plano: {plano.nombre_original}")
            except Exception as e:
                print(f"⚠️ Error al adjuntar plano {plano.nombre_original}: {str(e)}")
        
        # Enviar el correo
        print("📤 Enviando correo...")
        correo.send()
        print("✅ ¡Correo enviado exitosamente al administrador!")
        
        return True
        
    except Exception as e:
        print(f"❌ ERROR al enviar correo: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

# ==================== ADMINISTRACIÓN DE VENDEDORES ====================

@login_required
@user_passes_test(lambda u: u.is_superuser, login_url='pedidos:admin_panel')
def admin_vendedores(request):
    """Panel para administrar vendedores con paginación"""
    vendedores = Vendedor.objects.all().order_by('nombre')
    
    # ========== PAGINACIÓN ==========
    paginator = Paginator(vendedores, 20)  # 20 vendedores por página
    page = request.GET.get('page')
    
    try:
        vendedores_page = paginator.page(page)
    except PageNotAnInteger:
        vendedores_page = paginator.page(1)
    except EmptyPage:
        vendedores_page = paginator.page(paginator.num_pages)
    
    ultima_password = request.session.get('ultima_password_reseteada')
    ultimo_vendedor = request.session.get('ultimo_vendedor_reseteado')
    
    return render(request, 'pedidos/admin_vendedores.html', {
        'vendedores': vendedores_page,
        'total_vendedores': vendedores.count(),
        'ultima_password': ultima_password,
        'ultimo_vendedor': ultimo_vendedor,
        'page_obj': vendedores_page,
    })

@login_required
@user_passes_test(lambda u: u.is_superuser, login_url='pedidos:admin_panel')
def ver_vendedor(request, vendedor_id):
    """Ver detalles de un vendedor (API)"""
    vendedor = get_object_or_404(Vendedor, id=vendedor_id)
    
    data = {
        'id': vendedor.id,
        'nombre': vendedor.nombre,
        'email': vendedor.email or 'No registrado',
        'telefono': getattr(vendedor, 'telefono', 'No registrado'),
        'sucursal': vendedor.sucursal.nombre,
        'username': vendedor.user.username if vendedor.user else vendedor.nombre.lower().replace(' ', '_'),
        'activo': getattr(vendedor, 'activo', True),
        'tiene_usuario': vendedor.user is not None,
        'es_admin': vendedor.user.is_superuser if (vendedor.user) else False,
    }
    
    return JsonResponse(data)

@login_required
@user_passes_test(lambda u: u.is_superuser, login_url='pedidos:admin_panel')
def resetear_password_vendedor(request, vendedor_id):
    """Resetear contraseña de un vendedor (solo superuser)"""
    vendedor = get_object_or_404(Vendedor, id=vendedor_id)
    
    if request.method == 'POST':
        try:
            # Generar contraseña aleatoria segura
            mayusculas = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
            minusculas = 'abcdefghijkmnopqrstuvwxyz'
            numeros = '23456789'
            especiales = '!@#$%^&*'
            
            nueva_password = (
                random.choice(mayusculas) +
                random.choice(minusculas) +
                random.choice(numeros) +
                random.choice(especiales) +
                ''.join(random.choice(mayusculas + minusculas + numeros + especiales) for _ in range(6))
            )
            # Mezclar para que no sea predecible
            nueva_password = ''.join(random.sample(nueva_password, len(nueva_password)))
            
            # Si no tiene usuario, crearlo
            if not vendedor.user:
                username = vendedor.nombre.lower().replace(' ', '_')
                username = ''.join(c for c in username if c.isalnum() or c == '_')
                
                if User.objects.filter(username=username).exists():
                    username = f"{username}_{vendedor.id}"
                
                user = User.objects.create_user(
                    username=username,
                    email=vendedor.email or '',
                    password=nueva_password
                )
                vendedor.user = user
                vendedor.save()
            else:
                vendedor.user.set_password(nueva_password)
                vendedor.user.save()
            
            # Guardar en sesión para mostrar
            request.session['ultima_password_reseteada'] = nueva_password
            request.session['ultimo_vendedor_reseteado'] = vendedor.nombre
            
            # Enviar correo con la nueva contraseña
            if vendedor.email:
                try:
                    send_mail(
                        subject=f'Nueva contraseña - Sistema de Gestión de Pedidos',
                        message=f"""
Hola {vendedor.nombre},

Tu contraseña ha sido restablecida por el administrador.

━━━━━━━━━━━━━━━━━━━━━━━━━━━
🔐 NUEVAS CREDENCIALES
━━━━━━━━━━━━━━━━━━━━━━━━━━━
Usuario: {vendedor.user.username if vendedor.user else vendedor.nombre.lower().replace(' ', '_')}
Contraseña: {nueva_password}
━━━━━━━━━━━━━━━━━━━━━━━━━━━

⚠️ Por seguridad, te recomendamos cambiar tu contraseña al iniciar sesión.

Saludos,
Sistema de Gestión de Pedidos
""",
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[vendedor.email],
                        fail_silently=True,
                    )
                except Exception as e:
                    print(f"Error al enviar correo: {e}")
            
            messages.success(
                request, 
                f'✅ Contraseña de "{vendedor.nombre}" reseteada exitosamente. '
                f'Nueva contraseña: {nueva_password}'
            )
            
        except Exception as e:
            messages.error(request, f'❌ Error al resetear contraseña: {str(e)}')
        
        return redirect('pedidos:admin_vendedores')
    
    return render(request, 'pedidos/confirmar_resetear_password.html', {'vendedor': vendedor})

@login_required
@user_passes_test(lambda u: u.is_superuser, login_url='pedidos:admin_panel')
def cambiar_password_vendedor(request, vendedor_id):
    """Cambiar contraseña manualmente (solo superuser)"""
    vendedor = get_object_or_404(Vendedor, id=vendedor_id)
    
    if request.method == 'POST':
        nueva_password = request.POST.get('nueva_password')
        confirmar_password = request.POST.get('confirmar_password')
        
        if not nueva_password or len(nueva_password) < 6:
            messages.error(request, 'La contraseña debe tener al menos 6 caracteres')
            return render(request, 'pedidos/cambiar_password_vendedor.html', {'vendedor': vendedor})
        
        if nueva_password != confirmar_password:
            messages.error(request, 'Las contraseñas no coinciden')
            return render(request, 'pedidos/cambiar_password_vendedor.html', {'vendedor': vendedor})
        
        try:
            if not vendedor.user:
                username = vendedor.nombre.lower().replace(' ', '_')
                username = ''.join(c for c in username if c.isalnum() or c == '_')
                
                if User.objects.filter(username=username).exists():
                    username = f"{username}_{vendedor.id}"
                
                user = User.objects.create_user(
                    username=username,
                    email=vendedor.email or '',
                    password=nueva_password
                )
                vendedor.user = user
                vendedor.save()
            else:
                vendedor.user.set_password(nueva_password)
                vendedor.user.save()
            
            messages.success(request, f'✅ Contraseña de "{vendedor.nombre}" actualizada exitosamente')
            messages.info(request, f'📋 Nueva contraseña: {nueva_password}')
            
        except Exception as e:
            messages.error(request, f'❌ Error al cambiar contraseña: {str(e)}')
        
        return redirect('pedidos:admin_vendedores')
    
    return render(request, 'pedidos/cambiar_password_vendedor.html', {'vendedor': vendedor})

@login_required
@user_passes_test(lambda u: u.is_superuser, login_url='pedidos:admin_panel')
def desactivar_vendedor(request, vendedor_id):
    """Activar/Desactivar vendedor (solo superuser)"""
    vendedor = get_object_or_404(Vendedor, id=vendedor_id)
    
    if request.method == 'POST':
        vendedor.activo = not vendedor.activo
        vendedor.save()
        
        if vendedor.user:
            vendedor.user.is_active = vendedor.activo
            vendedor.user.save()
        
        estado = 'activado' if vendedor.activo else 'desactivado'
        messages.success(request, f'✅ Vendedor "{vendedor.nombre}" {estado} correctamente')
    
    return redirect('pedidos:admin_vendedores')

# ==================== CREAR VENDEDOR ====================

@login_required
@user_passes_test(lambda u: u.is_superuser, login_url='pedidos:admin_panel')
def crear_vendedor(request):
    """Formulario para crear un nuevo vendedor (solo superuser)"""
    sucursales = Sucursal.objects.all()
    
    if request.method == 'POST':
        try:
            nombre = request.POST.get('nombre')
            email = request.POST.get('email')
            sucursal_id = request.POST.get('sucursal')
            telefono = request.POST.get('telefono')
            
            # Validar campos obligatorios
            if not nombre:
                messages.error(request, 'El nombre del vendedor es obligatorio')
                return render(request, 'pedidos/crear_vendedor.html', {
                    'sucursales': sucursales,
                    'nombre': nombre,
                    'email': email,
                    'telefono': telefono,
                })
            
            if not sucursal_id:
                messages.error(request, 'Debe seleccionar una sucursal')
                return render(request, 'pedidos/crear_vendedor.html', {
                    'sucursales': sucursales,
                    'nombre': nombre,
                    'email': email,
                    'telefono': telefono,
                })
            
            # Verificar si ya existe un vendedor con ese nombre
            if Vendedor.objects.filter(nombre__iexact=nombre).exists():
                messages.error(request, f'Ya existe un vendedor con el nombre "{nombre}"')
                return render(request, 'pedidos/crear_vendedor.html', {
                    'sucursales': sucursales,
                    'nombre': nombre,
                    'email': email,
                    'telefono': telefono,
                })
            
            # Obtener la sucursal
            sucursal = get_object_or_404(Sucursal, id=sucursal_id)
            
            # Crear el vendedor (la señal creará el usuario automáticamente)
            vendedor = Vendedor.objects.create(
                nombre=nombre,
                email=email or '',
                sucursal=sucursal,
                telefono=telefono or '',
                activo=True
            )
            
            messages.success(
                request, 
                f'✅ Vendedor "{vendedor.nombre}" creado exitosamente. '
                f'Usuario: {vendedor.get_username()} - Contraseña: Vendedor2024!'
            )
            
            return redirect('pedidos:admin_vendedores')
            
        except Exception as e:
            messages.error(request, f'❌ Error al crear vendedor: {str(e)}')
            return render(request, 'pedidos/crear_vendedor.html', {
                'sucursales': sucursales,
                'nombre': request.POST.get('nombre'),
                'email': request.POST.get('email'),
                'telefono': request.POST.get('telefono'),
            })
    
    # GET - Mostrar formulario
    return render(request, 'pedidos/crear_vendedor.html', {
        'sucursales': sucursales,
    })

@login_required
def ver_pedido(request, pedido_id):
    """Vista detalle de un pedido específico"""
    pedido = get_object_or_404(Pedido, id=pedido_id)
    
    # Verificar permisos (solo el vendedor que lo creó o admin)
    if not request.user.is_superuser:
        if pedido.vendedor.user != request.user:
            messages.error(request, 'No tienes permiso para ver este pedido')
            return redirect('pedidos:admin_panel')
    
    return render(request, 'pedidos/ver_pedido.html', {
        'pedido': pedido,
        'cliente': pedido.cliente,
        'vendedor': pedido.vendedor,
        'sucursal': pedido.sucursal,
        'planos': pedido.planos.all(),
    })

# views.py - Agregar nueva función

@login_required
def descargar_seleccionados_pdf(request):
    """Descarga archivos de pedidos seleccionados"""
    if request.method != 'POST':
        return redirect('pedidos:admin_panel')
    
    # Obtener IDs de pedidos seleccionados
    pedidos_ids = request.POST.getlist('pedidos_seleccionados')
    
    if not pedidos_ids:
        messages.warning(request, 'No seleccionaste ningún pedido')
        return redirect('pedidos:admin_panel')
    
    # Obtener los pedidos
    pedidos = Pedido.objects.filter(id__in=pedidos_ids).order_by('-fecha_creacion')
    
    if not pedidos:
        messages.warning(request, 'No se encontraron los pedidos seleccionados')
        return redirect('pedidos:admin_panel')
    
    # Crear ZIP en memoria
    zip_buffer = BytesIO()
    archivos_descargados = []
    
    with zipfile.ZipFile(zip_buffer, 'w') as zip_file:
        for pedido in pedidos:
            # Nota de Venta
            if pedido.archivo_nota_venta:
                try:
                    nombre_archivo = f"{pedido.nota_venta}_nota_venta.pdf"
                    zip_file.write(pedido.archivo_nota_venta.path, nombre_archivo)
                    archivos_descargados.append(f"Nota Venta {pedido.nota_venta}")
                except FileNotFoundError:
                    pass
            
            # Nota de Herraje
            if pedido.archivo_nota_herraje:
                try:
                    nombre_archivo = f"{pedido.nota_venta}_nota_herraje.pdf"
                    zip_file.write(pedido.archivo_nota_herraje.path, nombre_archivo)
                    archivos_descargados.append(f"Nota Herraje {pedido.nota_venta}")
                except FileNotFoundError:
                    pass
            
            # Planos
            for plano in pedido.planos.all():
                try:
                    nombre_archivo = f"{pedido.nota_venta}_{plano.nombre_original}"
                    zip_file.write(plano.archivo.path, nombre_archivo)
                    archivos_descargados.append(f"Plano {pedido.nota_venta} - {plano.nombre_original}")
                except FileNotFoundError:
                    pass
    
    zip_buffer.seek(0)
    response = HttpResponse(zip_buffer, content_type='application/zip')
    nombre_archivo = f"pedidos_seleccionados_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    response['Content-Disposition'] = f'attachment; filename={nombre_archivo}'
    
    # Registrar descarga en sesión
    request.session['ultima_descarga'] = datetime.now().isoformat()
    request.session['ultimos_pedidos_descargados'] = pedidos_ids
    request.session.modified = True
    
    messages.success(request, f'✅ {len(pedidos)} pedido(s) descargados exitosamente')
    
    return response
# ==================== CERRAR SESIÓN ====================

def custom_logout(request):
    """Cierra la sesión y redirige al login"""
    logout(request)
    return redirect('login')