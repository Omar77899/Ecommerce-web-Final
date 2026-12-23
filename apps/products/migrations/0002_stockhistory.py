from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("products", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="StockHistory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("movement_type", models.CharField(choices=[("in", "Stock In"), ("out", "Stock Out"), ("sale", "Sale"), ("return", "Return"), ("adjustment", "Adjustment")], max_length=20)),
                ("quantity", models.PositiveIntegerField()),
                ("previous_stock", models.PositiveIntegerField()),
                ("new_stock", models.PositiveIntegerField()),
                ("note", models.CharField(blank=True, max_length=255)),
                ("variant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="stock_history", to="products.productvariant")),
            ],
            options={"abstract": False},
        ),
    ]
