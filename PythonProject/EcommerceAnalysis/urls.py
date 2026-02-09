from django.urls import path
from . import views

urlpatterns = [
    path("", views.rq1_view, name="rq1"),
    path("rq2/", views.rq2_view, name="rq2"),
    path("rq3/", views.rq3_view, name="rq3"),
]