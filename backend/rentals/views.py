import math

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET
from django.views.decorators.http import require_POST

from .forms import (
    BookingForm,
    HandoverForm,
    RegistrationForm,
    has_booking_conflict,
)
from .models import WebBooking, WebCar, WebHandover, WebHub, WebUser


@require_GET
def home(request):
    featured_cars = (
        WebCar.objects.filter(is_available=True, hub__is_active=True)
        .select_related('hub')
        .order_by('daily_rate')[:3]
    )
    return render(
        request,
        'rentals/home.html',
        {'featured_cars': featured_cars},
    )


def register(request):
    if request.user.is_authenticated:
        return redirect('rentals:dashboard')

    form = RegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Your account is ready. Welcome to LongDriveGo.')
        return redirect('rentals:dashboard')
    return render(request, 'rentals/register.html', {'form': form})


def active_cars():
    return (
        WebCar.objects.filter(is_available=True, hub__is_active=True)
        .select_related('hub')
        .order_by('daily_rate', 'make', 'model')
    )


@require_GET
def car_list(request):
    cars = active_cars()
    return render(request, 'rentals/cars.html', {'cars': cars})


@require_GET
def car_detail(request, car_id):
    car = get_object_or_404(
        WebCar.objects.select_related('hub'),
        pk=car_id,
        hub__is_active=True,
    )
    return render(request, 'rentals/car_detail.html', {'car': car})


@login_required
def book_car(request, car_id):
    car = get_object_or_404(
        WebCar.objects.select_related('hub'),
        pk=car_id,
        hub__is_active=True,
    )
    if not car.is_available:
        messages.error(request, 'This car is currently unavailable.')
        return redirect('rentals:car-detail', car_id=car.pk)
    form = BookingForm(request.POST or None, car=car)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            locked_car = (
                WebCar.objects.select_for_update()
                .select_related('hub')
                .get(pk=car.pk)
            )
            starts_at = form.cleaned_data['starts_at']
            ends_at = form.cleaned_data['ends_at']
            if (
                not locked_car.is_available
                or not locked_car.hub.is_active
                or has_booking_conflict(locked_car, starts_at, ends_at)
            ):
                form.add_error(
                    None,
                    'This car is no longer available for those dates.',
                )
            else:
                booking = form.save(commit=False)
                booking.car = locked_car
                booking.user, _ = WebUser.objects.get_or_create(user=request.user)
                rental_days = max(
                    1,
                    math.ceil((ends_at - starts_at).total_seconds() / 86400),
                )
                booking.total_price = locked_car.daily_rate * rental_days
                booking.save()
        if not form.errors:
            messages.success(request, 'Your booking request has been received.')
            return redirect('rentals:dashboard')
    return render(
        request,
        'rentals/booking_form.html',
        {'form': form, 'car': car},
    )


@login_required
@require_GET
def dashboard(request):
    profile, _ = WebUser.objects.get_or_create(user=request.user)
    bookings = (
        profile.bookings.select_related(
            'car',
            'pickup_hub',
            'dropoff_hub',
        )
        .prefetch_related('handovers')
        .all()
    )
    return render(
        request,
        'rentals/dashboard.html',
        {'bookings': bookings, 'profile': profile},
    )


@login_required
@require_POST
def cancel_booking(request, booking_id):
    with transaction.atomic():
        booking = get_object_or_404(
            WebBooking.objects.select_for_update(),
            pk=booking_id,
            user__user=request.user,
        )
        if booking.status not in (
            WebBooking.Status.PENDING,
            WebBooking.Status.CONFIRMED,
        ) or booking.starts_at <= timezone.now():
            messages.error(request, 'This booking can no longer be cancelled online.')
        else:
            booking.status = WebBooking.Status.CANCELLED
            booking.save(update_fields=('status', 'updated_at'))
            messages.success(request, 'Your booking was cancelled.')
    return redirect('rentals:dashboard')


@staff_member_required(login_url='rentals:login')
@require_GET
def staff_dashboard(request):
    bookings = (
        WebBooking.objects.select_related(
            'user__user',
            'car',
            'pickup_hub',
            'dropoff_hub',
        )
        .prefetch_related('handovers')
        .all()[:50]
    )
    return render(
        request,
        'rentals/staff_dashboard.html',
        {
            'bookings': bookings,
            'car_count': WebCar.objects.count(),
            'hub_count': WebHub.objects.count(),
            'customer_count': WebUser.objects.count(),
        },
    )


@staff_member_required(login_url='rentals:login')
@require_POST
def staff_booking_status(request, booking_id):
    target_status = request.POST.get('status')
    allowed_transitions = {
        WebBooking.Status.PENDING: {
            WebBooking.Status.CONFIRMED,
            WebBooking.Status.CANCELLED,
        },
        WebBooking.Status.CONFIRMED: {WebBooking.Status.CANCELLED},
    }
    with transaction.atomic():
        booking = get_object_or_404(
            WebBooking.objects.select_for_update(),
            pk=booking_id,
        )
        if target_status not in allowed_transitions.get(booking.status, set()):
            messages.error(request, 'That booking status change is not allowed.')
        else:
            booking.status = target_status
            booking.save(update_fields=('status', 'updated_at'))
            messages.success(request, 'Booking status updated.')
    return redirect('rentals:staff-dashboard')


@staff_member_required(login_url='rentals:login')
def staff_handover(request, booking_id):
    booking = get_object_or_404(
        WebBooking.objects.select_related('car', 'user__user'),
        pk=booking_id,
    )
    form = HandoverForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            locked_booking = WebBooking.objects.select_for_update().get(pk=booking.pk)
            handover_type = form.cleaned_data['handover_type']
            expected_status = (
                WebBooking.Status.CONFIRMED
                if handover_type == WebHandover.HandoverType.PICKUP
                else WebBooking.Status.IN_PROGRESS
            )
            if locked_booking.status != expected_status:
                form.add_error(
                    None,
                    'The booking status does not allow this handover yet.',
                )
            elif locked_booking.handovers.filter(
                handover_type=handover_type,
            ).exists():
                form.add_error(None, 'This handover has already been recorded.')
            elif (
                handover_type == WebHandover.HandoverType.RETURN
                and not locked_booking.handovers.filter(
                    handover_type=WebHandover.HandoverType.PICKUP,
                ).exists()
            ):
                form.add_error(None, 'Record the pickup handover before the return.')
            else:
                handover = form.save(commit=False)
                handover.booking = locked_booking
                handover.completed_by = request.user
                handover.completed_at = timezone.now()
                handover.save()
                locked_booking.status = (
                    WebBooking.Status.IN_PROGRESS
                    if handover_type == WebHandover.HandoverType.PICKUP
                    else WebBooking.Status.COMPLETED
                )
                locked_booking.save(update_fields=('status', 'updated_at'))
        if not form.errors:
            messages.success(request, 'Vehicle handover recorded.')
            return redirect('rentals:staff-dashboard')
    return render(
        request,
        'rentals/handover_form.html',
        {'form': form, 'booking': booking},
    )


@require_GET
def health(request):
    return JsonResponse({'status': 'ok'})
