from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('billing/', views.billing, name='billing'),
    path('billing/order', views.order, name='order'),
    path('billing/topup', views.topup, name='topup'),
    # Management
    path('manage/customers/', views.customers_list, name='customers_list'),
    path('manage/customers/new/', views.customer_create, name='customer_create'),
    path('manage/products/', views.products_list, name='products_list'),
    path('manage/products/new/', views.product_create, name='product_create'),
]
