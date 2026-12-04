
from django.db import models
from django.contrib.auth.models import User
import secrets


class Customer(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE
    )

    name = models.CharField(max_length=100)
    mobile = models.CharField(max_length=15)
    email = models.EmailField()
    aadhar_card = models.CharField(max_length=12)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    gender = models.CharField(max_length=20)

    account_number = models.CharField(
        max_length=10,
        unique=True,
        blank=True
    )

    balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    account_type=models.CharField(
        max_length=20,
        choices=[
            ('Saving','Saving Account'),
            ('Current','Current Account')
        ],
        default='Saving'
    )

    atm_pin = models.CharField(
        max_length=128,
        blank=True
    )

    def save(self, *args, **kwargs):

        if not self.account_number:
            while True:
                number = str(secrets.randbelow(9000000000) + 1000000000)

                if not Customer.objects.filter(
                    account_number=number
                ).exists():
                    self.account_number = number
                    break

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Transaction(models.Model):

    TRANSACTION_TYPES = [
        ('Deposit', 'Deposit'),
        ('Withdraw', 'Withdraw'),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE
    )

    transaction_type = models.CharField(
        max_length=20,
        choices=TRANSACTION_TYPES
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.transaction_type
