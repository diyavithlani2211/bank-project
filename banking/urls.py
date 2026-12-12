from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('logout/',views.logout_view,name='logout'),
    path('transaction-history/',views.transaction_history,name='transaction_history'),
    path('deposit/', views.deposit, name='deposit'),
    path('withdraw/', views.withdraw, name='withdraw'),
    path(
        'transaction-otp/<int:otp_id>/',
        views.verify_transaction_otp,
        name='verify_transaction_otp'
    ),
    path('transfer/',views.transfer_money, name='transfer_money'),
    path('generate-pin/', views.generate_pin, name='generate_pin'),
    path('forgot-atm-pin/', views.forgot_atm_pin, name='forgot_atm_pin'),
    path(
        'verify-atm-pin-otp/',
        views.verify_atm_pin_otp,
        name='verify_atm_pin_otp'
    ),

    path(
        'reset-atm-pin/',
        views.reset_atm_pin,
        name='reset_atm_pin'
    ),

    # ADMIN URLS
    path('admin-login/', views.admin_login, name='admin_login'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-logout/', views.admin_logout, name='admin_logout'),

    # ADMIN CUSTOMER DETAILS
    path(
        'admin-customer/<str:account_number>/',
        views.admin_customer_detail,
        name='admin_customer_detail'
    ),
]
