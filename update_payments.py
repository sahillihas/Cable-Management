from django.db import transaction
from cable.models import Payment

def update_payments():
    with transaction.atomic():
        for payment in Payment.objects.select_related('customer').filter(box__isnull=True):
            if payment.customer and payment.customer.assigned_box:
                payment.box = payment.customer.assigned_box
                payment.save()
