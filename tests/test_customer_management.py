import pytest
from django.urls import reverse
from playwright.sync_api import expect
from tests.utils import create_test_box_type, create_test_plan, async_fixture

@pytest.mark.e2e
@pytest.mark.django_db
class TestCustomerManagement:
    @pytest.fixture
    async def setup_data(self, admin_user):
        box_type = await create_test_box_type(
            name='Standard HD',
            description='Standard HD Set-top box'
        )
        plan = await create_test_plan(
            box_type=box_type,
            name='Basic HD',
            speed='100 Mbps',
            price='699.00',
            validity_days=30
        )
        return {'box_type': box_type, 'plan': plan}

    @pytest.mark.asyncio
    async def test_customer_creation(self, page, live_server, admin_user):
        # Login as admin user
        await page.goto(f"{live_server}/admin/login/")
        await page.fill("input[name=username]", "admin")
        await page.fill("input[name=password]", "adminpass")
        await page.click("input[type=submit]")
        
        # Navigate to add customer page
        await page.goto(f"{live_server}/admin/cable/customer/add/")
        
        # Fill in customer details
        await page.fill("input[name=name]", "John Doe")
        await page.fill("input[name=contact]", "1234567890")
        await page.fill("input[name=area]", "Test Area")
        await page.select_option("select[name=status]", "active")
        
        # Submit the form
        await page.click("input[type=submit]")
        
        # Verify customer was created
        expect(page.locator("text=The customer was added successfully.")).to_be_visible()

    @pytest.mark.asyncio
    async def test_customer_box_assignment(self, page, live_server, admin_user, setup_data):
        # Create a box
        box = Box.objects.create(
            box_number='BOX001',
            box_type=setup_data['box_type'],
            status='available'
        )
        
        # Create a customer
        customer = Customer.objects.create(
            name='Jane Doe',
            contact='9876543210',
            area='Test Area',
            status='active'
        )
        
        # Login as admin
        await page.goto(f"{live_server}/admin/login/")
        await page.fill("input[name=username]", "admin")
        await page.fill("input[name=password]", "adminpass")
        await page.click("input[type=submit]")
        
        # Go to customer change page
        await page.goto(f"{live_server}/admin/cable/customer/{customer.id}/change/")
        
        # Assign box to customer
        await page.select_option("select[name=assigned_box]", str(box.id))
        await page.click("input[type=submit]")
        
        # Verify box assignment
        customer.refresh_from_db()
        box.refresh_from_db()
        assert customer.assigned_box == box
        assert box.status == 'assigned'
