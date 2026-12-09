from django import forms

from empreendimentos.models import Empreendimento
from sgis.texto import TextoFormatadoField, texto_vazio

from . import regras
from .models import AtividadeTrilha, Inscricao, Trilha
from .regras_painel import Situacao

CLASSES_INPUT = (
    'w-full px-3.5 py-2.5 text-slate-800 bg-slate-50 border border-slate-300 '
    'rounded-lg focus:outline-none focus:border-brand focus:ring-4 focus:ring-brand/10 '
    'placeholder:text-slate-400 transition duration-150'
)


class TrilhaForm(forms.ModelForm):
    """Título e descrição da trilha personalizada (criar e editar)."""

    descricao = TextoFormatadoField(label='Descrição', required=False)  # TXT-01

    class Meta:
        model = Trilha
        fields = ['titulo', 'descricao']
        labels = {
            'titulo': 'Título',
            'descricao': 'Descrição',
        }
        widgets = {
            'titulo': forms.TextInput(attrs={
                'placeholder': 'Ex.: Gestão financeira básica',
                'autofocus': True,
                'class': CLASSES_INPUT,
            }),
        }

    def clean_titulo(self):
        titulo = self.cleaned_data['titulo'].strip()
        if not titulo:
            raise forms.ValidationError('Informe um título.')
        return titulo


SIM_NAO = (('sim', 'Sim'), ('nao', 'Não'))


def _sim_nao(rotulo, ajuda=''):
    """Sim/Não que, quando não enviado, vale Sim (A-07: obrigatória, exige validação e visível)."""
    return forms.TypedChoiceField(
        label=rotulo,
        choices=SIM_NAO,
        coerce=lambda valor: valor == 'sim',
        empty_value=True,
        required=False,
        initial='sim',
        help_text=ajuda,
        widget=forms.Select(attrs={'class': CLASSES_INPUT}),
    )


class AtividadeForm(forms.ModelForm):
    """Atividade completa: criar, ou editar com a trilha em rascunho (TRL-04)."""

    descricao = TextoFormatadoField(label='Descrição', required=False)  # TXT-01
    obrigatoria = _sim_nao('Obrigatória')
    exige_validacao = _sim_nao('Exige validação')
    visivel_desde_inscricao = _sim_nao(
        'Visível desde a inscrição',
        'Não: a atividade fica oculta até você liberá-la para cada empreendimento.',
    )

    class Meta:
        model = AtividadeTrilha
        fields = list(regras.CAMPOS_ATIVIDADE)
        labels = {
            'titulo': 'Título',
            'descricao': 'Descrição',
            'prazo_fixo': 'Prazo fixo',
            'dias_apos_inscricao': 'Ou: prazo em dias após a inscrição',
        }
        widgets = {
            'titulo': forms.TextInput(attrs={'class': CLASSES_INPUT, 'autofocus': True}),
            'prazo_fixo': forms.DateInput(attrs={'class': CLASSES_INPUT, 'type': 'date'}, format='%Y-%m-%d'),
            'dias_apos_inscricao': forms.NumberInput(attrs={'class': CLASSES_INPUT, 'min': 1}),
        }

    def clean_titulo(self):
        titulo = self.cleaned_data['titulo'].strip()
        if not titulo:
            raise forms.ValidationError('Informe um título.')
        return titulo

    def clean(self):
        cleaned = super().clean()
        # Erros presos a um campo: assim as restrições do banco não repetem a mensagem.
        if cleaned.get('prazo_fixo') and cleaned.get('dias_apos_inscricao') is not None:
            self.add_error(
                'dias_apos_inscricao',
                'Escolha só um tipo de prazo: data fixa ou dias após a inscrição.',  # A-06
            )
        dias = cleaned.get('dias_apos_inscricao')
        if dias is not None and dias < 1 and 'dias_apos_inscricao' not in self.errors:
            self.add_error('dias_apos_inscricao', 'Informe pelo menos 1 dia.')
        return cleaned


class AtividadeTextoForm(forms.ModelForm):
    """Só os textos da atividade, com a trilha publicada (A-11: o resto não muda)."""

    descricao = TextoFormatadoField(label='Descrição', required=False)  # TXT-01

    class Meta:
        model = AtividadeTrilha
        fields = list(regras.CAMPOS_TEXTO_ATIVIDADE)
        labels = AtividadeForm.Meta.labels
        widgets = {'titulo': AtividadeForm.Meta.widgets['titulo']}

    def clean_titulo(self):
        titulo = self.cleaned_data['titulo'].strip()
        if not titulo:
            raise forms.ValidationError('Informe um título.')
        return titulo


