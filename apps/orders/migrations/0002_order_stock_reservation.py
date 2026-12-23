from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="order",
            name="payment_status",
            field=models.CharField(choices=[("unpaid", "Unpaid"), ("paid", "Paid"), ("failed", "Failed")], default="unpaid", max_length=10),
        ),
        migrations.AddField(
            model_name="order",
            name="reservation_status",
            field=models.CharField(choices=[("reserved", "Reserved"), ("confirmed", "Confirmed"), ("released", "Released"), ("expired", "Expired")], default="reserved", max_length=10),
        ),
        migrations.AddField(
            model_name="order",
            name="reservation_expires_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="order",
            name="status",
            field=models.CharField(choices=[("pending", "Pending"), ("confirmed", "Confirmed"), ("processing", "Processing"), ("shipped", "Shipped"), ("delivered", "Delivered"), ("cancelled", "Cancelled"), ("expired", "Expired")], default="pending", max_length=20),
        ),
    ]
