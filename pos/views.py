from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponseBadRequest
from django.db import transaction
from decimal import Decimal, InvalidOperation
import json

from .models import Product, Customer, Order, OrderItem
from .forms import CustomerLookupForm, CustomerForm, ProductForm
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages


@login_required
def dashboard(request):
    if request.user.is_staff:
        # Redirect staff to management dashboard (or show management links)
        return render(request, 'dashboard_staff.html')
    # Fetch the linked customer record if auto-created during registration
    customer = getattr(request.user, 'customer_profile', None)
    return render(request, 'dashboard.html', {'customer': customer})

@login_required
def billing(request):
    if request.method == 'GET':
        initial = {}
        if hasattr(request.user, 'customer_profile'):
            initial['customerID'] = request.user.customer_profile.identity
        form = CustomerLookupForm(initial=initial)
        return render(request, 'billing.html', {'form': form})
    form = CustomerLookupForm(request.POST)
    if not form.is_valid():
        return render(request, 'billing.html', {'form': form, 'error': 'Please correct the errors below.'})
    cid_int = form.cleaned_data['customerID']
    try:
        customer = Customer.objects.get(pk=cid_int)
    except Customer.DoesNotExist:
        form.add_error('customerID', 'Customer not found.')
        return render(request, 'billing.html', {'form': form, 'error': 'Customer not found.'})
    products = list(Product.objects.all())
    return render(request, 'billing_details.html', {'customer': customer, 'products': products})

@login_required
def order(request):
    if request.method != 'POST':
        return HttpResponseBadRequest('Invalid method')

    raw_payload = request.POST.get('data')
    if not raw_payload:
        return HttpResponseBadRequest('Missing data payload')

    try:
        data = json.loads(raw_payload)
    except json.JSONDecodeError:
        return HttpResponseBadRequest('Malformed JSON')

    required_keys = {'customer_id', 'product_ids'}
    if not required_keys.issubset(data.keys()):
        return HttpResponseBadRequest('Missing required fields')

    customer_id = data['customer_id']
    product_ids = data.get('product_ids', [])
    if not isinstance(product_ids, list) or len(product_ids) == 0:
        return HttpResponseBadRequest('No products provided')

    # Collapse duplicates into quantities
    quantity_map = {}
    for pid in product_ids:
        try:
            pid_int = int(pid)
        except (TypeError, ValueError):
            return HttpResponseBadRequest('Invalid product id')
        quantity_map[pid_int] = quantity_map.get(pid_int, 0) + 1

    try:
        with transaction.atomic():
            # Lock customer row to avoid race conditions on balance
            customer = Customer.objects.select_for_update().get(pk=customer_id)

            # Fetch all products in one query
            products = {p.id: p for p in Product.objects.filter(id__in=quantity_map.keys())}
            if len(products) != len(quantity_map):
                return HttpResponseBadRequest('One or more products not found')

            # Recompute total using authoritative product prices
            total_price = Decimal('0.00')
            for pid, qty in quantity_map.items():
                price = products[pid].price
                total_price += (price * qty)

            # Payment handling: support optional payment object
            # payment: { method: 'cash'|'card'|'account', amount: '12.34' }
            payment = data.get('payment') or {}
            pay_method = payment.get('method') if isinstance(payment, dict) else None
            pay_amount_raw = payment.get('amount') if isinstance(payment, dict) else None

            # Validate payment first (do not create order until payment is approved)
            if not pay_method:
                # default to account
                if total_price > customer.balance:
                    return HttpResponseBadRequest('Insufficient account balance')
                # approved: will deduct below
                pay_method = 'account'

            # parse amount if provided
            pay_amount = None
            if pay_amount_raw is not None:
                try:
                    pay_amount = Decimal(str(pay_amount_raw))
                except InvalidOperation:
                    return HttpResponseBadRequest('Invalid payment amount')

            if pay_method == 'account':
                if total_price > customer.balance:
                    return HttpResponseBadRequest('Insufficient account balance')
            elif pay_method in ('cash', 'card'):
                if pay_amount is None:
                    return HttpResponseBadRequest('Missing payment amount')
                if pay_amount < total_price:
                    return HttpResponseBadRequest('Insufficient payment amount')
            else:
                return HttpResponseBadRequest('Unknown payment method')

            # Payment validated -> create order and items, then adjust balance if needed
            order = Order.objects.create(customer=customer, total_price=total_price, success=True, processed_by=request.user if request.user.is_authenticated else None)
            order_items = []
            for pid, qty in quantity_map.items():
                product = products[pid]
                item = OrderItem(product=product, order=order, quantity=qty, price_at_purchase=product.price)
                order_items.append(item)
            OrderItem.objects.bulk_create(order_items)

            if pay_method == 'account':
                customer.balance -= total_price
                customer.save()
    except Customer.DoesNotExist:
        return HttpResponseBadRequest('Customer not found')
    except InvalidOperation:
        return HttpResponseBadRequest('Invalid price computation')

    # Render template response
    return render(request, 'order.html', {'success': order.success})


@login_required
def topup(request):
    """Simple endpoint to top-up a customer's balance.

    Expects POST with form data: customer_id, amount
    Returns JSON: { balance: new_balance }
    """
    # Support GET to show a simple top-up form for manual use
    if request.method == 'GET':
        # If the logged-in user has a customer_profile, prefill it
        initial = {}
        if hasattr(request.user, 'customer_profile'):
            initial['customer_id'] = request.user.customer_profile.identity
        return render(request, 'topup.html', {'initial': initial})

    if request.method != 'POST':
        return HttpResponseBadRequest('Invalid method')

    cid = request.POST.get('customer_id')
    amount = request.POST.get('amount')
    if amount:
        amount = amount.replace(',', '')  # Remove commas for Decimal conversion
    if not cid or not amount:
        # If missing fields, prefer a friendly redirect for form submissions
        if request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
            return HttpResponseBadRequest('Missing fields')
        messages.error(request, 'Missing fields for top-up')
        return redirect('billing')
    try:
        with transaction.atomic():
            customer = Customer.objects.select_for_update().get(pk=int(cid))
            add = Decimal(str(amount))
            customer.balance = (customer.balance or Decimal('0.00')) + add
            customer.save()
    except Customer.DoesNotExist:
        return HttpResponseBadRequest('Customer not found')
    except InvalidOperation:
        return HttpResponseBadRequest('Invalid amount')

    # If AJAX, return JSON. Otherwise, redirect with a message.
    if request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
        return JsonResponse({'balance': str(customer.balance)})
    messages.success(request, f"Successfully topped up. New balance: ${customer.balance:,.2f}")
    return redirect('dashboard')


# ---------------- Management (Staff Only) -----------------
@staff_member_required
def customers_list(request):
    customers = Customer.objects.all().order_by('identity')
    return render(request, 'customers_list.html', {'customers': customers})

@staff_member_required
def customer_create(request):
    if request.method == 'POST':
        form = CustomerForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('customers_list')
    else:
        form = CustomerForm()
    return render(request, 'customer_form.html', {'form': form})

@staff_member_required
def products_list(request):
    products = Product.objects.all().order_by('name')
    return render(request, 'products_list.html', {'products': products})

@staff_member_required
def product_create(request):
    if request.method == 'POST':
        form = ProductForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('products_list')
    else:
        form = ProductForm()
    return render(request, 'product_form.html', {'form': form})
