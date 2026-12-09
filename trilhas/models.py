from django.conf import settings
from django.db import models
from django.utils import timezone


class Trilha(models.Model):
    """Trilha de atividades: de etapa (da IS) ou personalizada (professor ou IS)."""

    class Etapa(models.TextChoices):
        PRE_INCUBACAO = 'pre_incubacao', 'Pré-incubação'
        INCUBACAO = 'incubacao', 'Incubação'
        DESINCUBACAO = 'desincubacao', 'Desincubação'

    class Status(models.TextChoices):
        RASCUNHO = 'rascunho', 'Rascunho'
        PUBLICADA = 'publicada', 'Publicada'
        ARQUIVADA = 'arquivada', 'Arquivada'

    titulo = models.CharField('título', max_length=200)
    descricao = models.TextField('descrição', blank=True)
    etapa = models.CharField(
        'etapa',
        max_length=20,
        choices=Etapa.choices,
        blank=True,
        default='',
        help_text='Vazio = trilha personalizada.',
    )
    status = models.CharField(
        'status', max_length=10, choices=Status.choices, default=Status.RASCUNHO,
    )
    usuario_criador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='trilhas_criadas',
        verbose_name='dono',
        help_text='Vazio nas trilhas de etapa: a dona é a IS, não um usuário.',
    )
    publicada_em = models.DateTimeField('publicada em', null=True, blank=True)
    arquivada_em = models.DateTimeField('arquivada em', null=True, blank=True)

    class Meta:
        verbose_name = 'trilha'
        verbose_name_plural = 'trilhas'
        constraints = [
            # RN-08: no máximo uma trilha por etapa.
            models.UniqueConstraint(
                fields=['etapa'],
                condition=~models.Q(etapa=''),
                name='trilha_etapa_unica',
            ),
            # Trilha de etapa não tem usuário dono; personalizada sempre tem.
            models.CheckConstraint(
                condition=(
                    (models.Q(etapa='') & models.Q(usuario_criador__isnull=False))
                    | (~models.Q(etapa='') & models.Q(usuario_criador__isnull=True))
                ),
                name='trilha_dono_conforme_tipo',
            ),
        ]

    def __str__(self):
        return self.titulo

    @property
    def e_de_etapa(self):
        return self.etapa != ''


class AtividadeTrilha(models.Model):
    """Atividade de uma trilha (TRL-04)."""

    trilha = models.ForeignKey(
        Trilha,
        on_delete=models.PROTECT,
        related_name='atividades',
        verbose_name='trilha',
    )
    titulo = models.CharField('título', max_length=200)
    descricao = models.TextField('descrição', blank=True)  # HTML limpo (TXT-01)
    ordem = models.PositiveIntegerField('ordem')
    obrigatoria = models.BooleanField('obrigatória', default=True)
    exige_validacao = models.BooleanField('exige validação', default=True)
    visivel_desde_inscricao = models.BooleanField(  # spec 3.4.5; padrão sim (decisão 7.9)
        'visível desde a inscrição', default=True,
    )
    prazo_fixo = models.DateField('prazo fixo', null=True, blank=True)
    dias_apos_inscricao = models.PositiveIntegerField(
        'dias após a inscrição', null=True, blank=True,
    )
    criada_em = models.DateTimeField('criada em', auto_now_add=True)
    arquivada_em = models.DateTimeField(
        'arquivada em', null=True, blank=True, help_text='Vazio = ativa.',
    )

    class Meta:
        verbose_name = 'atividade da trilha'
        verbose_name_plural = 'atividades da trilha'
        ordering = ['ordem', 'id']
        constraints = [
            # Nunca os dois prazos ao mesmo tempo.
            models.CheckConstraint(
                condition=(
                    models.Q(prazo_fixo__isnull=True)
                    | models.Q(dias_apos_inscricao__isnull=True)
                ),
                name='atividade_um_prazo',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(dias_apos_inscricao__isnull=True)
                    | models.Q(dias_apos_inscricao__gt=0)
                ),
                name='atividade_dias_positivo',
            ),
        ]

    def __str__(self):
        return self.titulo


