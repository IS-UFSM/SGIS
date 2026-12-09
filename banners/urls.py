from django.urls import path

from . import views

app_name = 'banners'

urlpatterns = [
    path('<int:pk>/imagem/', views.imagem_view, name='imagem'),
]
