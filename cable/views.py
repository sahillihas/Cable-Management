from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate
from django.db import models
from django.db.models import Q, Min, Max, Avg, Count
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.contrib import messages
from datetime import datetime
import pytz
from django.views.decorators.http import require_http_methods
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.decorators import login_required
import csv
from .models import Plan, BoxType, Box
from .forms import PlanForm
import json
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator
from django.db import transaction
import csv
import json
from datetime import timedelta, datetime
import pytz

from .models import (
    Customer, Plan, Payment, ServiceRequest, Technician, 
    Box, BoxType, BoxHistory
)
from .forms import (
    CustomerForm, ServiceRequestForm, SignUpForm, PlanForm, 
    BoxForm, BoxAssignmentForm, BoxRechargeForm, TechnicianForm
)

def signup(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Log the user in after successful signup
            raw_password = form.cleaned_data.get('password1')
            user = authenticate(username=user.username, password=raw_password)
            login(request, user)
            messages.success(request, 'Account created successfully!')
            return redirect('dashboard')
    else:
        form = SignUpForm()
    return render(request, 'registration/signup.html', {'form': form})

@login_required
def dashboard(request):
    """View for dashboard"""
    today = timezone.now().date()
    tomorrow = today + timezone.timedelta(days=1)
    
    # Get due boxes
    due_boxes = Box.objects.filter(
        Q(status='assigned') & 
        Q(plan_end_date__lte=today)
    ).select_related(
        'box_type',
        'current_plan',
        'box_assignment'  # FIXED: use the correct related field
    ).order_by('plan_end_date')
    
    # Get pending service requests
    open_requests = ServiceRequest.objects.filter(
        status__in=['open', 'assigned', 'in_progress']
    ).select_related('customer', 'technician').order_by('-created_at')[:5]
    
    # Calculate statistics
    total_customers = Customer.objects.count()
    active_customers = Customer.objects.filter(assigned_box__isnull=False).count()
    
    context = {
        'due_boxes': due_boxes[:5],
        'past_due_count': due_boxes.filter(plan_end_date__lt=today).count(),
        'open_requests': open_requests,
        'total_customers': total_customers,
        'active_customers': active_customers,
    }
    return render(request, 'cable/dashboard.html', context)

@login_required
def customer_list(request):
    # Get filter parameters
    search_query = request.GET.get('search', '')
    status_filter = request.GET.get('status', '')
    sort_by = request.GET.get('sort', 'customer_id')
    
    today = timezone.now().date()
    
    # Base queryset
    customers = Customer.objects.select_related(
        'assigned_box__box_type',
        'assigned_box__current_plan'
    ).all()
    
    # Apply search
    if search_query:
        customers = customers.filter(
            Q(customer_id__icontains=search_query) |
            Q(name__icontains=search_query) |
            Q(contact__icontains=search_query) |
            Q(area__icontains=search_query)
        )
    
    # Apply status filter
    if status_filter:
        if status_filter == 'active':
            customers = customers.filter(
                assigned_box__isnull=False,
                assigned_box__plan_end_date__gt=today
            )
        elif status_filter == 'due':
            customers = customers.filter(
                assigned_box__isnull=False,
                assigned_box__plan_end_date__lte=today
            )
        elif status_filter == 'no_box':
            customers = customers.filter(assigned_box__isnull=True)
            customers = customers.filter(assigned_box__isnull=True)
    
    # Apply sorting
    sort_field = sort_by.lstrip('-')
    sort_direction = 'desc' if sort_by.startswith('-') else 'asc'
    sort_field_mapping = {
        'customer_id': 'customer_id',
        'name': 'name',
        'box_number': 'assigned_box__box_number',
        'box_type': 'assigned_box__box_type__name',
        'plan_end_date': 'assigned_box__plan_end_date',
        'due_amount': 'due_amount',
    }
    
    order_by = sort_field_mapping.get(sort_field, 'customer_id')
    if sort_direction == 'desc':
        order_by = f'-{order_by}'
    customers = customers.order_by(order_by)
    
    # Calculate statistics
    total_customers = customers.count()
    active_customers = customers.filter(
        assigned_box__isnull=False,
        assigned_box__plan_end_date__gt=today
    ).count()

    stats = {
        'total_customers': total_customers,
        'active_customers': active_customers,
        'new_customers': customers.filter(assigned_box__isnull=True).count(),
        'past_due_customers': customers.filter(
            assigned_box__isnull=False,
            assigned_box__plan_end_date__lt=today
        ).count(),
            'total_due': customers.aggregate(total=models.Sum('due_amount'))['total'] or 0
        }
    
    context = {
        'customers': customers,
        'stats': stats,
        'search_query': search_query,
        'status_filter': status_filter,
        'current_sort': sort_by
    }
    
    return render(request, 'cable/customer_list.html', context)

@login_required
def customer_form(request, pk=None):
    """View for adding/editing customer"""
    if pk:
        customer = get_object_or_404(Customer, pk=pk)
    else:
        customer = None
        
    if request.method == 'POST':
        form = CustomerForm(request.POST, instance=customer)
        if form.is_valid():
            try:
                with transaction.atomic():
                    customer = form.save()
                    
                    # Set initial status
                    if not customer.status:
                        customer.status = 'new'
                        customer.save()
                    
                    messages.success(
                        request, 
                        f'Successfully {"updated" if pk else "added"} customer {customer.name}'
                    )
                    return redirect('customer_list')
            except Exception as e:
                messages.error(request, f'Error saving customer: {str(e)}')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{field.title()}: {error}')
    else:
        form = CustomerForm(instance=customer)
    
    context = {
        'form': form,
        'customer': customer,
        'title': f'{"Edit" if customer else "Add"} Customer'
    }
    return render(request, 'cable/customer_form.html', context)

@login_required
def servicerequest_list(request):
    # Get filter parameters
    search_query = request.GET.get('search', '')
    status_filter = request.GET.get('status', '')
    technician_filter = request.GET.get('technician', '')
    
    # Base queryset
    requests = ServiceRequest.objects.select_related(
        'customer',
        'technician'
    ).all().order_by('-created_at')
    
    # Apply filters
    if search_query:
        requests = requests.filter(
            Q(ticket_id__icontains=search_query) |
            Q(customer__name__icontains=search_query) |
            Q(customer__customer_id__icontains=search_query) |
            Q(customer_name__icontains=search_query) |
            Q(technician__name__icontains=search_query)
        )
    
    if status_filter:
        requests = requests.filter(status=status_filter)
    
    if technician_filter:
        requests = requests.filter(technician_id=technician_filter)
    
    # Calculate statistics
    stats = {
        'total_requests': requests.count(),
        'completed_requests': requests.filter(status='completed').count(),
        'in_progress_requests': requests.filter(status__in=['assigned', 'in_progress']).count(),
        'pending_requests': requests.filter(status='open').count()
    }
    
    context = {
        'requests': requests,
        'stats': stats,
        'search_query': search_query,
        'status_filter': status_filter,
        'technician_filter': technician_filter,
        'STATUS_CHOICES': ServiceRequest.STATUS_CHOICES,
        'technicians': Technician.objects.all()
    }
    
    return render(request, 'cable/servicerequest_list.html', context)

@login_required
def servicerequest_form(request, pk=None):
    if pk:
        service_request = get_object_or_404(ServiceRequest.objects.select_related(
            'customer', 'technician', 'preferred_plan'
        ), pk=pk)
    else:
        service_request = ServiceRequest(status='open')  # Set default status for new requests

    if request.method == 'POST':
        form = ServiceRequestForm(request.POST, instance=service_request)
        try:
            if form.is_valid():
                with transaction.atomic():
                    service_request = form.save(commit=False)
                    service_request.updated_by = request.user
                    if not service_request.pk:
                        service_request.created_by = request.user
                    
                    # Set initial status for new requests
                    if not service_request.pk:
                        service_request.status = 'open'  # Set default status
                    
                    # Auto-generate ticket ID for new requests
                    if not service_request.pk and not service_request.ticket_id:
                        last_ticket = ServiceRequest.objects.select_for_update().order_by('-ticket_id').first()
                        if last_ticket and last_ticket.ticket_id and last_ticket.ticket_id.startswith('SR'):
                            next_num = int(last_ticket.ticket_id[2:]) + 1
                        else:
                            next_num = 1
                        service_request.ticket_id = f'SR{next_num:06d}'
                    
                    # Update timestamps based on status changes
                    if service_request.pk:
                        old_request = ServiceRequest.objects.get(pk=service_request.pk)
                        if old_request.status != service_request.status:
                            if service_request.status == 'assigned':
                                service_request.assigned_at = timezone.now()
                            elif service_request.status == 'closed':
                                service_request.resolved_at = timezone.now()
                    
                    # Handle new connection requests
                    if service_request.request_type == 'new_connection':
                        # Create new customer if not exists
                        if not service_request.customer:
                            customer = Customer.objects.create(
                                name=form.cleaned_data['new_connection_name'],
                                contact=form.cleaned_data['new_connection_phone'],
                                area=form.cleaned_data['new_connection_address'],
                                email=form.cleaned_data.get('new_connection_email'),
                                status='new'
                            )
                            service_request.customer = customer
                    
                    service_request.save()
                    
                    action = 'created' if not pk else 'updated'
                    messages.success(request, f'Service request {service_request.ticket_id} has been {action} successfully.')
                    return redirect('servicerequest_list')
            else:
                for field, errors in form.errors.items():
                    for error in errors:
                        messages.error(request, f'{field.title()}: {error}')
        except Exception as e:
            messages.error(request, f'Error saving service request: {str(e)}')
    else:
        form = ServiceRequestForm(instance=service_request)
    
    context = {
        'form': form,
        'service_request': service_request,
        'title': 'Edit Service Request' if pk else 'New Service Request',
        'REQUEST_TYPES': ServiceRequest.REQUEST_TYPES,
        'COMPLAINT_CATEGORIES': ServiceRequest.COMPLAINT_CATEGORIES,
        'STATUS_CHOICES': ServiceRequest.STATUS_CHOICES,
        'PRIORITY_CHOICES': ServiceRequest.PRIORITY_CHOICES,
        'plans': Plan.objects.filter(is_active=True),
        'technicians': Technician.objects.filter(is_available=True)
    }
    return render(request, 'cable/servicerequest_form.html', context)

@login_required
def search_customer(request):
    """General customer search endpoint"""
    query = request.GET.get('q', '')
    if query:
        customers = Customer.objects.filter(
            Q(customer_id__icontains=query) |
            Q(name__icontains=query) |
            Q(assigned_box__box_number__icontains=query)
        ).select_related('assigned_box')[:5]
        results = [{
            'id': c.id,
            'text': f"{c.customer_id} - {c.name} {f'(Box: {c.assigned_box.box_number})' if c.assigned_box else ''}"
        } for c in customers]
        return JsonResponse({'results': results})
    return JsonResponse({'results': []})

@login_required
def lookup_customer(request):
    """Advanced customer search endpoint for service requests"""
    search_type = request.GET.get('type', '')
    value = request.GET.get('value', '').strip()
    
    if not value:
        return JsonResponse({'error': 'Please enter a search value'})

    # Build query based on search type
    query = Q()
    if search_type == 'customer_id':
        query = Q(customer_id__icontains=value)
    elif search_type == 'name':
        query = Q(name__icontains=value)
    elif search_type == 'contact':
        query = Q(contact__icontains=value)
    elif search_type == 'address':
        query = Q(area__icontains=value) | Q(house_number__icontains=value)
    
    try:
        # Perform search
        customers = Customer.objects.filter(query).select_related('assigned_box__box_type')[:5]
        
        if not customers:
            return JsonResponse({'error': 'No customers found'})
        
        results = []
        for customer in customers:
            result = {
                'id': customer.id,
                'customer_id': customer.customer_id,
                'name': customer.name,
                'phone': customer.contact,
                'address': f"{customer.house_number}, {customer.area}",
                'box_number': customer.assigned_box.box_number if customer.assigned_box else None,
                'box_type': customer.assigned_box.box_type.name if customer.assigned_box and customer.assigned_box.box_type else None
            }
            results.append(result)
            
        return JsonResponse(results[0] if len(results) == 1 else {'results': results})
    except Exception as e:
        return JsonResponse({'error': str(e)})

@login_required
def plan_details(request, plan_id):
    """AJAX endpoint to get detailed plan information including usage stats"""
    try:
        plan = Plan.objects.select_related('box_type').get(id=plan_id)
        
        # Get box assignments with this plan
        assignments = Box.objects.filter(current_plan=plan)
        active_assignments = assignments.filter(status='assigned', plan_end_date__gt=timezone.now().date())
        
        # Calculate revenue (from payments with this plan)
        revenue = Payment.objects.filter(plan=plan).aggregate(
            total=models.Sum('amount')
        )['total'] or 0
        
        data = {
            'id': plan.id,
            'name': plan.name,
            'box_type': plan.box_type.name,
            'speed': plan.speed,
            'price': float(plan.price),
            'validity_days': plan.validity_days,
            'is_active': True,  # Add is_active field to Plan model if not exists
            'created_at': plan.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'modified_at': plan.modified_at.strftime('%Y-%m-%d %H:%M:%S'),
            'stats': {
                'total_subscriptions': assignments.count(),
                'active_subscriptions': active_assignments.count(),
                'revenue_generated': float(revenue)
            }
        }
        return JsonResponse(data)
    except Plan.DoesNotExist:
        return JsonResponse({'error': 'Plan not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
def plan_list(request):
    # Get filter parameters
    box_type = request.GET.get('box_type', '')
    sort_by = request.GET.get('sort', 'name')
    
    # Base queryset - only show active plans by default
    plans = Plan.objects.select_related('box_type').filter(is_active=True)
    
    # Apply box type filter
    if box_type:
        plans = plans.filter(box_type_id=box_type)
    
    # Apply sorting
    sort_mapping = {
        'name': 'name',
        '-name': '-name',
        'price': 'price',
        '-price': '-price',
        'speed': 'speed',
        '-speed': '-speed',
        'type': 'box_type__name',
        '-type': '-box_type__name',
    }
    
    if sort_by in sort_mapping:
        plans = plans.order_by(sort_mapping[sort_by])
    
    today = timezone.now().date()
    
    # Get summary stats for active subscriptions
    # A box is considered to have an active subscription if:
    # 1. It has a current plan
    # 2. It is assigned to a customer
    # 3. The plan has not expired
    active_subscriptions = Box.objects.filter(
        status='assigned',
        current_plan__isnull=False,
        plan_end_date__gt=today
    ).count()
    
    # Calculate recent revenue (last 30 days)
    revenue = Payment.objects.filter(
        date__gte=today - timezone.timedelta(days=30)
    ).aggregate(
        total=models.Sum('amount')
    )['total'] or 0
    
    # Calculate plan usage statistics
    plan_stats = Plan.objects.aggregate(
        total_plans=Count('id'),
        active_plans=Count('id', filter=Q(is_active=True)),
        min_price=Min('price'),
        max_price=Max('price'),
        avg_speed=Avg('speed')
    )
    
    stats = {
        'total_plans': plan_stats['total_plans'],
        'active_plans': plan_stats['active_plans'],
        'box_types': BoxType.objects.count(),
        'active_subscriptions': active_subscriptions,
        'monthly_revenue': revenue,
        'price_range': {
            'min_price': plan_stats['min_price'],
            'max_price': plan_stats['max_price']
        },
        'avg_speed': plan_stats['avg_speed']
    }
    
    context = {
        'plans': plans,
        'stats': stats,
        'box_types': BoxType.objects.all(),
        'selected_box_type': box_type,
        'sort_options': [
            {'value': 'name', 'label': 'Name'},
            {'value': '-name', 'label': 'Name (Desc)'},
            {'value': 'price', 'label': 'Price'},
            {'value': '-price', 'label': 'Price (Desc)'},
            {'value': 'speed', 'label': 'Speed'},
            {'value': '-speed', 'label': 'Speed (Desc)'},
            {'value': 'type', 'label': 'Box Type'},
            {'value': '-type', 'label': 'Box Type (Desc)'},
        ],
        'current_sort': sort_by
    }
    
    return render(request, 'cable/plan_list.html', context)

@login_required
def payment_list(request):
    # Get filter parameters
    search_query = request.GET.get('search', '')
    customer_id = request.GET.get('customer_id', '')
    plan_id = request.GET.get('plan_id', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    
    # Base queryset with all necessary relations
    payments = Payment.objects.select_related(
        'box',
        'customer',
        'plan',
        'received_by'
    ).all().order_by('-date')
    
    # Apply filters
    if search_query:
        payments = payments.filter(
            Q(customer__name__icontains=search_query) |
            Q(customer__customer_id__icontains=search_query) |
            Q(plan__name__icontains=search_query) |
            Q(transaction_id__icontains=search_query)
        )
    
    if customer_id:
        payments = payments.filter(customer_id=customer_id)
    
    if plan_id:
        payments = payments.filter(plan_id=plan_id)
    
    # Handle date filters with timezone awareness
    if date_from:
        try:
            date_from = timezone.make_aware(
                datetime.strptime(date_from, '%Y-%m-%d')
            )
            payments = payments.filter(date__gte=date_from)
        except (ValueError, TypeError):
            messages.warning(request, 'Invalid "from" date format')
    
    if date_to:
        try:
            # Make the end date inclusive by setting it to the end of the day
            date_to = timezone.make_aware(
                datetime.strptime(date_to, '%Y-%m-%d')
            ).replace(hour=23, minute=59, second=59)
            payments = payments.filter(date__lte=date_to)
        except (ValueError, TypeError):
            messages.warning(request, 'Invalid "to" date format')

    # Calculate statistics
    total_payments = payments.count()
    total_amount = payments.aggregate(total=models.Sum('amount'))['total'] or 0
    
    context = {
        'payments': payments,
        'total_payments': total_payments,
        'total_amount': total_amount,
        'search_query': search_query,
        'customer_id': customer_id,
        'plan_id': plan_id,
        'date_from': date_from,
        'date_to': date_to,
        'customers': Customer.objects.all(),
        'plans': Plan.objects.all()
    }
    
    return render(request, 'cable/payment_list.html', context)

@login_required
def customer_history(request, pk):
    customer = get_object_or_404(Customer.objects.select_related('assigned_box', 'assigned_box__box_type'), pk=pk)
    
    # Get all related history with necessary relations
    payments = Payment.objects.filter(customer=customer).select_related('plan', 'box').order_by('-date')
    service_requests = ServiceRequest.objects.filter(customer=customer).order_by('-created_at')
    box_history = []

    # Get box history from only this customer's boxes
    customer_boxes = set(payments.values_list('box_id', flat=True))
    if customer.assigned_box:
        customer_boxes.add(customer.assigned_box.id)
        
    if customer_boxes:
        box_history = BoxHistory.objects.filter(box_id__in=customer_boxes).select_related('box', 'user').order_by('-timestamp')
        box_history = box_history.select_related('box', 'user').order_by('-timestamp')

    history = []
    # Add payments to history
    for payment in payments:
        history.append({
            'date': payment.date.strftime('%Y-%m-%d'),
            'type': 'payment',
            'action': f'Payment of ₹{payment.amount} for {payment.plan.name if payment.plan else "Unknown Plan"}',
            'details': f'Method: {payment.payment_method}, Status: {payment.status}'
        })
    
    # Add service requests to history
    for sr in service_requests:
        history.append({
            'date': sr.created_at.strftime('%Y-%m-%d'),
            'type': 'service',
            'action': f'Service Request ({sr.request_type})',
            'details': f'Status: {sr.status}, {sr.description}'
        })
    
    # Add box history to history
    if customer.assigned_box:
        for bh in box_history:
            history.append({
                'date': bh.timestamp.strftime('%Y-%m-%d'),
                'type': 'box',
                'action': f'Box {bh.box.box_number} {bh.action}',
                'details': bh.details
            })
    
    # Sort history by date, most recent first
    history = sorted(history, key=lambda x: x['date'], reverse=True)
    
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'customer': {
                'id': customer.id,
                'customer_id': customer.customer_id,
                'name': customer.name,
                'contact': customer.contact,
                'area': customer.area,
                'box': customer.assigned_box.box_number if customer.assigned_box else None,
                'box_type': customer.assigned_box.box_type.name if customer.assigned_box and customer.assigned_box.box_type else None
            },
            'history': history
        })
    
    # Regular request - render template
    context = {
        'customer': customer,
        'history': history,
        'today': timezone.now().date()
    }
    return render(request, 'cable/customer_history.html', context)

@login_required
def box_list(request):
    # Get filter parameters
    search_query = request.GET.get('search', '')
    status_filter = request.GET.get('status', '')
    sort_by = request.GET.get('sort', 'box_number')
    
    # Base queryset
    boxes = Box.objects.select_related(
        'box_type',
        'current_plan'
    ).all()
    
    # Apply search
    if search_query:
        boxes = boxes.filter(
            Q(box_number__icontains=search_query) |
            Q(box_type__name__icontains=search_query) |
            Q(current_plan__name__icontains=search_query) |
            Q(box_assignment__name__icontains=search_query)
        )
    
    # Apply status filter
    today = timezone.now().date()
    if status_filter:
        if status_filter == 'assigned':
            boxes = boxes.filter(status='assigned')
        elif status_filter == 'available':
            boxes = boxes.filter(status='available')
        elif status_filter == 'faulty':
            boxes = boxes.filter(status='faulty')
        elif status_filter == 'maintenance':
            boxes = boxes.filter(status='maintenance')
        elif status_filter == 'due':
            boxes = boxes.filter(status='assigned', plan_end_date__lte=today)
        elif status_filter == 'past_due':
            boxes = boxes.filter(status='assigned', plan_end_date__lt=today)
        elif status_filter == 'due_today':
            boxes = boxes.filter(status='assigned', plan_end_date=today)
    
    # Apply sorting
    sort_field = sort_by.lstrip('-')
    sort_direction = 'desc' if sort_by.startswith('-') else 'asc'
    sort_field_mapping = {
        'box_number': 'box_number',
        'box_type': 'box_type__name',
        'customer': 'box_assignment__name',
        'status': 'status',
        'plan_end_date': 'plan_end_date',
    }
    
    order_by = sort_field_mapping.get(sort_field, 'box_number')
    if sort_direction == 'desc':
        order_by = f'-{order_by}'
    boxes = boxes.order_by(order_by)
    
    # Calculate statistics
    total_boxes = boxes.count()
    active_boxes = boxes.filter(status='assigned').count()
    available_boxes = boxes.filter(status='available').count()
    due_boxes = boxes.filter(status='assigned', plan_end_date__lte=today).count()
    past_due_boxes = boxes.filter(status='assigned', plan_end_date__lt=today).count()
    due_today_boxes = boxes.filter(status='assigned', plan_end_date=today).count()
    maintenance_boxes = boxes.filter(status='maintenance').count()
    faulty_boxes = boxes.filter(status='faulty').count()

    stats = {
        'total_boxes': total_boxes,
        'active_boxes': active_boxes,
        'available_boxes': available_boxes,
        'assigned_boxes': active_boxes,
        'due_boxes': due_boxes,
        'due_today_boxes': due_today_boxes,
        'past_due_boxes': past_due_boxes,
        'maintenance_boxes': maintenance_boxes,
        'faulty_boxes': faulty_boxes,
    }
    
    context = {
        'boxes': boxes,
        'stats': stats,
        'search_query': search_query,
        'status_filter': status_filter,
        'current_sort': sort_by,
        'today': today,  # Add today to context for the template
    }
    
    return render(request, 'cable/box_list.html', context)

@login_required
def box_form(request, pk=None):
    """View for adding/editing box"""
    if pk:
        box = get_object_or_404(Box, pk=pk)
    else:
        box = None
        
    if request.method == 'POST':
        form = BoxForm(request.POST, instance=box)
        if form.is_valid():
            try:
                with transaction.atomic():
                    box = form.save()
                    
                    messages.success(
                        request, 
                        f'Successfully {"updated" if pk else "added"} box {box.box_number}'
                    )
                    return redirect('box_list')
            except Exception as e:
                messages.error(request, f'Error saving box: {str(e)}')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{field.title()}: {error}')
    else:
        form = BoxForm(instance=box)
    
    context = {
        'form': form,
        'box': box,
        'title': f'{"Edit" if box else "Add"} Box'
    }
    return render(request, 'cable/box_form.html', context)

@login_required
def technician_list(request):
    # Get filter parameters
    search_query = request.GET.get('search', '')
    status_filter = request.GET.get('status', '')
    sort_by = request.GET.get('sort', 'name')
    
    # Base queryset
    technicians = Technician.objects.all()
    
    # Apply search
    if search_query:
        technicians = technicians.filter(
            Q(name__icontains=search_query) |
            Q(contact__icontains=search_query) |
            Q(email__icontains=search_query)
        )
    
    # Apply status filter
    if status_filter:
        technicians = technicians.filter(status=status_filter)
    
    # Apply sorting
    sort_mapping = {
        'name': 'name',
        '-name': '-name',
        'email': 'email',
        '-email': '-email',
        'contact': 'contact',
        '-contact': '-contact',
    }
    
    if sort_by in sort_mapping:
        technicians = technicians.order_by(sort_mapping[sort_by])
    
    context = {
        'technicians': technicians,
        'search_query': search_query,
        'status_filter': status_filter,
        'current_sort': sort_by
    }
    
    return render(request, 'cable/technician_list.html', context)

@login_required
def technician_form(request, pk=None):
    """View for adding/editing technician"""
    if pk:
        technician = get_object_or_404(Technician, pk=pk)
    else:
        technician = None
        
    if request.method == 'POST':
        form = TechnicianForm(request.POST, instance=technician)
        if form.is_valid():
            try:
                with transaction.atomic():
                    technician = form.save()
                    
                    messages.success(
                        request, 
                        f'Successfully {"updated" if pk else "added"} technician {technician.name}'
                    )
                    return redirect('technician_list')
            except Exception as e:
                messages.error(request, f'Error saving technician: {str(e)}')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{field.title()}: {error}')
    else:
        form = TechnicianForm(instance=technician)
    
    context = {
        'form': form,
        'technician': technician,
        'title': f'{"Edit" if technician else "Add"} Technician'
    }
    return render(request, 'cable/technician_form.html', context)

@login_required
def recharge_box(request, box_id):
    box = get_object_or_404(Box, id=box_id)
    if not box.box_assignment:
        messages.error(request, "Cannot recharge a box that is not assigned to a customer")
        return redirect('box_list')

    if request.method == 'POST':
        form = BoxRechargeForm(request.POST, box=box)
        if form.is_valid():
            try:
                with transaction.atomic():
                    plan = form.cleaned_data['plan']
                    months = form.cleaned_data['months']
                    
                    # Create payment record
                    payment = Payment.objects.create(
                        box=box,
                        customer=box.box_assignment,
                        amount=plan.price * months,
                        plan=plan,
                        payment_method=form.cleaned_data['payment_method'],
                        transaction_id=form.cleaned_data.get('transaction_id', ''),
                        status='success',
                        remarks=form.cleaned_data.get('remarks', ''),
                        date=timezone.now(),
                        received_by=request.user
                    )
                    
                    # Recharge box and update history
                    box.recharge(plan, months, request.user)
                    messages.success(request, f'Box successfully recharged for {months} months')
                    return redirect('customer_list')
            except Exception as e:
                messages.error(request, f'Error processing recharge: {str(e)}')
    else:
        form = BoxRechargeForm(box=box)
        form.fields['plan'].queryset = Plan.objects.filter(box_type=box.box_type, is_active=True)

    context = {
        'form': form,
        'box': box
    }
    return render(request, 'cable/recharge_box.html', context)

@login_required
def customer_due_list(request):
    """View for list of customers with due payments"""
    today = timezone.now().date()
    
    # Get all customers with due boxes
    customers = Customer.objects.select_related(
        'assigned_box__box_type',
        'assigned_box__current_plan'
    ).filter(
        assigned_box__isnull=False,
        assigned_box__plan_end_date__lte=today
    ).order_by('assigned_box__plan_end_date')
    
    # Calculate statistics
    total_due = customers.aggregate(
        total=models.Sum('assigned_box__current_plan__price')
    )['total'] or 0
    
    stats = {
        'total_customers': customers.count(),
        'total_amount': total_due,
        'past_due': customers.filter(
            assigned_box__plan_end_date__lt=today
        ).count(),
        'due_today': customers.filter(
            assigned_box__plan_end_date=today
        ).count()
    }
    
    context = {
        'customers': customers,
        'stats': stats
    }
    
    return render(request, 'cable/customer_due_list.html', context)

@login_required
def assign_box(request, box_id):
    box = get_object_or_404(Box, id=box_id)
    
    # Check if box is already assigned
    if box.customer:
        messages.warning(request, f'Box {box.box_number} is already assigned to {box.customer}')
        return redirect('box_list')
    
    if request.method == 'POST':
        customer_id = request.POST.get('customer')
        try:
            customer = Customer.objects.get(id=customer_id)
            box.assign_to_customer(customer)
            messages.success(request, f'Box {box.box_number} assigned to {customer}')
            return redirect('recharge_box', box_id=box.id)
        except Exception as e:
            messages.error(request, str(e))
            return redirect('assign_box', box_id=box_id)
    
    # For GET requests, show the assignment form
    unassigned_customers = Customer.objects.filter(assigned_box__isnull=True)
    if not unassigned_customers.exists():
        messages.warning(request, 'No customers without boxes found. Add a new customer first.')
        return redirect('customer_form')
        
    context = {
        'box': box,
        'customers': unassigned_customers,
    }
    return render(request, 'cable/assign_box_new.html', context)

@login_required
def unassign_box(request, box_id):
    """View for unassigning a box from its customer"""
    box = get_object_or_404(Box, id=box_id)
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            reason = data.get('reason', '')
            
            box.unassign_from_customer(request.user, reason)
            messages.success(request, f'Box {box.box_number} successfully unassigned')
            return JsonResponse({'success': True})
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
            
    return JsonResponse({'error': 'Invalid request method'}, status=405)

@login_required
def box_repair(request, box_id):
    """View for marking a box as repaired"""
    box = get_object_or_404(Box, id=box_id)
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            notes = data.get('notes', '')
            
            if box.status not in ['faulty', 'maintenance']:
                return JsonResponse({'error': f'Box is not marked as faulty or under maintenance (Status: {box.get_status_display()})'}, status=400)
            
            box.status = 'available'
            box.save()
            
            BoxHistory.objects.create(
                box=box,
                action='repaired',
                details=f'Box marked as repaired. Notes: {notes}',
                user=request.user
            )
            
            messages.success(request, f'Box {box.box_number} marked as repaired')
            return JsonResponse({
                'success': True,
                'message': f'Box {box.box_number} marked as repaired successfully'
            })
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    
    context = {
        'box': box,
        'title': f'Repair Box {box.box_number}',
        'previous_status': box.get_status_display()
    }
    return render(request, 'cable/box_repair.html', context)

@login_required
def inventory_list(request):
    """View for box inventory management"""
    # Get filter parameters
    search_query = request.GET.get('search', '')
    status_filter = request.GET.get('status', '')
    box_type_filter = request.GET.get('box_type', '')
    
    # Base queryset with all necessary relations
    boxes = Box.objects.select_related(
        'box_type',
        'current_plan'
    ).prefetch_related(
        'history'
    ).all()
    
    # Apply filters
    if search_query:
        boxes = boxes.filter(
            Q(box_number__icontains=search_query) |
            Q(box_type__name__icontains=search_query) |
            Q(current_plan__name__icontains=search_query) |
            Q(box_assignment__name__icontains=search_query)
        )
    
    if status_filter:
        boxes = boxes.filter(status=status_filter)
    
    if box_type_filter:
        boxes = boxes.filter(box_type_id=box_type_filter)
    
    # Calculate statistics
    total_boxes = boxes.count()
    active_boxes = boxes.filter(status='assigned').count()
    available_boxes = boxes.filter(status='available').count()
    faulty_boxes = boxes.filter(status='faulty').count()
    
    # Context
    context = {
        'boxes': boxes,
        'stats': {
            'total_boxes': total_boxes,
            'active_boxes': active_boxes,
            'available_boxes': available_boxes,
            'faulty_boxes': faulty_boxes
        },
        'box_types': BoxType.objects.all(),
        'STATUS_CHOICES': Box.STATUS_CHOICES
    }
    
    return render(request, 'cable/inventory.html', context)

@login_required
def plan_form(request, pk=None):
    """View for adding/editing plan"""
    if pk:
        plan = get_object_or_404(Plan, pk=pk)
        title = "Edit Plan"
    else:
        plan = None
        title = "Add Plan"

    if request.method == 'POST':
        form = PlanForm(request.POST, instance=plan)
        if form.is_valid():
            plan = form.save()
            messages.success(request, f'Plan {plan.name} {"updated" if pk else "added"} successfully!')
            return redirect('plan_list')
    else:
        form = PlanForm(instance=plan)

    context = {
        'form': form,
        'title': title
    }
    return render(request, 'cable/plan_form.html', context)

@login_required
def export_plans(request):
    """Export plans to CSV"""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="plans.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Name', 'Box Type', 'Speed', 'Price', 'Validity Days', 'Is Active'])
    
    plans = Plan.objects.select_related('box_type').all()
    for plan in plans:
        writer.writerow([
            plan.name,
            plan.box_type.name,
            plan.speed,
            plan.price,
            plan.validity_days,
            plan.is_active
        ])
    
    return response

@login_required
@require_http_methods(['POST'])
def import_plans(request):
    """Import plans from CSV"""
    if not request.user.is_superuser:
        messages.error(request, 'Only superusers can import plans')
        return redirect('plan_list')
        
    if not request.FILES.get('csv_file'):
        messages.error(request, 'No file was uploaded')
        return redirect('plan_list')
        
    csv_file = request.FILES['csv_file']
    if not csv_file.name.endswith('.csv'):
        messages.error(request, 'Please upload a CSV file')
        return redirect('plan_list')
        
    try:
        decoded_file = csv_file.read().decode('utf-8').splitlines()
        reader = csv.DictReader(decoded_file)
        imported_count = 0
        errors = []
        
        for row in reader:
            try:
                box_type = BoxType.objects.get(name=row['Box Type'])
                plan = Plan(
                    name=row['Name'],
                    box_type=box_type,
                    speed=row['Speed'],
                    price=row['Price'],
                    validity_days=row['Validity Days'],
                    is_active=row['Is Active'].lower() == 'true'
                )
                plan.save()
                imported_count += 1
            except Exception as e:
                errors.append(f"Error importing row {reader.line_num}: {str(e)}")
        
        if errors:
            for error in errors:
                messages.warning(request, error)
        
        messages.success(request, f'Successfully imported {imported_count} plans')
    except Exception as e:
        messages.error(request, f'Error processing CSV file: {str(e)}')
    
    return redirect('plan_list')

@login_required
@require_http_methods(['POST'])
def toggle_plan_status(request, plan_id):
    """Toggle plan's active status"""
    try:
        plan = get_object_or_404(Plan, pk=plan_id)
        plan.is_active = not plan.is_active
        plan.save()
        
        status = 'activated' if plan.is_active else 'deactivated'
        messages.success(request, f'Plan {plan.name} has been {status}')
        return JsonResponse({
            'success': True,
            'message': f'Plan {plan.name} has been {status}',
            'is_active': plan.is_active
        })
    except Plan.DoesNotExist:
        return JsonResponse({'error': 'Plan not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
def plans_by_box_type(request):
    """AJAX endpoint to get plans for a specific box type"""
    box_type_id = request.GET.get('box_type_id')
    
    if not box_type_id:
        return JsonResponse({'error': 'Box type ID is required'}, status=400)
    
    try:
        plans = Plan.objects.filter(
            box_type_id=box_type_id,
            is_active=True
        ).values('id', 'name', 'speed', 'price', 'validity_days')
        return JsonResponse({'plans': list(plans)})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)