class Inscricao(models.Model):
    """Inscrição de um empreendimento em uma trilha, feita pela IS."""

    class Status(models.TextChoices):
        ATIVA = 'ativa', 'Ativa'
        PAUSADA = 'pausada', 'Pausada'
        CONCLUIDA = 'concluida', 'Concluída'
        CANCELADA = 'cancelada', 'Cancelada'

    empreendimento = models.ForeignKey(
        'empreendimentos.Empreendimento',
        on_delete=models.PROTECT,
        related_name='inscricoes',
        verbose_name='empreendimento',
    )
    trilha = models.ForeignKey(
        Trilha,
        on_delete=models.PROTECT,
        related_name='inscricoes',
        verbose_name='trilha',
    )
    status = models.CharField(
        'status', max_length=10, choices=Status.choices, default=Status.ATIVA,
    )
    inscrito_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='inscricoes_realizadas',
        verbose_name='inscrito por',
        help_text='Vazio = inscrição automática feita pelo sistema.',
    )
    inscrito_em = models.DateTimeField('inscrito em', auto_now_add=True)
    pausado_em = models.DateTimeField('pausado em', null=True, blank=True)
    cancelado_em = models.DateTimeField('cancelado em', null=True, blank=True)
    reativado_em = models.DateTimeField('reativado em', null=True, blank=True)
    concluido_em = models.DateTimeField('concluído em', null=True, blank=True)
    motivo = models.TextField('motivo', blank=True)
    cancelado_por = models.ForeignKey(  # 3.5.5; vazio nas canceladas antes da v0.5
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='inscricoes_canceladas',
        verbose_name='cancelado por',
    )

    class Meta:
        verbose_name = 'inscrição'
        verbose_name_plural = 'inscrições'
        constraints = [
            # INS-07: só uma inscrição ativa ou pausada por empreendimento e trilha.
            models.UniqueConstraint(
                fields=['empreendimento', 'trilha'],
                condition=models.Q(status__in=['ativa', 'pausada']),
                name='inscricao_unica_em_andamento',
            ),
        ]

    def __str__(self):
        return f'{self.empreendimento} → {self.trilha}'

    @property
    def foi_desistencia(self):
        """INS-12: cancelada pela própria conta do empreendimento (plano 11.2)."""
        return (
            self.status == self.Status.CANCELADA
            and self.cancelado_por_id is not None
            and self.cancelado_por_id == self.empreendimento.representante_id
        )

    @property
    def rotulo_status(self):
        """3.5.5: as telas distinguem a desistência do cancelamento pela IS."""
        if self.status == self.Status.CANCELADA:
            return 'Desistência' if self.foi_desistencia else 'Cancelada pela IS'
        return self.get_status_display()


class Execucao(models.Model):
    """Andamento de uma atividade para uma inscrição (EXE-01)."""

    class Status(models.TextChoices):
        PENDENTE = 'pendente', 'Pendente'
        AGUARDANDO = 'aguardando', 'Aguardando validação'
        DEVOLVIDA = 'devolvida', 'Devolvida'
        CONCLUIDA = 'concluida', 'Concluída'

    inscricao = models.ForeignKey(
        Inscricao,
        on_delete=models.PROTECT,
        related_name='execucoes',
        verbose_name='inscrição',
    )
    atividade = models.ForeignKey(
        AtividadeTrilha,
        on_delete=models.PROTECT,
        related_name='execucoes',
        verbose_name='atividade',
    )
    status = models.CharField(
        'status', max_length=10, choices=Status.choices, default=Status.PENDENTE,
    )
    # Plano, 2.1: também é a data de disponibilidade, de que conta o prazo em dias.
    liberada_em = models.DateTimeField(
        'liberada em', null=True, blank=True, help_text='Vazio = oculta para o empreendimento.',
    )
    # Plano, 2.1: o prazo é gravado quando a execução fica disponível; "atrasada" é calculada.
    prazo = models.DateField('prazo', null=True, blank=True)
    dias_adiados = models.PositiveIntegerField('dias adiados pela pausa', default=0)
    criada_em = models.DateTimeField('criada em', auto_now_add=True)

    class Meta:
        verbose_name = 'execução'
        verbose_name_plural = 'execuções'
        ordering = ['atividade__ordem', 'atividade_id']
        constraints = [
            # 3.1.1: no máximo uma execução por inscrição e atividade.
            models.UniqueConstraint(fields=['inscricao', 'atividade'], name='execucao_unica'),
        ]

    def __str__(self):
        return f'{self.inscricao} · {self.atividade}'

    @property
    def liberada(self):
        return self.liberada_em is not None

    @property
    def atrasada(self):
        """RN-07 (spec 3.2): calculada, nunca gravada. Liberada, não Concluída, com prazo
        vencido (o dia do prazo ainda está em dia) e inscrição não pausada (INS-08).

        Diz o mesmo que `regras_execucao.filtro_atrasadas` (plano 4.4).
        """
        return (
            self.liberada
            and self.status != self.Status.CONCLUIDA
            and self.prazo is not None
            and self.prazo < timezone.localdate()
            and self.inscricao.status != Inscricao.Status.PAUSADA
        )


class HistoricoExecucao(models.Model):
    """Linha do histórico de uma execução (EXE-08). Só recebe linhas (RN-11)."""

    class Acao(models.TextChoices):
        LIBERADA = 'liberada', 'Liberada'
        MARCADA = 'marcada', 'Marcada como concluída'
        DESFEITA = 'desfeita', 'Marcação desfeita'
        VALIDADA = 'validada', 'Validada'
        DEVOLVIDA = 'devolvida', 'Devolvida'
        REABERTA = 'reaberta', 'Reaberta'

    execucao = models.ForeignKey(
        Execucao,
        on_delete=models.PROTECT,
        related_name='historico',
        verbose_name='execução',
    )
    acao = models.CharField('ação', max_length=10, choices=Acao.choices)
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='historico_execucoes',
        verbose_name='autor',
    )
    em = models.DateTimeField('em', auto_now_add=True)
    texto = models.TextField('comentário ou motivo', blank=True)  # HTML limpo (TXT-01)

    class Meta:
        verbose_name = 'linha do histórico'
        verbose_name_plural = 'histórico das execuções'
        ordering = ['em', 'id']

    def __str__(self):
        return f'{self.execucao} · {self.get_acao_display()}'
