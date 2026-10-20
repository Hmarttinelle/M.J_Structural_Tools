# projeto_estrutural/urls.py
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('calculos.urls')),
]

# O servidor de desenvolvimento disponibiliza os ficheiros enviados apenas
# quando o modo de depuração está ativo. Em produção utiliza-se serviço próprio.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)