from django.shortcuts import render,redirect
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login as auth_login
from django.db import transaction
from django.contrib.auth.decorators import login_required
from .models import Customer,Transaction,TransactionOTP,ATMPinResetOTP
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
from django.shortcuts import get_object_or_404
from django.db.models import Q
from django.utils import timezone
from datetime import timedelta
from django.core.mail import send_mail
from .encryption import hash_value


def send_transaction_otp(customer, transaction_type, amount):

    # Generate 6-digit OTP
    otp = str(secrets.randbelow(900000) + 100000)

    # Save OTP in hashed format
    otp_record = TransactionOTP.objects.create(
        customer=customer,
        transaction_type=transaction_type,
        amount=amount,
        otp_hash=make_password(otp),
        expires_at=timezone.now() + timedelta(minutes=5)
    )

    try:
        send_mail(
            subject=f"KHARCHA BANK - {transaction_type} OTP",
            message=(
                f"Your {transaction_type} verification OTP is {otp}.\n\n"
                "This OTP is valid for 5 minutes.\n"
                "Do not share this OTP with anyone."
            ),
            from_email=None,
            recipient_list=[customer.email],
            fail_silently=False,
        )

    except Exception:
        otp_record.delete()
        raise

    return otp_record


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
        if Customer.objects.filter(
            mobile_hash=hash_value(mobile)
        ).exists():
            messages.error(request,"This Mobile number is already registered!")
            return redirect("register")

        # Duplicate Aadhaar
        if Customer.objects.filter(
            aadhar_hash=hash_value(aadhar_card)
        ).exists():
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
        'mobile': customer.get_mobile(),
        'aadhar_card': customer.get_aadhar_card(),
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
        Q(customer=customer) | Q(to_customer=customer)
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
@login_required
def deposit(request):

    if request.method != "POST":
        return redirect("dashboard")

    try:
        amount = Decimal(request.POST.get("amount", "0"))
        pin = request.POST.get("atm_pin", "")

        if not amount.is_finite() or amount <= 0:
            messages.error(request, "Please enter a valid amount.")
            return redirect("dashboard")

        if amount != amount.quantize(Decimal("0.01")):
            messages.error(request, "Amount can have maximum 2 decimal places.")
            return redirect("dashboard")

        if amount > Decimal("9999999999.99"):
            messages.error(request, "Amount is too large.")
            return redirect("dashboard")

        customer = Customer.objects.get(user=request.user)

        if not customer.atm_pin:
            messages.error(request, "Please generate your ATM PIN first.")
            return redirect("dashboard")

        if not check_password(pin, customer.atm_pin):
            messages.error(request, "Incorrect ATM PIN!")
            return redirect("dashboard")

        # Invalidate previous unused Deposit OTPs
        TransactionOTP.objects.filter(
            customer=customer,
            transaction_type="Deposit",
            is_used=False
        ).update(is_used=True)

        # Send OTP to registered email
        send_transaction_otp(customer, "Deposit", amount)

        messages.success(
            request,
            f"Deposit OTP sent to {customer.email}."
        )

        return redirect(
            "verify_transaction_otp",
            otp_id=TransactionOTP.objects.filter(
                customer=customer,
                transaction_type="Deposit"
            ).latest("created_at").id
        )

    except (InvalidOperation, ValueError):
        messages.error(request, "Please enter a valid amount.")

    except Customer.DoesNotExist:
        messages.error(request, "Customer account not found.")

    except Exception as e:
        print("DEPOSIT OTP ERROR:", repr(e))
        messages.error(request, f"Unable to send OTP: {e}")
    return redirect("dashboard")


