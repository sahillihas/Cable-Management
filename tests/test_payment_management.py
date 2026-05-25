import pytest
from django.utils import timezone
from cable.models import Payment, Box, Customer, Plan, BoxType
from decimal import Decimal
from playwright.sync_api import expect
from tests.utils import create_test_box_type, create_test_plan, create_test_box, create_test_customer

@pytest.mark.e2e
@pytest.mark.django_db
class TestPaymentManagement:
    @pytest.fixture
    async def setup_payment_data(self, admin_user):
        # Create necessary objects for payment testing using async utility functions
        box_type = await create_test_box_type(
            name='Premium HD',
            description='Premium HD Set-top box'
        )
        
        plan = await create_test_plan(
            name='Premium Plan',
            box_type=box_type,
            speed='200 Mbps',
            price='999.00',
            validity_days=30
        )
        
        box = await create_test_box(
            box_number='BOX002',
            box_type=box_type,
            status='assigned',
            current_plan=plan
        )
        
        customer = await create_test_customer(
            name='Test Customer',
            contact='9876543210',
            area='Test Area',
            status='active',
            assigned_box=box
        )
        
        return {
            'box': box,
            'customer': customer,
            'plan': plan,
            'box_type': box_type
        }

    @pytest.mark.asyncio
    async def test_payment_creation(self, page, live_server, admin_user, setup_payment_data):
        # Login as admin
        await page.goto(f"{live_server}/admin/login/")
        await page.fill("input[name=username]", "admin")
        await page.fill("input[name=password]", "adminpass")
        await page.click("input[type=submit]")
        
        # Navigate to add payment page
        await page.goto(f"{live_server}/admin/cable/payment/add/")
        
        # Fill payment details
        await page.select_option("select[name=customer]", str(setup_payment_data['customer'].id))
        await page.select_option("select[name=box]", str(setup_payment_data['box'].id))
        await page.fill("input[name=amount]", "999.00")
        await page.select_option("select[name=payment_type]", "monthly")
        await page.select_option("select[name=payment_mode]", "cash")
        
        # Submit payment
        await page.click("input[type=submit]")
        
        # Verify payment was created
        expect(page.locator("text=The payment was added successfully.")).to_be_visible()

    async def test_payment_list_view(self, page, live_server, admin_user, setup_payment_data):
        # Create a test payment
        payment = Payment.objects.create(
            box=setup_payment_data['box'],
            customer=setup_payment_data['customer'],
            plan=setup_payment_data['plan'],
            amount=Decimal('999.00'),
            payment_method='cash',
            status='paid',
            received_by=admin_user
        )
        
        # Login and navigate to payment list
        await page.goto(f"{live_server}/admin/login/")
        await page.fill("input[name=username]", "admin")
        await page.fill("input[name=password]", "adminpass")
        await page.click("input[type=submit]")
        
        await page.goto(f"{live_server}/admin/cable/payment/")
        
        # Verify payment appears in list
        expect(page.locator(f"text={setup_payment_data['customer'].name}")).to_be_visible()
        expect(page.locator(f"text={setup_payment_data['box'].box_number}")).to_be_visible()
        expect(page.locator("text=999.00")).to_be_visible()
