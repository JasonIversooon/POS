from django.shortcuts import render
from decimal import Decimal
from pos.models import Product, Customer, Order, OrderItem
from .forms import CustomerLookupForm
from django.contrib.auth.decorators import login_required

@login_required
def invoice_dashboard(request):
    return render(request, 'invoice_dashboard.html')

@login_required
def customer_invoice(request):
    if request.method != 'POST':
        form = CustomerLookupForm()
        return render(request, 'customer_invoice.html', {'form': form})

    form = CustomerLookupForm(request.POST)
    if not form.is_valid():
        return render(request, 'customer_invoice.html', {'form': form, 'error': 'Please correct the errors below.'})
    cid_int = form.cleaned_data['customerID']
    try:
        customer = Customer.objects.get(identity=cid_int)
    except Customer.DoesNotExist:
        form.add_error('customerID', 'Customer not found.')
        return render(request, 'customer_invoice.html', {'form': form, 'error': 'Customer not found.'})

    customer_orders = Order.objects.filter(customer=customer, success=True).order_by('-timestamp')
    total = sum((order.total_price for order in customer_orders), Decimal('0.00'))
    context = {
        'orders': list(customer_orders),
        'total': total,
        'customer': customer,
        'form': form,
    }
    return render(request, 'customer_invoice_detail.html', context)
