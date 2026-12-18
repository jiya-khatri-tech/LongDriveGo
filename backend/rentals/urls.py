from django.urls import path
from django.contrib.auth.views import LoginView, LogoutView

from .forms import StyledAuthenticationForm
from . import views

app_name = 'rentals'

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path(
        'login/',
        LoginView.as_view(
            template_name='rentals/login.html',
            authentication_form=StyledAuthenticationForm,
        ),
        name='login',
    ),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('cars/', views.car_list, name='car-list'),
    path('cars/<int:car_id>/', views.car_detail, name='car-detail'),
    path('cars/<int:car_id>/book/', views.book_car, name='book-car'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path(
        'bookings/<int:booking_id>/cancel/',
        views.cancel_booking,
        name='cancel-booking',
    ),
    path('staff/', views.staff_dashboard, name='staff-dashboard'),
    path(
        'staff/bookings/<int:booking_id>/status/',
        views.staff_booking_status,
        name='staff-booking-status',
    ),
    path(
        'staff/bookings/<int:booking_id>/handover/',
        views.staff_handover,
        name='staff-handover',
    ),
]
