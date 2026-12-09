"""F11, plan 6: `{% selo %}` desenha o selo de status igual em toda tela (3.1.4, A-13).

Uso:
    {% selo inscricao %}                         tipo e status vêm do objeto
    {% selo 'contato' 'responsavel' %}           tipo e status escritos
    {% selo 'situacao' item.situacao item.rotulo_situacao %}   com o texto da tela
    {% selo 'etiqueta' 'destaque' 'Personalizada' %}           etiqueta sem status, só o tom
"""
from django import template

from sgis.interface import SELOS, TONS

register = template.Library()


def _tipo_e_status(objeto):
    """O tipo e o status de um objeto do sistema, e o texto próprio dele, se tiver."""
    nome = type(objeto).__name__
    if nome == 'Inscricao':
        return 'inscricao', objeto.status, objeto.rotulo_status
    if nome == 'Trilha':
        return 'trilha', objeto.status, None
    if nome == 'Execucao':
        return 'execucao', objeto.status, None
    if nome == 'Usuario':
        return 'conta', 'ativa' if objeto.is_active else 'desativada', None
    if nome == 'Empreendimento':
        return 'empreendimento', 'ativo' if objeto.ativo else 'desativado', None
    if nome == 'Banner':
        return 'banner', 'ativo' if objeto.ativo else 'desativado', None
    raise template.TemplateSyntaxError(f'{{% selo %}} não conhece {nome}.')


@register.inclusion_tag('partials/selo.html')
def selo(objeto_ou_tipo, status=None, texto=None):
    if status is None:
        tipo, status, proprio = _tipo_e_status(objeto_ou_tipo)
        texto = texto or proprio
    else:
        tipo = objeto_ou_tipo
    if tipo == 'etiqueta':
        tom = status
    else:
        padrao, tom = SELOS[(tipo, status)]
        texto = texto or padrao
    return {'texto': texto, 'classes': TONS[tom]['classes']}
