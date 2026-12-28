from django.contrib import admin
from django.urls import include, path

from apps.api.views import demo_page

urlpatterns = [
    path("", demo_page, name="home"),
    path("demo/", demo_page, name="demo"),
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.api.urls")),
]