@login_required
def withdraw(request):

    if request.method != "POST":
        return redirect("dashboard")

    try:
        amount = Decimal(request.POST.get("amount", "0"))
        pin = request.POST.get("atm_pin", "")

        if not amount.is_finite() or amount <= 0:
            messages.error(request, "Please enter a valid amount.")
            return redirect("dashboard")

        if amount != amount.quantize(Decimal("0.01")):
            messages.error(request, "Amount can have maximum 2 decimal places.")
            return redirect("dashboard")

        if amount > Decimal("9999999999.99"):
            messages.error(request, "Amount is too large.")
            return redirect("dashboard")

        customer = Customer.objects.get(user=request.user)

        if not customer.atm_pin:
            messages.error(request, "Please generate your ATM PIN first.")
            return redirect("dashboard")

        if not check_password(pin, customer.atm_pin):
            messages.error(request, "Incorrect ATM PIN!")
            return redirect("dashboard")

        if amount > customer.balance:
            messages.error(request, "Insufficient balance!")
            return redirect("dashboard")

        # Invalidate previous unused Withdraw OTPs
        TransactionOTP.objects.filter(
            customer=customer,
            transaction_type="Withdraw",
            is_used=False
        ).update(is_used=True)

        # Send OTP to registered email
        send_transaction_otp(customer, "Withdraw", amount)

        messages.success(
            request,
            f"Withdrawal OTP sent to {customer.email}."
        )

        return redirect(
            "verify_transaction_otp",
            otp_id=TransactionOTP.objects.filter(
                customer=customer,
                transaction_type="Withdraw"
            ).latest("created_at").id
        )

    except (InvalidOperation, ValueError):
        messages.error(request, "Please enter a valid amount.")

    except Customer.DoesNotExist:
        messages.error(request, "Customer account not found.")

    except Exception as e:
        print("WITHDRAW OTP ERROR:", repr(e))
        messages.error(request, f"Unable to send OTP: {e}")
    return redirect("dashboard")

@login_required
def verify_transaction_otp(request, otp_id):

    try:
        otp_record = TransactionOTP.objects.get(
            id=otp_id,
            customer__user=request.user
        )

    except TransactionOTP.DoesNotExist:
        messages.error(request, "Invalid OTP request.")
        return redirect("dashboard")

    # Check whether OTP is already used
    if otp_record.is_used:
        messages.error(request, "This OTP has already been used.")
        return redirect("dashboard")

    # Check OTP expiry
    if timezone.now() > otp_record.expires_at:
        otp_record.is_used = True
        otp_record.save(update_fields=["is_used"])

        messages.error(request, "OTP has expired. Please try again.")
        return redirect("dashboard")

    # Maximum 5 incorrect attempts
    if otp_record.attempts >= 5:
        otp_record.is_used = True
        otp_record.save(update_fields=["is_used"])

        messages.error(request, "Maximum OTP attempts exceeded.")
        return redirect("dashboard")

    if request.method == "POST":

        entered_otp = request.POST.get("otp", "").strip()

        if not entered_otp.isdigit() or len(entered_otp) != 6:

            messages.error(request, "Please enter a valid 6-digit OTP.")
            return redirect(
                "verify_transaction_otp",
                otp_id=otp_id
            )

        # Verify OTP
        if not check_password(entered_otp, otp_record.otp_hash):

            otp_record.attempts += 1

            if otp_record.attempts >= 5:
                otp_record.is_used = True
                messages.error(
                    request,
                    "Maximum OTP attempts exceeded. Please try again."
                )
            else:
                messages.error(
                    request,
                    f"Incorrect OTP! {5 - otp_record.attempts} attempts remaining."
                )

            otp_record.save()
            return redirect(
                "verify_transaction_otp",
                otp_id=otp_id
            )

        # OTP is correct. Complete transaction.
        with transaction.atomic():

            otp_record = TransactionOTP.objects.select_for_update().get(
                id=otp_id,
                customer__user=request.user
            )

            if otp_record.is_used:
                messages.error(request, "This OTP has already been used.")
                return redirect("dashboard")

            if timezone.now() > otp_record.expires_at:
                otp_record.is_used = True
                otp_record.save(update_fields=["is_used"])

                messages.error(request, "OTP has expired.")
                return redirect("dashboard")

            customer = Customer.objects.select_for_update().get(
                user=request.user
            )

            amount = otp_record.amount

            if otp_record.transaction_type == "Deposit":

                customer.balance += amount

            elif otp_record.transaction_type == "Withdraw":

                if amount > customer.balance:
                    otp_record.is_used = True
                    otp_record.save(update_fields=["is_used"])

                    messages.error(
                        request,
                        "Insufficient balance. Withdrawal cancelled."
                    )
                    return redirect("dashboard")

                customer.balance -= amount

            customer.save(update_fields=["balance"])

            Transaction.objects.create(
                customer=customer,
                transaction_type=otp_record.transaction_type,
                amount=amount
            )

            otp_record.is_used = True
            otp_record.save(update_fields=["is_used"])

        messages.success(
            request,
            f"{otp_record.transaction_type} of ₹{amount} completed successfully!"
        )

        return redirect("dashboard")

    return render(
        request,
        "banking/verify_transaction_otp.html",
        {
            "otp_record": otp_record
        }
    )

