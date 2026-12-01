from django.db import migrations, models


class Migration(migrations.Migration):
    """F3 · T9: a atividade perde o tipo e o endereço (TRL-04, spec 3.4.2; decisão 7.8)."""

    dependencies = [
        ('trilhas', '0012_endereco_na_descricao'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='atividadetrilha',
            name='atividade_link_com_endereco',
        ),
        # Com default, a reversa consegue recriar a coluna em tabelas com dados (como na 0008).
        migrations.AlterField(
            model_name='atividadetrilha',
            name='tipo',
            field=models.CharField(
                choices=[('leitura', 'Leitura'), ('link', 'Link'), ('tarefa', 'Tarefa')],
                default='tarefa',
                max_length=10,
                verbose_name='tipo',
            ),
        ),
        migrations.RemoveField(
            model_name='atividadetrilha',
            name='tipo',
        ),
        migrations.RemoveField(
            model_name='atividadetrilha',
            name='endereco',
        ),
    ]