class InscricaoForm(forms.ModelForm):
    """IS inscreve um empreendimento ativo numa trilha personalizada publicada (INS-01).

    Quem salva é `regras.inscrever`. Uma trilha forjada fora da lista é recusada pelo
    próprio campo, porque o queryset já vem filtrado (A-02, A-13).
    """

    class Meta:
        model = Inscricao
        fields = ['empreendimento', 'trilha']
        widgets = {
            'empreendimento': forms.Select(attrs={'class': CLASSES_INPUT}),
            'trilha': forms.Select(attrs={'class': CLASSES_INPUT}),
        }
        error_messages = {
            'trilha': {'invalid_choice': 'Escolha uma trilha personalizada publicada.'},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['empreendimento'].queryset = (
            Empreendimento.objects.filter(desativado_em__isnull=True).order_by('nome')
        )
        self.fields['trilha'].queryset = regras.trilhas_inscriviveis().order_by('titulo')

    def clean(self):
        cleaned = super().clean()
        empreendimento = cleaned.get('empreendimento')
        trilha = cleaned.get('trilha')
        if empreendimento and trilha:
            # A-03: só conta inscrição ativa ou pausada; concluída e cancelada liberam.
            existe = Inscricao.objects.filter(
                empreendimento=empreendimento,
                trilha=trilha,
                status__in=regras.STATUS_EM_ANDAMENTO,
            ).exists()
            if existe:
                raise forms.ValidationError(
                    'Este empreendimento já está inscrito nesta trilha.'
                )
        return cleaned


class InscricaoLoteForm(forms.Form):
    """INS-10 (spec 3.8): uma trilha personalizada publicada e vários empreendimentos.

    A tela lista só os ativos, mas o campo aceita todos: um desativado enviado pelo POST,
    ou desativado depois de a tela abrir, é ignorado e contado, sem invalidar o lote
    (plano, seção 5).
    """

    trilha = forms.ModelChoiceField(
        label='Trilha',
        queryset=Trilha.objects.none(),
        widget=forms.Select(attrs={'class': CLASSES_INPUT}),
        error_messages={'invalid_choice': 'Escolha uma trilha personalizada publicada.'},
    )
    empreendimentos = forms.ModelMultipleChoiceField(
        label='Empreendimentos',
        queryset=Empreendimento.objects.order_by('nome'),
        widget=forms.CheckboxSelectMultiple,
        error_messages={'required': 'Marque pelo menos um empreendimento.'},
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['trilha'].queryset = regras.trilhas_inscriviveis().order_by('titulo')


class DefinirEtapaForm(forms.Form):
    """3.5a: a IS escolhe a etapa de um empreendimento sem etapa ativa ou pausada."""

    etapa = forms.ChoiceField(
        label='Etapa',
        choices=Trilha.Etapa.choices,
        widget=forms.Select(attrs={'class': CLASSES_INPUT}),
    )


class ComentarioExecucaoForm(forms.Form):
    """Comentário da devolução (EXE-06) e, na T9, motivo da reabertura (TXT-01).

    Só o texto: status, autor e data vêm do servidor (Art. 3.4). O form recusa o texto
    vazio para mostrar o erro no campo; a regra recusa de novo, para o POST forjado.
    """

    texto = TextoFormatadoField(label='Comentário', required=False)

    def __init__(self, *args, rotulo='Comentário', **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['texto'].label = rotulo

    def clean_texto(self):
        texto = self.cleaned_data['texto']
        if texto_vazio(texto):
            raise forms.ValidationError('Escreva o texto.', code='vazio')
        return texto


class FiltroPainelForm(forms.Form):
    """PRO-02 (spec 3.4.2; plano 3): os filtros do painel do professor, por GET."""

    situacao = forms.ChoiceField(
        label='Situação', required=False,
        widget=forms.Select(attrs={'class': CLASSES_INPUT}),
    )
    trilha = forms.ModelChoiceField(
        label='Trilha', required=False, queryset=Trilha.objects.none(), empty_label='Todas',
        widget=forms.Select(attrs={'class': CLASSES_INPUT}),
    )
    desativados = forms.BooleanField(label='Mostrar desativados', required=False)

    def __init__(self, *args, professor, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['situacao'].choices = [('', 'Todas'), *Situacao.choices]
        # Só as trilhas do professor (3.4.2); outra trilha no endereço é recusada pelo form.
        self.fields['trilha'].queryset = (
            Trilha.objects.filter(usuario_criador=professor, etapa='').order_by('titulo')
        )


class FiltroAtividadesForm(forms.Form):
    """EXE-10 (spec 3.8.2): o filtro de "Minhas atividades", por GET."""

    filtro = forms.ChoiceField(
        label='Mostrar',
        required=False,
        choices=[
            ('', 'Todas'),
            ('pendentes', 'Pendentes'),
            ('devolvidas', 'Devolvidas'),
            ('concluidas', 'Concluídas'),
            ('atrasadas', 'Atrasadas'),
        ],
        widget=forms.Select(attrs={'class': CLASSES_INPUT}),
    )
