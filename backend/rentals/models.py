from django.conf import settings
from django.db import models
from django.db.models import F, Q


class WebUser(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='rental_profile',
    )
    phone = models.CharField(max_length=32, blank=True)
    driver_license_number = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'users'

    def __str__(self):
        return self.user.get_username()


class WebHub(models.Model):
    name = models.CharField(max_length=120)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'web_hubs'
        ordering = ['city', 'name']

    def __str__(self):
        return f'{self.name} ({self.city})'


class WebCar(models.Model):
    class Transmission(models.TextChoices):
        AUTOMATIC = 'automatic', 'Automatic'
        MANUAL = 'manual', 'Manual'

    class FuelType(models.TextChoices):
        PETROL = 'petrol', 'Petrol'
        DIESEL = 'diesel', 'Diesel'
        HYBRID = 'hybrid', 'Hybrid'
        ELECTRIC = 'electric', 'Electric'

    hub = models.ForeignKey(
        WebHub,
        on_delete=models.PROTECT,
        related_name='cars',
    )
    registration_number = models.CharField(max_length=32, unique=True)
    make = models.CharField(max_length=80)
    model = models.CharField(max_length=80)
    year = models.PositiveSmallIntegerField()
    seats = models.PositiveSmallIntegerField(default=5)
    transmission = models.CharField(
        max_length=10,
        choices=Transmission.choices,
        default=Transmission.AUTOMATIC,
    )
    fuel_type = models.CharField(
        max_length=10,
        choices=FuelType.choices,
        default=FuelType.PETROL,
    )
    daily_rate = models.DecimalField(max_digits=9, decimal_places=2)
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'web_cars'
        ordering = ['make', 'model', 'year']

    def __str__(self):
        return f'{self.year} {self.make} {self.model}'


class WebBooking(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        CONFIRMED = 'confirmed', 'Confirmed'
        IN_PROGRESS = 'in_progress', 'In progress'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    user = models.ForeignKey(
        WebUser,
        on_delete=models.PROTECT,
        related_name='bookings',
    )
    car = models.ForeignKey(
        WebCar,
        on_delete=models.PROTECT,
        related_name='bookings',
    )
    pickup_hub = models.ForeignKey(
        WebHub,
        on_delete=models.PROTECT,
        related_name='pickup_bookings',
    )
    dropoff_hub = models.ForeignKey(
        WebHub,
        on_delete=models.PROTECT,
        related_name='dropoff_bookings',
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'web_bookings'
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=F('starts_at')),
                name='web_booking_end_after_start',
            ),
        ]

    def __str__(self):
        return f'Booking {self.pk}: {self.car}'


class WebHandover(models.Model):
    class HandoverType(models.TextChoices):
        PICKUP = 'pickup', 'Pickup'
        RETURN = 'return', 'Return'

    booking = models.ForeignKey(
        WebBooking,
        on_delete=models.CASCADE,
        related_name='handovers',
    )
    handover_type = models.CharField(max_length=6, choices=HandoverType.choices)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='completed_vehicle_handovers',
        null=True,
        blank=True,
    )
    odometer_km = models.PositiveIntegerField()
    fuel_level_percent = models.PositiveSmallIntegerField()
    notes = models.TextField(blank=True)
    completed_at = models.DateTimeField()

    class Meta:
        db_table = 'web_handovers'
        ordering = ['completed_at']
        constraints = [
            models.UniqueConstraint(
                fields=['booking', 'handover_type'],
                name='web_handover_booking_type_uniq',
            ),
            models.CheckConstraint(
                condition=Q(fuel_level_percent__lte=100),
                name='web_handover_fuel_at_most_100',
            ),
        ]

    def __str__(self):
        return f'{self.get_handover_type_display()} for booking {self.booking_id}'
