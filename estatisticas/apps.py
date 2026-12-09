from django.apps import AppConfig


class EstatisticasConfig(AppConfig):
    """F9: painel de estatísticas da IS. Só lê dados de outros apps; não tem models (Art. 4.3)."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'estatisticas'
