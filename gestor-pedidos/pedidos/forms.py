from django import forms
from .models import Pedido

class PedidoForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = '__all__'
        widgets = {
            'nota_venta': forms.NumberInput(attrs={'class': 'form-control'}),
            'sucursal': forms.Select(attrs={'class': 'form-control', 'id': 'id_sucursal'}),
            'vendedor': forms.Select(attrs={'class': 'form-control', 'id': 'id_vendedor'}),
            'cliente': forms.Select(attrs={'class': 'form-control', 'id': 'id_cliente'}),
            'tipo_pedido': forms.Select(attrs={'class': 'form-control', 'id': 'id_tipo_pedido'}),
            'motivo': forms.Select(attrs={'class': 'form-control', 'id': 'id_motivo'}),
            'tipo_proceso': forms.Select(attrs={'class': 'form-control', 'id': 'id_tipo_proceso'}),
            'valvula': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'gas_argon': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'archivo_nota_venta': forms.FileInput(attrs={'class': 'form-control'}),
            'archivo_nota_herraje': forms.FileInput(attrs={'class': 'form-control'}),
            'archivo_plano': forms.FileInput(attrs={'class': 'form-control'}),
        }