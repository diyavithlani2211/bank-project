from django.shortcuts import render,redirect
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login as auth_login
from django.db import transaction
from django.contrib.auth.decorators import login_required
from .models import Customer,Transaction
from django.contrib.auth import update_session_auth_hash
from django.contrib import messages
from django.contrib.auth import logout
from decimal import Decimal,InvalidOperation
import secrets
from django.contrib.auth.hashers import make_password
from django.contrib.auth.hashers import check_password
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from functools import wraps
from django.contrib.auth import get_user_model
from django.core import signing
from django.http import HttpResponseForbidden



# USER REGISTRATION

def register(request):

    if request.method == "POST":

        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        name = request.POST.get("name", "").strip()
        mobile = request.POST.get("mobile", "").strip()
        email = request.POST.get("email", "").strip().lower()
        aadhar_card = request.POST.get("aadhar_card", "").strip()
        city = request.POST.get("city", "").strip()
        state = request.POST.get("state", "").strip()
        gender = request.POST.get("gender", "")
        account_type = request.POST.get("account_type", "")

        # Email Format Validation
        try:
            validate_email(email)
        except ValidationError:
            messages.error(request, "Please enter a valid email address!")
            return redirect("register")

        # Mobile Validation
        if not mobile.isdigit() or len(mobile) != 10:
            messages.error(request, "Mobile number must be exactly 10 digits!")
            return redirect("register")

        # Aadhaar Validation
        if not aadhar_card.isdigit() or len(aadhar_card) != 12:
            messages.error(request, "Aadhaar number must be exactly 12 digits!")
            return redirect("register")

        # Duplicate Username
        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists!")
            return redirect("register")

        # Duplicate Email
        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, "This email is already registered!")
            return redirect("register")

        # Duplicate Mobile
        if Customer.objects.filter(mobile=mobile).exists():
            messages.error(request, "This mobile number is already registered!")
            return redirect("register")

        # Duplicate Aadhaar
        if Customer.objects.filter(aadhar_card=aadhar_card).exists():
            messages.error(request, "This Aadhaar number is already registered!")
            return redirect("register")

        try:
            with transaction.atomic():

                # Create User
                user = User.objects.create_user(
                    username=username,
                    password=password,
                    email=email
                )

                # Create Customer
                customer = Customer.objects.create(
                    user=user,
                    name=name,
                    mobile=mobile,
                    email=email,
                    aadhar_card=aadhar_card,
                    city=city,
                    state=state,
                    gender=gender,
                    account_type=account_type
                )

            messages.success(request, "Account created successfully!")
            return redirect("login")

        except Exception as e:
            messages.error(request, f"Registration failed: {e}")

    return render(request, "banking/register.html")


# USER LOGIN
def login_view(request):

    if request.method == "POST":

        username = request.POST.get("username")
        password = request.POST.get("password")

        # Verify Username and Password
        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            # Login User
            auth_login(request, user)

            return redirect('dashboard')

        else:

            return render(request, "banking/login.html", {
                "error": "Invalid username or password!"
            })

    return render(request, "banking/login.html")

def home(request):
    return render(request, "banking/home.html")

@login_required
def dashboard(request):
    customer = Customer.objects.get(user=request.user)

    transactions = Transaction.objects.filter(
        customer=customer
    ).order_by('-date')

    return render(request, 'banking/dashboard.html', {
        'customer': customer,
        'transactions': transactions
    })

def forgot_password(request):

    if request.method == "POST":

        email = request.POST.get("email")

        try:
            user = User.objects.get(email=email)

            messages.success(
                request,
                "Email verified successfully!"
            )

            return redirect("forgot_password")

        except User.DoesNotExist:

            messages.error(
                request,
                "This email is not registered!"
            )

    return render(request, "banking/forgot_password.html")


def logout_view(request):
    logout(request)
    return redirect('login')

@login_required
def transaction_history(request):

    try:
        customer = Customer.objects.get(user=request.user)

    except Customer.DoesNotExist:
        return redirect('login')

    transactions = Transaction.objects.filter(
        customer=customer
    ).order_by('-date')

    context = {
        'customer': customer,
        'transactions': transactions
    }

    return render(
        request,
        'banking/transaction_history.html',
        context
    )