@login_required
def transfer_money(request):

    if request.method != "POST":
        return redirect("dashboard")

    try:
        receiver_account = request.POST.get("account_number", "").strip()
        amount = Decimal(request.POST.get("amount", "0"))
        pin = request.POST.get("atm_pin", "")

        # Validate amount
        if not amount.is_finite() or amount <= 0:
            messages.error(request, "Please enter a valid amount.")
            return redirect("dashboard")

        if amount != amount.quantize(Decimal("0.01")):
            messages.error(request, "Amount can have maximum 2 decimal places.")
            return redirect("dashboard")

        if amount > Decimal("9999999999.99"):
            messages.error(request, "Amount is too large.")
            return redirect("dashboard")

        if not receiver_account:
            messages.error(request, "Please enter receiver account number.")
            return redirect("dashboard")

        with transaction.atomic():

            # Get sender
            sender = Customer.objects.get(user=request.user)

            # Find receiver
            receiver = Customer.objects.get(
                account_number=receiver_account
            )

            # Prevent self transfer
            if sender.id == receiver.id:
                messages.error(
                    request,
                    "You cannot transfer money to your own account."
                )
                return redirect("dashboard")

            # Lock both accounts in consistent order
            locked_customers = {
                customer.id: customer
                for customer in Customer.objects.select_for_update()
                .filter(id__in=[sender.id, receiver.id])
                .order_by("id")
            }

            sender = locked_customers[sender.id]
            receiver = locked_customers[receiver.id]

            # Check ATM PIN
            if not sender.atm_pin:
                messages.error(
                    request,
                    "Please generate your ATM PIN first."
                )
                return redirect("dashboard")

            if not check_password(pin, sender.atm_pin):
                messages.error(
                    request,
                    "Incorrect ATM PIN! Transfer cancelled."
                )
                return redirect("dashboard")

            # Check balance
            if sender.balance < amount:
                messages.error(
                    request,
                    "Insufficient balance!"
                )
                return redirect("dashboard")

            # Transfer money
            sender.balance -= amount
            receiver.balance += amount

            sender.save(update_fields=["balance"])
            receiver.save(update_fields=["balance"])

            # Save transfer transaction
            Transaction.objects.create(
                customer=sender,
                to_customer=receiver,
                transaction_type="Transfer",
                amount=amount
            )

        messages.success(
            request,
            f"₹{amount} transferred successfully to {receiver.name}!"
        )

    except (InvalidOperation, ValueError):
        messages.error(request, "Please enter a valid amount.")

    except Customer.DoesNotExist:
        messages.error(
            request,
            "Sender or receiver account not found."
        )

    return redirect("dashboard")


@login_required
@login_required

@login_required

@login_required
def generate_pin(request):

    customer = Customer.objects.get(user=request.user)

    # Check whether PIN already exists
    if customer.atm_pin:
        messages.info(
            request,
            "Your ATM PIN is already set. "
            "Use Forgot ATM PIN if you want to reset it."
        )
        return redirect("dashboard")

    if request.method == "POST":

        new_pin = request.POST.get("new_pin", "").strip()
        confirm_pin = request.POST.get("confirm_pin", "").strip()

        if not new_pin.isdigit() or len(new_pin) != 4:
            messages.error(request, "ATM PIN must contain exactly 4 digits.")
            return redirect("generate_pin")

        if new_pin != confirm_pin:
            messages.error(request, "ATM PINs do not match.")
            return redirect("generate_pin")

        customer.atm_pin = make_password(new_pin)
        customer.save(update_fields=["atm_pin"])

        try:
            send_mail(
                subject="KHARCHA BANK - ATM PIN Created",
                message=(
                    "Your ATM PIN has been created successfully.\n"
                    "You can now use it for Deposit and Withdraw transactions."
                ),
                from_email=None,
                recipient_list=[customer.email],
                fail_silently=False,
            )

            messages.success(
                request,
                "ATM PIN created successfully. Confirmation email sent."
            )

        except Exception:
            messages.warning(
                request,
                "ATM PIN created successfully, but confirmation email could not be sent."
            )

        return redirect("dashboard")

    return render(request, "banking/set_atm_pin.html")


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
@admin_required


