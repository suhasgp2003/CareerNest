from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Candidate, Company

admin.site.register(User, UserAdmin)
admin.site.register(Candidate)

@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ('company_display_name', 'company_username', 'otp_verified', 'is_verified')
    list_editable = ('is_verified',)