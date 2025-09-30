from django import forms
from .models import Customer, Product

class CustomerLookupForm(forms.Form):
    customerID = forms.IntegerField(label='Customer ID', min_value=1, required=True)

class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ['identity', 'name', 'balance', 'photo']

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name', 'price']
