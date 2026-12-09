"""F11 · confirmação única (spec 3.3.3; plan, seção 7).

O GET da rota de uma ação irreversível mostra esta página, e o POST executa a ação. A
página diz o que vai acontecer, o que não poderá ser desfeito e nomeia o botão com a ação.
"""
from django.shortcuts import render


def pagina_de_confirmacao(request, *, titulo, acontece, irreversivel, botao, voltar_url,
                          voltar_rotulo='Voltar', perigo=True, aviso='', ocultos=None,
                          campos=None, modelo='confirmacao.html'):
    """Desenha a confirmação. `ocultos` são pares (nome, valor) enviados no POST; `campos`,
    campos de texto opcionais (nome, rótulo), como o motivo do cancelamento."""
    return render(request, modelo, {
        'titulo': titulo,
        'acontece': acontece,
        'irreversivel': irreversivel,
        'botao': botao,
        'perigo': perigo,
        'aviso': aviso,
        'ocultos': ocultos or [],
        'campos': campos or [],
        'voltar_url': voltar_url,
        'voltar_rotulo': voltar_rotulo,
        'acao_url': request.path,
    })
