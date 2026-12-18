from django.contrib import admin

from .models import WebBooking, WebCar, WebHandover, WebHub, WebUser


@admin.register(WebUser)
class WebUserAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'driver_license_number')
    search_fields = ('user__username', 'user__email', 'phone')


@admin.register(WebHub)
class WebHubAdmin(admin.ModelAdmin):
    list_display = ('name', 'city', 'state', 'is_active')
    list_filter = ('is_active', 'city')
    search_fields = ('name', 'city', 'address')


@admin.register(WebCar)
class WebCarAdmin(admin.ModelAdmin):
    list_display = ('registration_number', 'make', 'model', 'hub', 'daily_rate', 'is_available')
    list_filter = ('is_available', 'transmission', 'fuel_type', 'hub')
    search_fields = ('registration_number', 'make', 'model')


class WebHandoverInline(admin.TabularInline):
    model = WebHandover
    extra = 0


@admin.register(WebBooking)
class WebBookingAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'car', 'starts_at', 'ends_at', 'status')
    list_filter = ('status', 'pickup_hub', 'dropoff_hub')
    search_fields = ('user__user__username', 'car__registration_number')
    inlines = [WebHandoverInline]


@admin.register(WebHandover)
class WebHandoverAdmin(admin.ModelAdmin):
    list_display = ('booking', 'handover_type', 'completed_by', 'completed_at')
    list_filter = ('handover_type',)
