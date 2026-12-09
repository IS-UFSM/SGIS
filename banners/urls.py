from django.urls import path, re_path

from . import views

app_name = 'banners'

urlpatterns = [
    path('', views.lista_view, name='lista'),
    path('novo/', views.criar_view, name='criar'),
    path('<int:pk>/editar/', views.editar_view, name='editar'),
    re_path(r'^(?P<pk>\d+)/(?P<acao>desativar|reativar)/$', views.acao_view, name='acao'),
    path('<int:pk>/imagem/', views.imagem_view, name='imagem'),
]