@admin_required
def admin_dashboard(request):

    account_number = request.GET.get("account_number", "").strip()
    transaction_number = request.GET.get("transaction_number", "").strip()

    searched_customer = None
    account_transactions=[]
    searched_transaction = None

    error = ""
    transaction_error = ""

    # Account Number Search
    if account_number:
        try:
            searched_customer = Customer.objects.get(
                account_number=account_number
            )

            account_transactions = Transaction.objects.filter(
                Q(customer=searched_customer) |
                Q(to_customer=searched_customer)
            ).select_related(
                "customer", "to_customer"
            ).order_by("-date")
        except Customer.DoesNotExist:
            error = "Account Number not found!"

    # Transaction Number Search
    if transaction_number:
        if transaction_number.isdigit():
            try:
                searched_transaction = Transaction.objects.select_related(
                    "customer", "to_customer"
                ).get(id=int(transaction_number))

            except Transaction.DoesNotExist:
                transaction_error = "Transaction Number not found!"
        else:
            transaction_error = "Enter a valid Transaction Number!"

    return render(request, "banking/admin_dashboard.html", {
        "total_customers": Customer.objects.count(),
        "total_transactions": Transaction.objects.count(),

        "account_number": account_number,
        "searched_customer": searched_customer,
        "account_transactions": account_transactions,
        "error": error,

        "transaction_number": transaction_number,
        "searched_transaction": searched_transaction,
        "transaction_error": transaction_error,
    })
@admin_required

@admin_required
def admin_customer_detail(request, account_number):

    customer = get_object_or_404(
        Customer,
        account_number=account_number
    )

    # Password verification
    if request.method == "POST":

        password = request.POST.get("admin_password", "")

        admin_user = authenticate(
            request,
            username=request.admin_user.get_username(),
            password=password
        )

        if (
            admin_user is None
            or admin_user.id != request.admin_user.id
            or not admin_user.is_staff
            or not admin_user.is_active
        ):
            return render(
                request,
                "banking/admin_customer_detail.html",
                {
                    "account_number": account_number,
                    "password_required": True,
                    "error": "Incorrect Admin Password!",
                }
            )

        # Correct password: show customer details
        transactions = Transaction.objects.filter(
            Q(customer=customer) | Q(to_customer=customer)
        ).select_related(
            "customer", "to_customer"
        ).order_by("-date")

        #Decrypt customer details

        mobile=customer.get_mobile()
        aadhaar = customer.get_aadhar_card() or ""

        masked_aadhaar = (
            "XXXX XXXX " + aadhaar[-4:]
            if len(aadhaar) >= 4
            else "Not Available"
        )

        return render(
            request,
            "banking/admin_customer_detail.html",
            {
                "customer": customer,
                "mobile":mobile,
                "transactions": transactions,
                "masked_aadhaar": masked_aadhaar,
                "show_details": True,
            }
        )

    # GET request: ask for admin password first
    return render(
        request,
        "banking/admin_customer_detail.html",
        {
            "account_number": account_number,
            "password_required": True,
        }
    )

# ADMIN LOGOUT
def admin_logout(request):

    response = redirect("admin_login")

    response.delete_cookie(
        ADMIN_COOKIE_NAME,
        samesite="Lax"
    )

    return response

@login_required

