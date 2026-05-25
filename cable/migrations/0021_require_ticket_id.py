from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ('cable', '0020_populate_ticket_ids'),
    ]

    operations = [
        migrations.AlterField(
            model_name='servicerequest',
            name='ticket_id',
            field=models.CharField(max_length=10, unique=True),
        ),
    ]
