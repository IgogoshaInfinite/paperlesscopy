# шаг 1/2
# админка
from django.contrib import admin
# маршрут по регулярному выражению
from django.urls import re_path

# Корневые маршруты; ROOT_URLCONF в settings/__init__.py
urlpatterns = [
    re_path(r"^admin/", admin.site.urls),
]
# конец шага 1/2