@login_required
def forgot_atm_pin(request):

    customer = Customer.objects.get(user=request.user)

    if request.method == "POST":

        if not customer.email:
            messages.error(request, "Registered email address not found.")
            return redirect("dashboard")

        # Invalidate previous unused OTPs
        ATMPinResetOTP.objects.filter(
            customer=customer,
            is_used=False
        ).update(is_used=True)

        # Generate 6-digit OTP
        otp = str(secrets.randbelow(900000) + 100000)

        otp_record = ATMPinResetOTP.objects.create(
            customer=customer,
            otp_hash=make_password(otp),
            expires_at=timezone.now() + timedelta(minutes=5)
        )

        try:
            send_mail(
                subject="KHARCHA BANK - ATM PIN Reset OTP",
                message=(
                    f"Your ATM PIN reset OTP is: {otp}\n\n"
                    "This OTP is valid for 5 minutes.\n"
                    "Do not share this OTP with anyone."
                ),
                from_email=None,
                recipient_list=[customer.email],
                fail_silently=False,
            )

            request.session["atm_pin_reset_otp_id"] = otp_record.id

            messages.success(
                request,
                "OTP sent successfully to your registered email."
            )

            return redirect("verify_atm_pin_otp")

        except Exception:
            otp_record.is_used = True
            otp_record.save(update_fields=["is_used"])

            messages.error(
                request,
                "Unable to send OTP. Please try again."
            )

    return render(request, "banking/forgot_atm_pin.html")


@login_required
def verify_atm_pin_otp(request):

    otp_id = request.session.get("atm_pin_reset_otp_id")

    if not otp_id:
        messages.error(request, "Please request a new OTP.")
        return redirect("forgot_atm_pin")

    if request.method == "POST":

        entered_otp = request.POST.get("otp", "").strip()

        try:
            with transaction.atomic():

                otp_record = ATMPinResetOTP.objects.select_for_update().get(
                    id=otp_id,
                    customer__user=request.user,
                    is_used=False
                )

                if timezone.now() > otp_record.expires_at:
                    otp_record.is_used = True
                    otp_record.save(update_fields=["is_used"])
                    messages.error(request, "OTP has expired. Please request a new OTP.")
                    return redirect("forgot_atm_pin")

                if otp_record.attempts >= 5:
                    otp_record.is_used = True
                    otp_record.save(update_fields=["is_used"])
                    messages.error(request, "Maximum OTP attempts exceeded.")
                    return redirect("forgot_atm_pin")

                if not entered_otp.isdigit() or not check_password(
                    entered_otp, otp_record.otp_hash
                ):
                    otp_record.attempts += 1
                    otp_record.save(update_fields=["attempts"])
                    messages.error(request, "Invalid OTP. Please try again.")
                    return redirect("verify_atm_pin_otp")

                otp_record.is_used = True
                otp_record.save(update_fields=["is_used"])

            request.session["atm_pin_reset_verified"] = True

            return redirect("reset_atm_pin")

        except ATMPinResetOTP.DoesNotExist:
            messages.error(request, "Invalid OTP session. Please request a new OTP.")
            return redirect("forgot_atm_pin")

    return render(request, "banking/verify_atm_pin_otp.html")



@login_required
def reset_atm_pin(request):

    if not request.session.get("atm_pin_reset_verified"):
        messages.error(request, "Please verify your OTP first.")
        return redirect("forgot_atm_pin")

    if request.method == "POST":

        new_pin = request.POST.get("new_pin", "").strip()
        confirm_pin = request.POST.get("confirm_pin", "").strip()

        if not new_pin.isdigit() or len(new_pin) != 4:
            messages.error(request, "ATM PIN must contain exactly 4 digits.")
            return redirect("reset_atm_pin")

        if new_pin != confirm_pin:
            messages.error(request, "ATM PINs do not match.")
            return redirect("reset_atm_pin")

        customer = Customer.objects.get(user=request.user)

        customer.atm_pin = make_password(new_pin)
        customer.save(update_fields=["atm_pin"])

        # Clear reset session data
        request.session.pop("atm_pin_reset_verified", None)
        request.session.pop("atm_pin_reset_otp_id", None)

        messages.success(
            request,
            "Your ATM PIN has been reset successfully."
        )

        return redirect("dashboard")

    return render(request, "banking/reset_atm_pin.html")

