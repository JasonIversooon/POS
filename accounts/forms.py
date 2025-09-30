from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

class RegistrationForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput, label='Password')
    password_confirm = forms.CharField(widget=forms.PasswordInput, label='Confirm Password')
    ROLE_CHOICES = [
        ('customer', 'Customer'),
        ('admin', 'Admin/Staff'),
    ]
    role = forms.ChoiceField(choices=ROLE_CHOICES, label='Register as', initial='customer')

    class Meta:
        model = User
        fields = ['username', 'email', 'password']

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get('password')
        p2 = cleaned.get('password_confirm')
        if p1 and p2 and p1 != p2:
            raise ValidationError('Passwords do not match')
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        # Set staff status based on role
        role = self.cleaned_data.get('role')
        if role == 'admin':
            user.is_staff = True
        else:
            user.is_staff = False
        if commit:
            user.save()
        return user
