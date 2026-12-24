from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from calls import views
from calls.forms import StaffLoginForm

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="login.html",
            authentication_form=StaffLoginForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", views.dashboard, name="dashboard"),
    path("contacts/", views.contact_list, name="contacts"),
    path("contacts/new/", views.contact_edit, name="contact_new"),
    path("contacts/<int:pk>/", views.contact_edit, name="contact_edit"),
    path("api/incoming/", views.incoming, name="incoming"),
    path("api/calls/<int:call_id>/save/", views.save_call, name="save_call"),
]
