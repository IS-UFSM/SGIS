"""F3 · T9: o endereço da atividade passa para o fim da descrição (TRL-04; plano, 11.3).

A ida acrescenta o parágrafo `<p>Link: <a href="URL">URL</a></p>`, com o endereço escapado
e limpo por `limpar_html` (que acrescenta `target` e `rel` ao link). A reversa procura esse
parágrafo no fim da descrição, tira-o, devolve a URL para `endereco` e marca `tipo='link'`.
As outras atividades ficam com o `tipo='tarefa'` que a reversa da 0013 recria: o rótulo
Leitura não é recuperado (decisão de plano em 11.3).
"""

import html
import re

from django.db import migrations
from django.utils.html import escape

from sgis.texto import limpar_html

PARAGRAFO_LINK = re.compile(r'(?:\n\n)?<p>Link: <a href="([^"]*)"[^>]*>([^<]*)</a></p>\Z')


def para_descricao(apps, schema_editor):
    AtividadeTrilha = apps.get_model('trilhas', 'AtividadeTrilha')
    for atividade in AtividadeTrilha.objects.exclude(endereco=''):
        endereco = escape(atividade.endereco)
        paragrafo = limpar_html(f'<p>Link: <a href="{endereco}">{endereco}</a></p>')
        separador = '\n\n' if atividade.descricao else ''
        atividade.descricao = f'{atividade.descricao}{separador}{paragrafo}'
        atividade.save(update_fields=['descricao'])


def para_endereco(apps, schema_editor):
    AtividadeTrilha = apps.get_model('trilhas', 'AtividadeTrilha')
    for atividade in AtividadeTrilha.objects.filter(descricao__contains='<p>Link: <a href="'):
        achado = PARAGRAFO_LINK.search(atividade.descricao)
        if not achado or html.unescape(achado.group(1)) != html.unescape(achado.group(2)):
            continue
        atividade.endereco = html.unescape(achado.group(1))
        atividade.tipo = 'link'
        atividade.descricao = atividade.descricao[:achado.start()]
        atividade.save(update_fields=['endereco', 'tipo', 'descricao'])


class Migration(migrations.Migration):

    dependencies = [
        ('trilhas', '0011_atividade_visivel'),
    ]

    operations = [
        migrations.RunPython(para_descricao, para_endereco),
    ]
