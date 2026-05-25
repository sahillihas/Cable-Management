from django.urls import path
from django.views.generic import RedirectView
from . import views

urlpatterns = [
    # Dashboard
    path('', RedirectView.as_view(url='dashboard/', permanent=False)),
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # Authentication
    path('accounts/signup/', views.signup, name='signup'),
    
    # Customers
    path('customers/', views.customer_list, name='customer_list'),
    path('customers/add/', views.customer_form, name='customer_add'),
    path('customers/<int:pk>/edit/', views.customer_form, name='customer_edit'),
    path('customers/due/', views.customer_due_list, name='customer_due_list'),
    path('customers/search/', views.search_customer, name='search_customer'),
    path('lookup_customer/', views.lookup_customer, name='lookup_customer'),
    path('customers/<int:pk>/history/', views.customer_history, name='customer_history'),
    
    # Boxes
    path('boxes/', views.box_list, name='box_list'),
    path('boxes/add/', views.box_form, name='box_add'),
    path('boxes/<int:pk>/edit/', views.box_form, name='box_edit'),
    path('boxes/<int:box_id>/assign/', views.assign_box, name='assign_box'),
    path('boxes/<int:box_id>/unassign/', views.unassign_box, name='unassign_box'),
    path('boxes/<int:box_id>/recharge/', views.recharge_box, name='recharge_box'),
    path('boxes/<int:box_id>/repair/', views.box_repair, name='box_repair'),
    path('boxes/inventory/', views.inventory_list, name='inventory_list'),
    
    # Plans
    path('plans/', views.plan_list, name='plan_list'),
    path('plans/add/', views.plan_form, name='plan_add'),
    path('plans/<int:pk>/edit/', views.plan_form, name='plan_edit'),
    path('plans/export/', views.export_plans, name='plan_export'),
    path('plans/import/', views.import_plans, name='plan_import'),
    path('plans/<int:plan_id>/details/', views.plan_details, name='plan_details'),
    path('plans/<int:plan_id>/toggle_status/', views.toggle_plan_status, name='toggle_plan_status'),
    path('plans/by-box-type/', views.plans_by_box_type, name='plans_by_box_type'),
    
    # Service Requests
    path('service/', views.servicerequest_list, name='servicerequest_list'),
    path('service/add/', views.servicerequest_form, name='servicerequest_add'),
    path('service/<int:pk>/edit/', views.servicerequest_form, name='servicerequest_edit'),
    
    # Payments
    path('payments/', views.payment_list, name='payment_list'),
]