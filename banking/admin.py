
from django.contrib import admin
from .models import Customer, Transaction


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'mobile',
        'email',
        'account_number',
        'balance',
    )

    search_fields = ('name', 'account_number', 'mobile')


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        'customer',
        'transaction_type',
        'amount',
        'date',
    )

    list_filter = ('transaction_type', 'date')
