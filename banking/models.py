
from django.db import models
from django.contrib.auth.models import User
import secrets
from .encryption import encrypt_value,decrypt_value,hash_value


class Customer(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE
    )

    name = models.CharField(max_length=100)
    mobile = models.CharField(max_length=255)
    mobile_hash=models.CharField(max_length=64,blank=True,db_index=True)

    email = models.EmailField()

    aadhar_card = models.CharField(max_length=255)
    aadhar_hash = models.CharField(max_length=64, blank=True, db_index=True)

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

    def get_mobile(self):
        return decrypt_value(self.mobile)

    def get_aadhar_card(self):
        return decrypt_value(self.aadhar_card)

    def save(self, *args, **kwargs):

        plain_mobile = decrypt_value(self.mobile)
        plain_aadhar = decrypt_value(self.aadhar_card)

        self.mobile_hash = hash_value(plain_mobile)
        self.aadhar_hash = hash_value(plain_aadhar)

        self.mobile = encrypt_value(plain_mobile)
        self.aadhar_card = encrypt_value(plain_aadhar)

        if not self.account_number:
            while True:
                number = str(
                    secrets.randbelow(9000000000) + 1000000000
                )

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
        ('Transfer','Transfer'),
    ]

    # Sender / Existing customer
    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name='sent_transactions'
    )

    # Receiver (only used for transfers)
    to_customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='received_transactions'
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
        return f"{self.transaction_type} - ₹{self.amount}"


class TransactionOTP(models.Model):

    OTP_TYPES = [
        ('Deposit', 'Deposit'),
        ('Withdraw', 'Withdraw'),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name='transaction_otps'
    )

    transaction_type = models.CharField(
        max_length=20,
        choices=OTP_TYPES
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    otp_hash = models.CharField(max_length=128)

    created_at = models.DateTimeField(auto_now_add=True)

    expires_at = models.DateTimeField()

    attempts = models.PositiveSmallIntegerField(default=0)

    is_used = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.transaction_type} OTP - {self.customer.account_number}"

class ATMPinResetOTP(models.Model):

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name='atm_pin_reset_otps'
    )

    otp_hash = models.CharField(max_length=128)

    created_at = models.DateTimeField(auto_now_add=True)

    expires_at = models.DateTimeField()

    attempts = models.PositiveSmallIntegerField(default=0)

    is_used = models.BooleanField(default=False)

    def __str__(self):
        return f"ATM PIN Reset OTP - {self.customer.account_number}"
