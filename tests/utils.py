import asyncio
from asgiref.sync import sync_to_async
from django.contrib.auth.models import User
from cable.models import Customer, Box, BoxType, Plan, Technician

async def create_test_user(username='testuser', password='testpass', is_superuser=False):
    create_user = sync_to_async(
        User.objects.create_superuser if is_superuser else User.objects.create_user
    )
    return await create_user(
        username=username,
        password=password,
        email=f'{username}@example.com'
    )

async def create_test_box_type(name='TestBox', description='Test Box Description'):
    create_box_type = sync_to_async(BoxType.objects.create)
    return await create_box_type(name=name, description=description)

async def create_test_plan(box_type, name='TestPlan', speed='100Mbps', price='999.00', validity_days=30):
    create_plan = sync_to_async(Plan.objects.create)
    return await create_plan(
        name=name,
        box_type=box_type,
        speed=speed,
        price=price,
        validity_days=validity_days
    )

async def create_test_box(box_type, box_number='BOX001', status='available', current_plan=None):
    create_box = sync_to_async(Box.objects.create)
    return await create_box(
        box_number=box_number,
        box_type=box_type,
        status=status,
        current_plan=current_plan
    )

async def create_test_customer(name='Test Customer', contact='1234567890', area='Test Area', status='active', assigned_box=None):
    create_customer = sync_to_async(Customer.objects.create)
    return await create_customer(
        name=name,
        contact=contact,
        area=area,
        status=status,
        assigned_box=assigned_box
    )

async def create_test_technician(user, phone='9876543210', is_available=True):
    create_technician = sync_to_async(Technician.objects.create)
    return await create_technician(
        user=user,
        phone=phone,
        is_available=is_available
    )
