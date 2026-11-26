from django.contrib import admin

from .models import Job


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ('title', 'company', 'status', 'job_type', 'application_deadline', 'created_at')
    list_filter = ('status', 'job_type', 'category')
    search_fields = ('title', 'company__company_display_name')