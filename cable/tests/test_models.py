from django.test import TestCase
from django.contrib.auth.models import User
from cable.models import Box, BoxType, Plan, Customer, BoxHistory, Payment, ServiceRequest, Technician
from django.utils import timezone

class BoxModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create(username='testuser')
        self.boxtype = BoxType.objects.create(name='Standard')
        self.plan = Plan.objects.create(name='Basic', box_type=self.boxtype, speed='10Mbps', price=100, validity_days=30)
        self.box = Box.objects.create(box_number='BX001', box_type=self.boxtype)
        self.customer = Customer.objects.create(name='John Doe', contact='1234567890', house_number='1', area='Area', city='City', pincode='123456')

    def test_assign_to_customer(self):
        # Test box assignment
        self.box.assign_to_customer(self.customer, self.user)
        self.box.refresh_from_db()
        self.customer.refresh_from_db()
        
        # Check status changes
        self.assertEqual(self.box.status, 'pending_recharge')
        self.assertEqual(self.customer.assigned_box, self.box)
        
        # Check history creation
        history = BoxHistory.objects.filter(box=self.box, action='assigned').first()
        self.assertIsNotNone(history)
        self.assertEqual(history.user, self.user)

    def test_unassign_from_customer(self):
        self.box.assign_to_customer(self.customer, self.user)
        self.box.unassign_from_customer(self.user, reason='Test unassign')
        self.box.refresh_from_db()
        self.customer.refresh_from_db()
        self.assertEqual(self.box.status, 'available')
        self.assertIsNone(self.customer.assigned_box)
        self.assertTrue(BoxHistory.objects.filter(box=self.box, action='unassigned').exists())

    def test_recharge(self):
        self.box.assign_to_customer(self.customer, self.user)
        self.box.recharge(self.plan, 2, self.user)
        self.box.refresh_from_db()
        self.assertEqual(self.box.status, 'assigned')
        self.assertEqual(self.box.current_plan, self.plan)
        self.assertIsNotNone(self.box.plan_end_date)
        self.assertTrue(BoxHistory.objects.filter(box=self.box, action='recharged').exists())

    def test_due_properties(self):
        self.box.assign_to_customer(self.customer, self.user)
        today = timezone.now().date()
        self.box.plan_end_date = today
        self.box.status = 'assigned'
        self.box.save()
        self.assertTrue(self.box.is_due)
        self.assertTrue(self.box.is_due_today)
        self.box.plan_end_date = today - timezone.timedelta(days=1)
        self.box.save()
        self.assertTrue(self.box.is_past_due)
        self.assertEqual(self.box.days_until_due, -1)

    def test_recharge_after_assignment(self):
        # Assign and recharge box
        self.box.assign_to_customer(self.customer, self.user)
        self.box.recharge(self.plan, 1, self.user)
        self.box.refresh_from_db()
        
        # Check status and plan details
        self.assertEqual(self.box.status, 'assigned')
        self.assertEqual(self.box.current_plan, self.plan)
        self.assertIsNotNone(self.box.plan_end_date)
        
        # Create payment
        payment = Payment.objects.create(
            box=self.box,
            customer=self.customer,
            plan=self.plan,
            amount=self.plan.price,
            payment_method='cash',
            status='paid',
            received_by=self.user,
            months_recharged=1
        )
        
        # Verify payment details
        self.assertEqual(payment.amount, self.plan.price)
        self.assertEqual(payment.customer, self.customer)
        self.assertEqual(payment.box, self.box)

class CustomerModelTest(TestCase):
    def setUp(self):
        self.boxtype = BoxType.objects.create(name='Standard')
        self.box = Box.objects.create(box_number='BX002', box_type=self.boxtype)
        self.customer = Customer.objects.create(name='Jane Doe', contact='9876543210', house_number='2', area='Area', city='City', pincode='654321')

    def test_customer_id_generation(self):
        self.assertTrue(self.customer.customer_id.startswith('CUS'))

    def test_status_logic(self):
        self.assertEqual(self.customer.status, 'new')
        self.customer.assigned_box = self.box
        self.box.plan_end_date = timezone.now().date() + timezone.timedelta(days=10)
        self.box.save()
        self.customer.save()
        self.assertEqual(self.customer.status, 'active')
        self.box.plan_end_date = timezone.now().date() - timezone.timedelta(days=1)
        self.box.save()
        self.customer.save()
        self.assertEqual(self.customer.status, 'inactive')

class PlanModelTest(TestCase):
    def setUp(self):
        self.boxtype = BoxType.objects.create(name='Premium')
        self.plan = Plan.objects.create(name='Gold', box_type=self.boxtype, speed='100Mbps', price=500, validity_days=30)

    def test_toggle_status(self):
        self.assertTrue(self.plan.is_active)
        self.plan.toggle_status()
        self.assertFalse(self.plan.is_active)
        self.plan.toggle_status()
        self.assertTrue(self.plan.is_active)

class PaymentModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create(username='payuser')
        self.boxtype = BoxType.objects.create(name='PayType')
        self.plan = Plan.objects.create(name='PayPlan', box_type=self.boxtype, speed='20Mbps', price=200, validity_days=30)
        self.box = Box.objects.create(box_number='BX003', box_type=self.boxtype)
        self.customer = Customer.objects.create(name='Payee', contact='1112223333', house_number='3', area='Area', city='City', pincode='111222')

    def test_payment_creation(self):
        # Assign box to customer
        self.box.assign_to_customer(self.customer, self.user)
        
        # Create payment
        payment = Payment.objects.create(
            box=self.box,
            customer=self.customer,
            plan=self.plan,
            amount=200,
            payment_method='cash',
            status='paid',
            received_by=self.user,
            months_recharged=1
        )
        
        # Basic payment verification
        self.assertEqual(payment.box, self.box)
        self.assertEqual(payment.customer, self.customer)
        self.assertEqual(payment.plan, self.plan)
        self.assertEqual(payment.amount, 200)
        self.assertEqual(payment.status, 'paid')
        self.assertEqual(payment.received_by, self.user)
        
        # Check payment method display
        self.assertEqual(payment.get_payment_method_display(), 'Cash')
        
        # Verify payment status color
        self.assertEqual(payment.status_color, 'success')
        
        # Create a pending payment
        pending_payment = Payment.objects.create(
            box=self.box,
            customer=self.customer,
            plan=self.plan,
            amount=200,
            payment_method='upi',
            status='pending',
            received_by=self.user,
            months_recharged=1
        )
        self.assertEqual(pending_payment.status_color, 'warning')

class ServiceRequestModelTest(TestCase):
    def setUp(self):
        self.boxtype = BoxType.objects.create(name='SRType')
        self.box = Box.objects.create(box_number='BX004', box_type=self.boxtype)
        self.customer = Customer.objects.create(name='SRUser', contact='4445556666', house_number='4', area='Area', city='City', pincode='444555')
        self.technician = Technician.objects.create(name='Tech', area='Area')

    def test_service_request_creation(self):
        sr = ServiceRequest.objects.create(customer=self.customer, request_type='complaint', description='No signal', status='open', technician=self.technician)
        self.assertEqual(sr.customer, self.customer)
        self.assertEqual(sr.request_type, 'complaint')
        self.assertEqual(sr.status, 'open')
        self.assertEqual(sr.technician, self.technician)

class TechnicianModelTest(TestCase):
    def test_technician_creation(self):
        tech = Technician.objects.create(name='Techie', phone='9998887777', area='Area', is_available=True)
        self.assertEqual(tech.name, 'Techie')
        self.assertTrue(tech.is_available)