@login_required
def deposit(request):

    if request.method == "POST":

        try:
            amount = Decimal(request.POST.get("amount", "0"))
            pin = request.POST.get("atm_pin", "")

            if amount <= 0:
                messages.error(request, "Please enter a valid amount.")
                return redirect("dashboard")

            with transaction.atomic():

                customer = Customer.objects.select_for_update().get(
                    user=request.user
                )

                # Check ATM PIN generated or not
                if not customer.atm_pin:
                    messages.error(
                        request,
                        "Please generate your ATM PIN first."
                    )
                    return redirect("dashboard")

                # Verify ATM PIN
                if not check_password(pin, customer.atm_pin):
                    messages.error(
                        request,
                        "Incorrect ATM PIN! Deposit cancelled."
                    )
                    return redirect("dashboard")

                # Deposit money
                customer.balance += amount
                customer.save()

                # Save transaction history
                Transaction.objects.create(
                    customer=customer,
                    transaction_type="Deposit",
                    amount=amount
                )

            messages.success(
                request,
                "Money deposited successfully!"
            )

        except (InvalidOperation, ValueError):
            messages.error(request, "Please enter a valid amount.")

        except Customer.DoesNotExist:
            messages.error(request, "Customer account not found.")

    return redirect("dashboard")

@login_required
def withdraw(request):

    if request.method == "POST":

        try:
            amount = Decimal(request.POST.get("amount", "0"))
            pin = request.POST.get("atm_pin", "")

            if amount <= 0:
                messages.error(request, "Please enter a valid amount.")
                return redirect("dashboard")

            with transaction.atomic():

                customer = Customer.objects.select_for_update().get(
                    user=request.user
                )

                # Check ATM PIN generated or not
                if not customer.atm_pin:
                    messages.error(
                        request,
                        "Please generate your ATM PIN first."
                    )
                    return redirect("dashboard")

                # Verify ATM PIN
                if not check_password(pin, customer.atm_pin):
                    messages.error(
                        request,
                        "Incorrect ATM PIN! Withdrawal cancelled."
                    )
                    return redirect("dashboard")

                # Check balance
                if amount > customer.balance:
                    messages.error(
                        request,
                        "Insufficient balance!"
                    )
                    return redirect("dashboard")

                # Withdraw money
                customer.balance -= amount
                customer.save()

                # Save transaction history
                Transaction.objects.create(
                    customer=customer,
                    transaction_type="Withdraw",
                    amount=amount
                )

            messages.success(
                request,
                "Money withdrawn successfully!"
            )

        except (InvalidOperation, ValueError):
            messages.error(request, "Please enter a valid amount.")

        except Customer.DoesNotExist:
            messages.error(request, "Customer account not found.")

    return redirect("dashboard")

@login_required
def generate_pin(request):

    if request.method == "POST":

        customer = Customer.objects.get(user=request.user)

        # Generate random 4-digit PIN
        pin = str(secrets.randbelow(9000) + 1000)

        # Save PIN in hashed format
        customer.atm_pin = make_password(pin)
        customer.save()

        # Show PIN only once to the user
        messages.success(
            request,
            f"Your new ATM PIN is: {pin}. Please save it securely."
        )

    return redirect('dashboard')


# =====================================
# ADMIN AUTHENTICATION
# =====================================

ADMIN_COOKIE_NAME = "KHARCHA_ADMIN_AUTH"


def admin_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        token = request.COOKIES.get(ADMIN_COOKIE_NAME)

        if not token:
            return redirect("admin_login")

        try:
            data = signing.loads(
                token,
                salt="kharcha.admin.auth",
                max_age=3600
            )

            admin_user = User.objects.get(
                id=data["user_id"],
                is_staff=True,
                is_active=True
            )

            request.admin_user = admin_user

        except (signing.BadSignature,
                signing.SignatureExpired,
                User.DoesNotExist,
                KeyError,
                TypeError):
            return redirect("admin_login")

        return view_func(request, *args, **kwargs)

    return wrapper


# ADMIN LOGIN
def admin_login(request):

    if request.method == "POST":

        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None and user.is_staff and user.is_active:

            token = signing.dumps(
                {"user_id": user.id},
                salt="kharcha.admin.auth"
            )

            response = redirect("admin_dashboard")

            response.set_cookie(
                ADMIN_COOKIE_NAME,
                token,
                max_age=3600,
                httponly=True,
                secure=request.is_secure(),
                samesite="Lax"
            )

            return response

        return render(request, "banking/admin_login.html", {
            "error": "Invalid Admin Username or Password!"
        })

    return render(request, "banking/admin_login.html")


# ADMIN DASHBOARD
@admin_required
def admin_dashboard(request):

    customers = Customer.objects.all().order_by("-id")

    transactions = Transaction.objects.select_related(
        "customer"
    ).order_by("-date")

    return render(request, "banking/admin_dashboard.html", {
        "customers": customers,
        "transactions": transactions,
        "total_customers": customers.count(),
        "total_transactions": transactions.count(),
    })


# ADMIN LOGOUT
def admin_logout(request):

    response = redirect("admin_login")

    response.delete_cookie(
        ADMIN_COOKIE_NAME,
        samesite="Lax"
    )

    return response


