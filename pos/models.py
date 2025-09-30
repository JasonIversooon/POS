from django.db import models


class Product(models.Model):
    name = models.CharField(max_length=50)
    price = models.DecimalField(max_digits=6, decimal_places=2)

    def __str__(self):
        return self.name


def customer_photo_directory(instance, filename):
    return 'customers/{0}_{1}'.format(instance.identity, instance.name)


class Customer(models.Model):
    identity = models.IntegerField(primary_key=True)
    name = models.CharField(max_length=50)
    balance = models.DecimalField(max_digits=6, decimal_places=2)
    photo = models.ImageField(upload_to=customer_photo_directory, null=True)

    def __str__(self):
        return '{0} ({1})'.format(self.identity, self.name)


class Order(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    success = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now=True)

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
