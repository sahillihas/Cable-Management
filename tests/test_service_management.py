import pytest
from django.utils import timezone
from cable.models import ServiceRequest, Customer, Technician
from playwright.sync_api import expect
from tests.utils import create_test_customer, create_test_technician

@pytest.mark.e2e
@pytest.mark.django_db
class TestServiceRequestManagement:
    @pytest.fixture
    async def setup_service_data(self, admin_user):
        # Create a customer and technician for service requests using async utility functions
        customer = await create_test_customer(
            name='Service Test Customer',
            contact='1234567890',
            area='Service Test Area',
            status='active'
        )
        
        technician = await create_test_technician(
            user=admin_user,
            phone='9876543210',
            is_available=True
        )
        
        return {
            'customer': customer,
            'technician': technician
        }

    @pytest.mark.asyncio
    async def test_service_request_creation(self, page, live_server, admin_user, setup_service_data):
        # Login as admin
        await page.goto(f"{live_server}/admin/login/")
        await page.fill("input[name=username]", "admin")
        await page.fill("input[name=password]", "adminpass")
        await page.click("input[type=submit]")
        
        # Navigate to add service request page
        await page.goto(f"{live_server}/admin/cable/servicerequest/add/")
        
        # Fill service request details
        await page.select_option("select[name=customer]", str(setup_service_data['customer'].id))
        await page.select_option("select[name=request_type]", "complaint")
        await page.select_option("select[name=status]", "open")
        await page.select_option("select[name=priority]", "medium")
        await page.fill("textarea[name=description]", "Test service request description")
        await page.select_option("select[name=complaint_category]", "signal_issue")
        
        # Submit service request
        await page.click("input[type=submit]")
        
        # Verify service request was created
        expect(page.locator("text=The service request was added successfully.")).to_be_visible()

    @pytest.mark.asyncio
    async def test_service_request_assignment(self, page, live_server, admin_user, setup_service_data):
        # Create a service request
        service_request = ServiceRequest.objects.create(
            request_type='complaint',
            status='open',
            priority='medium',
            customer=setup_service_data['customer'],
            description='Test service request',
            complaint_category='signal_issue',
            created_by=admin_user
        )
        
        # Login and navigate to service request change page
        await page.goto(f"{live_server}/admin/login/")
        await page.fill("input[name=username]", "admin")
        await page.fill("input[name=password]", "adminpass")
        await page.click("input[type=submit]")
        
        await page.goto(f"{live_server}/admin/cable/servicerequest/{service_request.id}/change/")
        
        # Assign technician
        await page.select_option("select[name=technician]", str(setup_service_data['technician'].id))
        await page.select_option("select[name=status]", "assigned")
        
        # Submit changes
        await page.click("input[type=submit]")
        
        # Verify assignment
        service_request.refresh_from_db()
        assert service_request.technician == setup_service_data['technician']
        assert service_request.status == 'assigned'
        assert service_request.assigned_at is not None

    @pytest.mark.asyncio
    async def test_service_request_resolution(self, page, live_server, admin_user, setup_service_data):
        # Create an assigned service request
        service_request = ServiceRequest.objects.create(
            request_type='complaint',
            status='assigned',
            priority='medium',
            customer=setup_service_data['customer'],
            description='Test service request',
            complaint_category='signal_issue',
            technician=setup_service_data['technician'],
            created_by=admin_user,
            assigned_at=timezone.now()
        )
        
        # Login and navigate to service request change page
        await page.goto(f"{live_server}/admin/login/")
        await page.fill("input[name=username]", "admin")
        await page.fill("input[name=password]", "adminpass")
        await page.click("input[type=submit]")
        
        await page.goto(f"{live_server}/admin/cable/servicerequest/{service_request.id}/change/")
        
        # Update status to resolved
        await page.select_option("select[name=status]", "closed")
        await page.fill("textarea[name=resolution_notes]", "Issue resolved successfully")
        
        # Submit changes
        await page.click("input[type=submit]")
        
        # Verify resolution
        service_request.refresh_from_db()
        assert service_request.status == 'closed'
        assert service_request.resolved_at is not None
        assert service_request.resolution_notes == 'Issue resolved successfully'
