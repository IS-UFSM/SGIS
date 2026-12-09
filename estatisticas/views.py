from django.shortcuts import render
from django.utils import timezone

from usuarios.decorators import papel_requerido
from usuarios.models import Usuario

from . import calculos


def barras(numeros):
    """EST-03 (plano, seção 7): cada número com a largura da barra, proporcional ao maior."""
    maior = max((n.valor for n in numeros), default=0)
    return [(n, round(100 * n.valor / maior) if maior else 0) for n in numeros]


@papel_requerido(Usuario.Papel.IS)
def painel_view(request):
    """EST-01 e EST-02 (spec 3.1, 3.2, 3.5): os números do momento, só para a IS; os outros papéis, 403 (A-07)."""
    empreendimentos = calculos.empreendimentos()
    atividades = calculos.atividades()
    return render(request, 'estatisticas/painel.html', {
        'agora': timezone.localtime(),
        'barras_etapa': barras(empreendimentos['por_etapa']),  # EST-03
        'barras_status': barras(atividades['por_status']),
        'contas': calculos.contas(),
        'empreendimentos': empreendimentos,
        'inscricoes': calculos.inscricoes(),
        'colunas_inscricoes': [
            (calculos.ROTULOS_INSCRICOES[chave], calculos._explicar(texto))
            for chave, texto in calculos.EXPLICA_INSCRICOES.items()
        ],
        'atividades': atividades,
        'fila': calculos.fila(),
        'professores': calculos.por_professor(),  # EST-02
        'colunas_professor': calculos.colunas_professor(),
    })
