from django.contrib import admin
from django.utils import timezone
from django.http import HttpResponse
from django.contrib import messages
from datetime import datetime
import csv
from .models import (
    Customer, Plan, Payment, ServiceRequest, 
    Technician, BoxType, Box, BoxHistory
)

class ExportImportMixin:
    def export_as_csv(self, request, queryset):
        meta = self.model._meta
        field_names = [field.name for field in meta.fields if field.name != 'id']
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename={meta.model_name}_{datetime.now().strftime("%Y%m%d")}.csv'
        writer = csv.writer(response)
        writer.writerow(field_names)
        for obj in queryset:
            writer.writerow([getattr(obj, field) for field in field_names])
        return response
    export_as_csv.short_description = "Export selected items as CSV"

    # Placeholder for import_from_csv
    def import_from_csv(self, request):
        pass

@admin.register(Box)
class BoxAdmin(admin.ModelAdmin, ExportImportMixin):
    list_display = ('box_number', 'box_type', 'status', 'current_plan', 'plan_end_date', 'get_customer')
    list_filter = ('status', 'box_type')
    search_fields = ('box_number', 'box_assignment__customer__name', 'box_assignment__customer__customer_id')
    actions = ['export_as_csv']

    def get_customer(self, obj):
        if hasattr(obj, 'box_assignment'):
            return obj.box_assignment.customer
        return None
    get_customer.short_description = 'Customer'

@admin.register(BoxHistory)
class BoxHistoryAdmin(admin.ModelAdmin):
    list_display = ('box', 'action', 'details', 'user', 'timestamp')
    list_filter = ('action', 'timestamp')
    search_fields = ('box__box_number',)

@admin.register(BoxType)
class BoxTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)

@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin, ExportImportMixin):
    list_display = ('customer_id', 'name', 'contact', 'status', 'due_amount', 'assigned_box')
    list_filter = ('status', 'city')
    search_fields = ('customer_id', 'name', 'contact')
    actions = ['export_as_csv']

@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'box_type', 'speed', 'price', 'validity_days', 'is_active')
    search_fields = ('name',)
    list_filter = ('box_type', 'is_active')

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin, ExportImportMixin):
    list_display = ('customer', 'plan', 'amount', 'date', 'payment_method', 'status', 'received_by')
    list_filter = ('status', 'payment_method', 'date')
    search_fields = ('customer__name', 'customer__customer_id', 'transaction_id')
    actions = ['export_as_csv']

@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = ('ticket_id', 'customer', 'request_type', 'status', 'created_at', 'technician')
    list_filter = ('status', 'request_type', 'created_at')
    search_fields = ('ticket_id', 'customer__name', 'customer__customer_id')

@admin.register(Technician)
class TechnicianAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'phone', 'area', 'is_available')
    list_filter = ('is_available', 'area')
    search_fields = ('name', 'phone', 'area')