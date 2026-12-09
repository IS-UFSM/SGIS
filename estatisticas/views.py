from django.shortcuts import render
from django.utils import timezone

from usuarios.decorators import papel_requerido
from usuarios.models import Usuario

from . import calculos


@papel_requerido(Usuario.Papel.IS)
def painel_view(request):
    """EST-01 e EST-02 (spec 3.1, 3.2, 3.5): os números do momento, só para a IS; os outros papéis, 403 (A-07)."""
    return render(request, 'estatisticas/painel.html', {
        'agora': timezone.localtime(),
        'contas': calculos.contas(),
        'empreendimentos': calculos.empreendimentos(),
        'inscricoes': calculos.inscricoes(),
        'colunas_inscricoes': [
            (calculos.ROTULOS_INSCRICOES[chave], calculos._explicar(texto))
            for chave, texto in calculos.EXPLICA_INSCRICOES.items()
        ],
        'atividades': calculos.atividades(),
        'fila': calculos.fila(),
        'professores': calculos.por_professor(),  # EST-02
        'colunas_professor': calculos.colunas_professor(),
    })
