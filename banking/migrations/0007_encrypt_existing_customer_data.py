
from django.db import migrations
import hashlib
import hmac


def encrypt_existing_customers(apps, schema_editor):
    Customer = apps.get_model("banking", "Customer")

    from cryptography.fernet import Fernet
    from django.conf import settings

    key = settings.FIELD_ENCRYPTION_KEY.encode()
    fernet = Fernet(key)

    hash_key = hashlib.sha256(key).digest()

    for customer in Customer.objects.all().iterator():

        mobile = customer.mobile or ""
        aadhaar = customer.aadhar_card or ""

        if mobile and not mobile.startswith("gAAAA"):
            customer.mobile_hash = hmac.new(
                hash_key, mobile.encode(), hashlib.sha256
            ).hexdigest()

            customer.mobile = fernet.encrypt(
                mobile.encode()
            ).decode()

        if aadhaar and not aadhaar.startswith("gAAAA"):
            customer.aadhar_hash = hmac.new(
                hash_key, aadhaar.encode(), hashlib.sha256
            ).hexdigest()

            customer.aadhar_card = fernet.encrypt(
                aadhaar.encode()
            ).decode()

        customer.save(
            update_fields=[
                "mobile",
                "aadhar_card",
                "mobile_hash",
                "aadhar_hash",
            ]
        )


class Migration(migrations.Migration):

    dependencies = [
        ("banking", "0006_customer_aadhar_hash_customer_mobile_hash_and_more"),
    ]

    operations = [
        migrations.RunPython(
            encrypt_existing_customers,
            migrations.RunPython.noop,
        ),
    ]
