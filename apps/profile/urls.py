from django.urls import path
from .views import DeleteAllDataView, ExportDataView, ProfileView, SettingsView

urlpatterns = [
    path("account/profile/", ProfileView.as_view(), name="account-profile"),
    path("account/settings/", SettingsView.as_view(), name="account-settings"),
    path("account/export/", ExportDataView.as_view(), name="account-export"),
    path("account/delete-all/", DeleteAllDataView.as_view(), name="account-delete-all"),
]
