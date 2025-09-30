from django.db import models
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver


class Product(models.Model):
    name = models.CharField(max_length=50)
    price = models.DecimalField(max_digits=6, decimal_places=2)

    def __str__(self):
        return self.name


def customer_photo_directory(instance, filename):
    return 'customers/{0}_{1}'.format(instance.identity, instance.name)


class Customer(models.Model):
    """Represents a POS customer record.

    Historically `identity` was manually entered. We now auto-generate the next
    integer identity when a related auth User is created, and tie the two
    together via a OneToOneField. Existing rows (if any) will remain valid; for
    them "user" can be left NULL.
    """

    identity = models.IntegerField(primary_key=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='customer_profile',
        null=True,
        blank=True,
        help_text="Linked auth user; auto-created on user registration."
    )
    name = models.CharField(max_length=50)
    balance = models.DecimalField(max_digits=8, decimal_places=2)
    photo = models.ImageField(upload_to=customer_photo_directory, null=True)

    def __str__(self):
        return '{0} ({1})'.format(self.identity, self.name)

    @staticmethod
    def next_identity():
        last = Customer.objects.order_by('-identity').values_list('identity', flat=True).first()
        return (last or 0) + 1


User = get_user_model()


@receiver(post_save, sender=User)
def create_customer_for_new_user(sender, instance, created, **kwargs):
    """Auto create a Customer linked to the newly registered auth user.

    The customer's identity auto-increments from the current maximum.
    Initial balance is set to 0.00; name mirrors the username (can be edited later).
    """
    if not created:
        return
    # Only create if there is not already a customer_profile (shouldn't be)
    if hasattr(instance, 'customer_profile'):
        return
    Customer.objects.create(
        identity=Customer.next_identity(),
        user=instance,
        name=instance.username,
        balance=0,
    )


class Order(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    success = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now=True)
    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name='processed_orders')

    def __str__(self):
        return 'Order {0}'.format(self.id)

class OrderItem(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    timestamp = models.DateTimeField(auto_now=True)
    # New fields: quantity of this product in the order and price snapshot at time of purchase
    quantity = models.PositiveIntegerField(default=1)
    price_at_purchase = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True,
                                            help_text="Product unit price at the time this item was added.")

    def save(self, *args, **kwargs):
        # If price_at_purchase not set, capture current product price
        if self.price_at_purchase is None:
            self.price_at_purchase = self.product.price
        super().save(*args, **kwargs)
