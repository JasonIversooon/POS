from django.shortcuts import render
from django.http import JsonResponse, HttpResponseBadRequest
from django.db import transaction
from decimal import Decimal, InvalidOperation
import json

from .models import Product, Customer, Order, OrderItem
from .forms import CustomerLookupForm


def dashboard(request):
    return render(request, 'dashboard.html')

def billing(request):
    if request.method == 'GET':
        form = CustomerLookupForm()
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

            # Create order with secure total
            order = Order.objects.create(customer=customer, total_price=total_price, success=False)

            # Create order items with quantity and price snapshot
            order_items = []
            for pid, qty in quantity_map.items():
                product = products[pid]
                item = OrderItem(product=product, order=order, quantity=qty, price_at_purchase=product.price)
                order_items.append(item)
            OrderItem.objects.bulk_create(order_items)

            # Balance check
            if total_price <= customer.balance:
                customer.balance -= total_price
                customer.save()
                order.success = True
                order.save()
            else:
                order.save()  # saved already, but in case future fields added
    except Customer.DoesNotExist:
        return HttpResponseBadRequest('Customer not found')
    except InvalidOperation:
        return HttpResponseBadRequest('Invalid price computation')

    # Render template response
    return render(request, 'order.html', {'success': order.success})
