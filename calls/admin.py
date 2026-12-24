from django.contrib import admin

from .models import CallLog, Contact


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ["name", "phone", "interest", "stage", "source"]
    list_filter = ["stage", "source"]
    search_fields = ["name", "phone", "interest"]


@admin.register(CallLog)
class CallLogAdmin(admin.ModelAdmin):
    list_display = ["phone", "contact", "handled_by", "created_at"]
    list_filter = ["handled_by"]
    search_fields = ["phone", "notes"]
