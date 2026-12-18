from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import transaction
from django.utils import timezone

from .models import WebBooking, WebCar, WebHandover, WebHub, WebUser


def _style_fields(form):
    for field in form.fields.values():
        if isinstance(field.widget, forms.CheckboxInput):
            field.widget.attrs['class'] = 'form-checkbox'
        else:
            field.widget.attrs['class'] = 'form-input'


class RegistrationForm(UserCreationForm):
    email = forms.EmailField()
    phone = forms.CharField(max_length=32, required=False)
    driver_license_number = forms.CharField(max_length=64, required=False)

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ('username', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.order_fields(
            (
                'username',
                'email',
                'phone',
                'driver_license_number',
                'password1',
                'password2',
            )
        )
        _style_fields(self)

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            with transaction.atomic():
                user.save()
                WebUser.objects.create(
                    user=user,
                    phone=self.cleaned_data['phone'],
                    driver_license_number=self.cleaned_data[
                        'driver_license_number'
                    ],
                )
        return user


class StyledAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style_fields(self)


def has_booking_conflict(car, starts_at, ends_at):
    active_statuses = (
        WebBooking.Status.PENDING,
        WebBooking.Status.CONFIRMED,
        WebBooking.Status.IN_PROGRESS,
    )
    return WebBooking.objects.filter(
        car=car,
        status__in=active_statuses,
        starts_at__lt=ends_at,
        ends_at__gt=starts_at,
    ).exists()


class BookingForm(forms.ModelForm):
    pickup_hub = forms.ModelChoiceField(queryset=WebHub.objects.none())
    dropoff_hub = forms.ModelChoiceField(queryset=WebHub.objects.none())

    class Meta:
        model = WebBooking
        fields = ('starts_at', 'ends_at', 'pickup_hub', 'dropoff_hub')
        widgets = {
            'starts_at': forms.DateTimeInput(
                attrs={'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M',
            ),
            'ends_at': forms.DateTimeInput(
                attrs={'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M',
            ),
        }

    def __init__(self, *args, car, **kwargs):
        self.car = car
        super().__init__(*args, **kwargs)
        hubs = WebHub.objects.filter(is_active=True)
        self.fields['pickup_hub'].queryset = hubs
        self.fields['dropoff_hub'].queryset = hubs
        self.fields['starts_at'].input_formats = ['%Y-%m-%dT%H:%M']
        self.fields['ends_at'].input_formats = ['%Y-%m-%dT%H:%M']
        _style_fields(self)

    def clean(self):
        cleaned_data = super().clean()
        starts_at = cleaned_data.get('starts_at')
        ends_at = cleaned_data.get('ends_at')
        if starts_at and starts_at <= timezone.now():
            self.add_error('starts_at', 'Choose a pickup time in the future.')
        if starts_at and ends_at and ends_at <= starts_at:
            self.add_error('ends_at', 'Drop-off must be after pickup.')
        if (
            starts_at
            and ends_at
            and ends_at > starts_at
            and has_booking_conflict(self.car, starts_at, ends_at)
        ):
            raise forms.ValidationError(
                'This car is already booked for some of those dates.'
            )
        return cleaned_data


class HandoverForm(forms.ModelForm):
    class Meta:
        model = WebHandover
        fields = ('handover_type', 'odometer_km', 'fuel_level_percent', 'notes')
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style_fields(self)
