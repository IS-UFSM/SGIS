"""Regras das execuções: prazo, transições, liberação e consultas.

F5 · Execução e validação (specs/F5-execucao/spec.md, seção 3; plano, seção 4).
"""

from datetime import timedelta

from django.utils import timezone


def calcular_prazo(atividade, disponivel_em):
    """EXE-02 (spec 3.7.1 e 3.7.2): o prazo fixo, se houver; senão, a data em que a
    atividade ficou disponível mais os dias; senão, nenhum."""
    if atividade.prazo_fixo:
        return atividade.prazo_fixo
    if atividade.dias_apos_inscricao:
        return timezone.localdate(disponivel_em) + timedelta(days=atividade.dias_apos_inscricao)
    return None
