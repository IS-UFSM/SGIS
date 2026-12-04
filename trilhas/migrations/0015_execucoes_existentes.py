"""F5 · T1: as inscrições ativas e pausadas que já existem ganham as execuções (EXE-01; plano, 3).

Como a regra de criação faria: uma execução Pendente por atividade não arquivada. A de
atividade visível nasce liberada, com `liberada_em` na data mais recente entre a inscrição
e a criação da atividade, e o prazo contado dela (spec 3.7.2). A de atividade oculta nasce
oculta, sem prazo. Inscrições concluídas e canceladas ficam sem execuções (decisão de plano).

A reversa apaga as execuções, mas recusa se alguma já tiver histórico: aí há trabalho
registrado, que não pode ser apagado (Constituição, Art. 4.1).
"""

from datetime import timedelta

from django.db import migrations
from django.utils import timezone


def calcular_prazo(atividade, disponivel_em):
    """Cópia de `regras_execucao.calcular_prazo`: a migração não importa código que muda."""
    if atividade.prazo_fixo:
        return atividade.prazo_fixo
    if atividade.dias_apos_inscricao:
        return timezone.localdate(disponivel_em) + timedelta(days=atividade.dias_apos_inscricao)
    return None


def criar_execucoes(apps, schema_editor):
    Inscricao = apps.get_model('trilhas', 'Inscricao')
    AtividadeTrilha = apps.get_model('trilhas', 'AtividadeTrilha')
    Execucao = apps.get_model('trilhas', 'Execucao')
    novas = []
    for inscricao in Inscricao.objects.filter(status__in=['ativa', 'pausada']):
        atividades = AtividadeTrilha.objects.filter(
            trilha_id=inscricao.trilha_id, arquivada_em__isnull=True,
        )
        for atividade in atividades:
            execucao = Execucao(inscricao=inscricao, atividade=atividade)
            if atividade.visivel_desde_inscricao:
                execucao.liberada_em = max(inscricao.inscrito_em, atividade.criada_em)
                execucao.prazo = calcular_prazo(atividade, execucao.liberada_em)
            novas.append(execucao)
    Execucao.objects.bulk_create(novas)


def apagar_execucoes(apps, schema_editor):
    Execucao = apps.get_model('trilhas', 'Execucao')
    HistoricoExecucao = apps.get_model('trilhas', 'HistoricoExecucao')
    if HistoricoExecucao.objects.exists():
        raise RuntimeError(
            'Há execuções com histórico: a reversa não apaga trabalho registrado (Art. 4.1).'
        )
    Execucao.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('trilhas', '0014_execucao'),
    ]

    operations = [
        migrations.RunPython(criar_execucoes, apagar_execucoes),
    ]
