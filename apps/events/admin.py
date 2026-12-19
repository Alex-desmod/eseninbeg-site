from import_export import resources
from import_export.admin import ExportMixin
from django import forms
from django.contrib import admin
from .models import Event, Distance, DistanceRecord, ScheduleItem, BibPickupInfo, VenueInfo, WaitlistEntry
from ..gallery.models import MediaItem
from ckeditor.widgets import CKEditorWidget


# Register your models here.

class EventAdminForm(forms.ModelForm):
    description = forms.CharField(widget=CKEditorWidget(), required=False)

    class Meta:
        model = Event
        fields = '__all__'

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('registration_mode') == 'internal':
            required = [
                ('payment_recipient', 'получатель платежа'),
                ('payment_recipient_phone', 'телефон получателя платежа'),
                ('payment_card_number', 'номер карты получателя'),
                ('payment_bank', 'название банка'),
            ]
            for field, label in required:
                if not cleaned_data.get(field):
                    self.add_error(field, f'Для внутренней регистрации укажите {label}')
        return cleaned_data


class BibPickupInfoAdminForm(forms.ModelForm):
    description = forms.CharField(widget=CKEditorWidget(), required=False)

    class Meta:
        model = BibPickupInfo
        fields = '__all__'


class VenueInfoAdminForm(forms.ModelForm):
    directions_text = forms.CharField(widget=CKEditorWidget(), required=False)
    parking_info = forms.CharField(widget=CKEditorWidget(), required=False)

    class Meta:
        model = VenueInfo
        fields = '__all__'


class DistanceInline(admin.TabularInline):
    model = Distance
    extra = 1
    fields = ['name', 'length_km', 'start_time', 'price', 'max_registrations',
              'bib_start_number', 'route_map_image', 'gpx_file']


class ScheduleItemInline(admin.TabularInline):
    model = ScheduleItem
    extra = 1


class BibPickupInfoInline(admin.StackedInline):
    model = BibPickupInfo
    form = BibPickupInfoAdminForm
    extra = 0
    max_num = 1


class VenueInfoInline(admin.StackedInline):
    model = VenueInfo
    form = VenueInfoAdminForm
    extra = 0
    max_num = 1


class MediaItemInline(admin.TabularInline):
    model = MediaItem
    extra = 1
    fields = ['media_type', 'image', 'video_embed_url', 'caption', 'order']


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    form = EventAdminForm
    list_display = ['home_order', 'title', 'date', 'location', 'status', 'waitlist_enabled', 'participants_by_heat']
    list_display_links = ['title']
    list_editable = ['home_order', 'waitlist_enabled', 'participants_by_heat']
    prepopulated_fields = {'slug': ('title',)}
    filter_horizontal = ['partners']
    inlines = [DistanceInline, ScheduleItemInline, BibPickupInfoInline, VenueInfoInline, MediaItemInline]


@admin.register(DistanceRecord)
class DistanceRecordAdmin(admin.ModelAdmin):
    list_display = ['distance', 'gender', 'athlete', 'result_time', 'date']
    list_filter = ['distance__event', 'gender']


class WaitlistEntryResource(resources.ModelResource):
    class Meta:
        model = WaitlistEntry


@admin.register(WaitlistEntry)
class WaitlistEntryAdmin(ExportMixin, admin.ModelAdmin):
    resource_class = WaitlistEntryResource
    list_display = ['full_name', 'phone', 'email', 'event', 'created_at']
    list_filter = ['event']
    readonly_fields = ['created_at']