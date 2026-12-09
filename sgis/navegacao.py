"""F11, 3.2: destinos do menu de cada papel e a área de cada rota, num lugar só.

Cada feature que cria uma área nova acrescenta aqui o destino e as rotas dela.
"""
from django.urls import reverse

# Papel -> [(rótulo, rota, área)]. Só destinos; ações como "Nova trilha" ficam nas telas (3.2.1).
MENU = {
    'is': [
        ('Início', 'home', 'inicio'),
        ('Contas', 'contas', 'contas'),
        ('Empreendimentos', 'empreendimentos:lista', 'empreendimentos'),
        ('Trilhas', 'trilhas:todas', 'trilhas'),
        ('Inscrições', 'trilhas:inscricoes', 'inscricoes'),
        ('Fila de validação', 'trilhas:fila_validacao', 'validacao'),  # F5
        ('Banners', 'banners:lista', 'banners'),  # F10
        ('Estatísticas', 'estatisticas:painel', 'estatisticas'),  # F9
    ],
    'professor': [
        ('Painel', 'trilhas:painel', 'painel'),  # F6
        ('Minhas trilhas', 'trilhas:minhas', 'trilhas'),
        ('Fila de validação', 'trilhas:fila_validacao', 'validacao'),  # F5
    ],
    'empreendedor': [
        ('Início', 'home', 'inicio'),  # F10, decisão 7.2
        ('Minhas trilhas', 'trilhas:inscritas', 'trilhas'),
        ('Minhas atividades', 'trilhas:minhas_atividades', 'atividades'),  # F5
        ('Meu empreendimento', 'empreendimentos:perfil', 'empreendimento'),
    ],
    'admin': [],
}

# Rota -> área. Quando a área depende do papel, o valor é {papel: área}.
_PERFIL = {'is': 'empreendimentos', 'empreendedor': 'empreendimento'}
_EXECUCAO = {'empreendedor': 'atividades', 'professor': 'validacao', 'is': 'validacao'}
AREA_POR_ROTA = {
    'home': 'inicio',
    'contas': 'contas', 'criar_usuario': 'contas', 'editar_conta': 'contas',
    'redefinir_senha': 'contas', 'alterar_conta': 'contas',
    'trocar_senha': 'conta',
    'empreendimentos:lista': 'empreendimentos',
    'empreendimentos:perfil': _PERFIL, 'empreendimentos:editar': _PERFIL,
    'empreendimentos:nota_criar': _PERFIL, 'empreendimentos:situacao': _PERFIL,
    'empreendimentos:contato_novo': _PERFIL, 'empreendimentos:contato_editar': _PERFIL,
    'empreendimentos:contato_responsavel': _PERFIL, 'empreendimentos:contato_remover': _PERFIL,
    'trilhas:etapa': 'inscricoes', 'trilhas:etapa_avancar': 'inscricoes',
    'trilhas:etapa_definir': 'inscricoes',
    'trilhas:minhas': 'trilhas', 'trilhas:todas': 'trilhas', 'trilhas:inscritas': 'trilhas',
    'trilhas:criar': 'trilhas', 'trilhas:detalhe': 'trilhas', 'trilhas:editar': 'trilhas',
    'trilhas:acao': 'trilhas', 'trilhas:atividade_criar': 'trilhas',
    'trilhas:atividade_editar': 'trilhas', 'trilhas:atividade_apagar': 'trilhas',
    'trilhas:atividade_arquivar': 'trilhas', 'trilhas:atividade_mover': 'trilhas',
    'trilhas:liberacao': 'trilhas', 'trilhas:execucao_liberar': 'trilhas',
    'trilhas:desistir': 'trilhas',
    'trilhas:inscricoes': 'inscricoes', 'trilhas:inscricoes_lote': 'inscricoes',
    'trilhas:alterar_inscricao': 'inscricoes',
    'trilhas:painel': 'painel',
    'trilhas:fila_validacao': 'validacao',
    'trilhas:minhas_atividades': 'atividades',
    'trilhas:execucao': _EXECUCAO, 'trilhas:execucao_acao': _EXECUCAO,
    'estatisticas:painel': 'estatisticas',
    'banners:lista': 'banners', 'banners:criar': 'banners', 'banners:editar': 'banners',
    'banners:acao': 'banners',
}


def area_atual(request):
    """A área da rota aberta, para o papel de quem está logado; vazia se não há uma."""
    rota = getattr(getattr(request, 'resolver_match', None), 'view_name', None)
    area = AREA_POR_ROTA.get(rota, '')
    if isinstance(area, dict):
        area = area.get(getattr(request.user, 'papel', None), '')
    return area


def itens_do_menu(usuario):
    """Os destinos do papel, com o endereço já montado (3.2.1)."""
    itens = []
    for rotulo, rota, area in MENU.get(usuario.papel, []):
        if rota == 'empreendimentos:perfil':
            empreendimento = getattr(usuario, 'empreendimento', None)
            if empreendimento is None:
                continue
            url = reverse(rota, args=[empreendimento.pk])
        else:
            url = reverse(rota)
        itens.append({'rotulo': rotulo, 'url': url, 'area': area})
    return itens
