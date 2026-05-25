from django.db import migrations, transaction, models

def populate_ticket_ids(apps, schema_editor):
    ServiceRequest = apps.get_model('cable', 'ServiceRequest')
    with transaction.atomic():
        # Find requests without ticket_id
        requests = ServiceRequest.objects.filter(
            models.Q(ticket_id__isnull=True) | models.Q(ticket_id='')
        )
        
        # Find the highest existing ticket number
        last_ticket = ServiceRequest.objects.exclude(
            models.Q(ticket_id__isnull=True) | models.Q(ticket_id='')
        ).filter(
            ticket_id__startswith='SR'
        ).order_by('-ticket_id').first()
        
        next_num = 1
        if last_ticket and last_ticket.ticket_id:
            try:
                next_num = int(last_ticket.ticket_id[2:]) + 1
            except ValueError:
                next_num = 1

        # Assign ticket IDs to requests that don't have one
        for request in requests:
            while True:
                new_ticket_id = f'SR{next_num:06d}'
                if not ServiceRequest.objects.filter(ticket_id=new_ticket_id).exists():
                    request.ticket_id = new_ticket_id
                    request.save()
                    break
                next_num += 1
            next_num += 1

class Migration(migrations.Migration):
    dependencies = [
        ('cable', '0019_alter_payment_date'),
    ]

    operations = [
        migrations.RunPython(populate_ticket_ids, migrations.RunPython.noop),
    ]
