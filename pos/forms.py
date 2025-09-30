from django import forms

class CustomerLookupForm(forms.Form):
    customerID = forms.IntegerField(label='Customer ID', min_value=1, required=True)
