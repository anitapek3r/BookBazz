from django.contrib.admin.apps import AdminConfig


class BookBazzAdminConfig(AdminConfig):
    default_site = "config.admin_site.BookBazzAdminSite"
