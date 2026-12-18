from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from .models import WebBooking, WebCar, WebHandover, WebHub, WebUser


class LongDriveGoPageTests(TestCase):
    def test_landing_page_renders_brand_and_responsive_base(self):
        response = self.client.get(reverse('rentals:home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'LongDriveGo')
        self.assertContains(response, 'cdn.tailwindcss.com')
        self.assertContains(response, '#50665A')
        self.assertContains(response, 'How it works')
        self.assertContains(response, 'Take the long way.')

    def test_health_endpoint_is_get_only_and_returns_status(self):
        response = self.client.get('/api/health')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})
        self.assertEqual(self.client.post('/api/health').status_code, 405)


class RentalModelTests(TestCase):
    def test_booking_and_handover_relationships(self):
        auth_user = get_user_model().objects.create_user(
            username='driver',
            password='test-password',
        )
        profile = WebUser.objects.create(user=auth_user, phone='555-0100')
        hub = WebHub.objects.create(name='Central', address='1 Main St', city='Pune')
        car = WebCar.objects.create(
            hub=hub,
            registration_number='MH12AB1234',
            make='Example',
            model='Tourer',
            year=2025,
            daily_rate='75.00',
        )
        booking = WebBooking.objects.create(
            user=profile,
            car=car,
            pickup_hub=hub,
            dropoff_hub=hub,
            starts_at='2026-12-20T09:00:00Z',
            ends_at='2026-12-22T09:00:00Z',
            total_price='150.00',
        )
        handover = WebHandover.objects.create(
            booking=booking,
            handover_type=WebHandover.HandoverType.PICKUP,
            completed_by=auth_user,
            odometer_km=12000,
            fuel_level_percent=80,
            completed_at='2026-12-20T09:00:00Z',
        )

        self.assertEqual(profile.bookings.get(), booking)
        self.assertEqual(hub.cars.get(), car)
        self.assertEqual(booking.handovers.get(), handover)
        self.assertEqual(
            [WebUser._meta.db_table, WebCar._meta.db_table, WebHub._meta.db_table,
             WebBooking._meta.db_table, WebHandover._meta.db_table],
            ['users', 'web_cars', 'web_hubs', 'web_bookings', 'web_handovers'],
        )


