from django.conf import settings
from django.db import models
from django.db.models import Q


class Banner(models.Model):
    """Banner do Início (BAN-01). Não é apagado; é desativado (BAN-04, decisão 7.5)."""

    # BAN-02: a imagem fica no banco, porque o disco do Render é apagado a cada implantação.
    imagem = models.BinaryField('imagem')
    imagem_tipo = models.CharField('tipo da imagem', max_length=20)  # image/png ou image/jpeg
    titulo = models.CharField('título', max_length=120)
    texto_alternativo = models.CharField('texto alternativo', max_length=250)
    link = models.URLField('link', blank=True)  # só http e https (3.1.3), conferido no form
    ordem = models.PositiveIntegerField('ordem', default=1)
    # BAN-06: público por papel, pelo menos um marcado.
    para_empreendedores = models.BooleanField('mostrar para empreendedores', default=False)
    para_professores = models.BooleanField('mostrar para professores', default=False)
    para_is = models.BooleanField('mostrar para a IS', default=False)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='banners_criados',
        verbose_name='criado por',
    )
    criado_em = models.DateTimeField('criado em', auto_now_add=True)
    desativado_em = models.DateTimeField(
        'desativado em',
        null=True,
        blank=True,
        help_text='Nulo = ativo. Preenchido = data da desativação.',
    )

    class Meta:
        verbose_name = 'banner'
        verbose_name_plural = 'banners'
        # Ordem empatada: o mais antigo primeiro (plan, seção 2).
        ordering = ['ordem', 'id']
        constraints = [
            models.CheckConstraint(
                condition=Q(para_empreendedores=True) | Q(para_professores=True) | Q(para_is=True),
                name='banner_com_publico',
            ),
        ]

    def __str__(self):
        return self.titulo

    @property
    def ativo(self):
        return self.desativado_em is None
