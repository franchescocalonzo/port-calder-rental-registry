"""Gives the tables standard SQL names (plural, snake_case) instead of Django's default registry_<model>.

Only the table names change. The rows, the columns and the constraints are untouched.
"""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("registry", "0001_initial")]

    operations = [
        migrations.AlterModelTable(name="property", table="properties"),
        migrations.AlterModelTable(name="unit", table="units"),
        migrations.AlterModelTable(name="fee", table="fees"),
        migrations.AlterModelTable(name="feebalance", table="fee_balances"),
        migrations.AlterModelTable(name="payment", table="payments"),
    ]