class CustomerFlowTests(TestCase):
    def setUp(self):
        self.hub = WebHub.objects.create(
            name='Central',
            address='1 Main St',
            city='Pune',
        )
        self.car = WebCar.objects.create(
            hub=self.hub,
            registration_number='MH12AB0001',
            make='Example',
            model='Tourer',
            year=2025,
            daily_rate='75.00',
        )

    def test_car_listing_and_detail_pages_render(self):
        response = self.client.get(reverse('rentals:car-list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Example Tourer')
        detail = self.client.get(
            reverse('rentals:car-detail', args=[self.car.pk]),
        )
        self.assertContains(detail, 'Choose dates')

    def test_dashboard_and_booking_require_authentication(self):
        dashboard_url = reverse('rentals:dashboard')
        booking_url = reverse('rentals:book-car', args=[self.car.pk])

        self.assertRedirects(
            self.client.get(dashboard_url),
            f"{reverse('rentals:login')}?next={dashboard_url}",
        )
        self.assertRedirects(
            self.client.get(booking_url),
            f"{reverse('rentals:login')}?next={booking_url}",
        )

    def test_registration_creates_profile_and_signs_user_in(self):
        response = self.client.post(
            reverse('rentals:register'),
            {
                'username': 'roaduser',
                'email': 'roaduser@example.com',
                'phone': '555-0101',
                'driver_license_number': 'DL-001',
                'password1': 'ThoroughRoadTrip!82',
                'password2': 'ThoroughRoadTrip!82',
            },
        )

        self.assertRedirects(response, reverse('rentals:dashboard'))
        user = get_user_model().objects.get(username='roaduser')
        self.assertTrue(user.check_password('ThoroughRoadTrip!82'))
        self.assertEqual(user.rental_profile.driver_license_number, 'DL-001')
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_existing_user_can_sign_in_and_sign_out(self):
        user = get_user_model().objects.create_user(
            username='returning-driver',
            password='ThoroughRoadTrip!82',
        )

        response = self.client.post(
            reverse('rentals:login'),
            {'username': user.username, 'password': 'ThoroughRoadTrip!82'},
        )
        self.assertRedirects(response, reverse('rentals:dashboard'))
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

        response = self.client.post(reverse('rentals:logout'))

        self.assertRedirects(response, reverse('rentals:home'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_user_can_request_a_booking_and_see_it_on_dashboard(self):
        user = get_user_model().objects.create_user(
            username='driver',
            password='test-password',
        )
        profile = WebUser.objects.create(user=user)
        self.client.force_login(user)
        starts_at = timezone.localtime(
            timezone.now() + timedelta(days=5)
        ).replace(second=0, microsecond=0)
        ends_at = starts_at + timedelta(days=2)

        response = self.client.post(
            reverse('rentals:book-car', args=[self.car.pk]),
            {
                'starts_at': starts_at.strftime('%Y-%m-%dT%H:%M'),
                'ends_at': ends_at.strftime('%Y-%m-%dT%H:%M'),
                'pickup_hub': self.hub.pk,
                'dropoff_hub': self.hub.pk,
            },
        )

        self.assertRedirects(response, reverse('rentals:dashboard'))
        booking = WebBooking.objects.get(user=profile, car=self.car)
        self.assertEqual(booking.total_price, 150)
        dashboard = self.client.get(reverse('rentals:dashboard'))
        self.assertContains(dashboard, 'Example Tourer')

    def test_booking_rejects_an_overlapping_reservation(self):
        user = get_user_model().objects.create_user(
            username='first-driver',
            password='test-password',
        )
        profile = WebUser.objects.create(user=user)
        starts_at = timezone.localtime(
            timezone.now() + timedelta(days=5)
        ).replace(second=0, microsecond=0)
        ends_at = starts_at + timedelta(days=2)
        WebBooking.objects.create(
            user=profile,
            car=self.car,
            pickup_hub=self.hub,
            dropoff_hub=self.hub,
            starts_at=starts_at,
            ends_at=ends_at,
            total_price='150.00',
            status=WebBooking.Status.CONFIRMED,
        )
        second_user = get_user_model().objects.create_user(
            username='second-driver',
            password='test-password',
        )
        self.client.force_login(second_user)

        response = self.client.post(
            reverse('rentals:book-car', args=[self.car.pk]),
            {
                'starts_at': (starts_at + timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M'),
                'ends_at': ends_at.strftime('%Y-%m-%dT%H:%M'),
                'pickup_hub': self.hub.pk,
                'dropoff_hub': self.hub.pk,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already booked')
        self.assertEqual(WebBooking.objects.filter(car=self.car).count(), 1)

    def test_customer_can_only_cancel_their_own_future_booking(self):
        owner = get_user_model().objects.create_user(
            username='booking-owner',
            password='test-password',
        )
        other_user = get_user_model().objects.create_user(
            username='other-driver',
            password='test-password',
        )
        profile = WebUser.objects.create(user=owner)
        starts_at = timezone.now() + timedelta(days=5)
        booking = WebBooking.objects.create(
            user=profile,
            car=self.car,
            pickup_hub=self.hub,
            dropoff_hub=self.hub,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(days=1),
            total_price='75.00',
        )

        self.client.force_login(other_user)
        response = self.client.post(
            reverse('rentals:cancel-booking', args=[booking.pk]),
        )
        self.assertEqual(response.status_code, 404)

        self.client.force_login(owner)
        response = self.client.post(
            reverse('rentals:cancel-booking', args=[booking.pk]),
        )
        self.assertRedirects(response, reverse('rentals:dashboard'))
        booking.refresh_from_db()
        self.assertEqual(booking.status, WebBooking.Status.CANCELLED)


class StaffFlowTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            username='staff',
            password='staff-password',
            is_staff=True,
        )
        customer = get_user_model().objects.create_user(
            username='customer',
            password='customer-password',
        )
        self.profile = WebUser.objects.create(user=customer)
        self.hub = WebHub.objects.create(
            name='Central',
            address='1 Main St',
            city='Pune',
        )
        self.car = WebCar.objects.create(
            hub=self.hub,
            registration_number='MH12AB0002',
            make='Example',
            model='Cruiser',
            year=2025,
            daily_rate='80.00',
        )
        self.booking = WebBooking.objects.create(
            user=self.profile,
            car=self.car,
            pickup_hub=self.hub,
            dropoff_hub=self.hub,
            starts_at=timezone.now() + timedelta(days=3),
            ends_at=timezone.now() + timedelta(days=5),
            total_price='160.00',
        )

    def test_staff_confirms_booking_and_records_pickup_and_return(self):
        self.client.force_login(self.staff)
        dashboard = self.client.get(reverse('rentals:staff-dashboard'))
        self.assertContains(dashboard, 'Staff dashboard')
        status_url = reverse(
            'rentals:staff-booking-status',
            args=[self.booking.pk],
        )
        response = self.client.post(
            status_url,
            {'status': WebBooking.Status.CONFIRMED},
        )
        self.assertRedirects(response, reverse('rentals:staff-dashboard'))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, WebBooking.Status.CONFIRMED)

        handover_url = reverse('rentals:staff-handover', args=[self.booking.pk])
        self.assertContains(self.client.get(handover_url), 'Record vehicle handover')
        pickup = self.client.post(
            handover_url,
            {
                'handover_type': WebHandover.HandoverType.PICKUP,
                'odometer_km': 12000,
                'fuel_level_percent': 80,
                'notes': 'Vehicle condition checked.',
            },
        )
        self.assertRedirects(pickup, reverse('rentals:staff-dashboard'))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, WebBooking.Status.IN_PROGRESS)

        returned = self.client.post(
            handover_url,
            {
                'handover_type': WebHandover.HandoverType.RETURN,
                'odometer_km': 12200,
                'fuel_level_percent': 65,
                'notes': '',
            },
        )
        self.assertRedirects(returned, reverse('rentals:staff-dashboard'))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, WebBooking.Status.COMPLETED)
        self.assertEqual(self.booking.handovers.count(), 2)

    def test_non_staff_cannot_open_staff_dashboard(self):
        self.client.force_login(self.profile.user)

        response = self.client.get(reverse('rentals:staff-dashboard'))

        self.assertRedirects(response, f"{reverse('rentals:login')}?next={reverse('rentals:staff-dashboard')}")
