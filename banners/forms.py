from django import forms
from django.core.exceptions import ValidationError

from usuarios.forms import CLASSES_INPUT

from . import regras
from .models import Banner

CLASSES_CHECKBOX = 'h-4 w-4 rounded border-slate-500 text-is-azul'


class BannerForm(forms.ModelForm):
    """BAN-01: cadastro e edição. Quem criou e a situação vêm do servidor."""

    imagem = forms.FileField(
        label='Imagem',
        required=False,
        help_text='JPG ou PNG, até 1 MB. Recomendado: 1200 × 400 px.',  # decisão 7.3
        widget=forms.FileInput(attrs={'accept': 'image/png,image/jpeg', 'class': CLASSES_INPUT}),
    )

    class Meta:
        model = Banner
        fields = [
            'titulo', 'texto_alternativo', 'link', 'ordem',
            'para_empreendedores', 'para_professores', 'para_is',
        ]
        help_texts = {
            'texto_alternativo': 'Descreva a imagem para quem usa leitor de tela.',
            'link': 'Opcional. Endereço completo, começando com http:// ou https://. Abre em nova aba.',
            'ordem': 'Posição no carrossel: 1 aparece primeiro.',
        }
        widgets = {
            'titulo': forms.TextInput(attrs={'class': CLASSES_INPUT}),
            'texto_alternativo': forms.TextInput(attrs={'class': CLASSES_INPUT}),
            'link': forms.URLInput(attrs={'class': CLASSES_INPUT, 'placeholder': 'https://'}),
            'ordem': forms.NumberInput(attrs={'class': CLASSES_INPUT, 'min': 1}),
            'para_empreendedores': forms.CheckboxInput(attrs={'class': CLASSES_CHECKBOX}),
            'para_professores': forms.CheckboxInput(attrs={'class': CLASSES_CHECKBOX}),
            'para_is': forms.CheckboxInput(attrs={'class': CLASSES_CHECKBOX}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Ao cadastrar, a imagem é obrigatória; ao editar, sem arquivo novo, a atual fica.
        self.fields['imagem'].required = self.instance.pk is None
        self._imagem = None

    def clean_imagem(self):
        arquivo = self.cleaned_data.get('imagem')
        if arquivo:
            self._imagem = regras.ler_imagem(arquivo)
        return arquivo

    def clean_link(self):
        """3.1.3: só http e https, escritos por extenso (A-05)."""
        link = self.cleaned_data.get('link', '')
        bruto = (self.data.get(self.add_prefix('link')) or '').strip().lower()
        if bruto and not bruto.startswith(('http://', 'https://')):
            raise ValidationError('Use um endereço que comece com http:// ou https://.', code='esquema')
        return link

    def clean(self):
        dados = super().clean()
        if not any(dados.get(campo) for campo in regras.PUBLICO_POR_PAPEL.values()):
            # BAN-06 (A-04); a restrição do banco garante de novo.
            raise ValidationError('Marque pelo menos um público.', code='sem_publico')
        return dados

    def save(self, commit=True):
        banner = super().save(commit=False)
        if self._imagem:
            banner.imagem, banner.imagem_tipo = self._imagem
        if commit:
            banner.save()
        return banner
