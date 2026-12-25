from datetime import date

from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import F, Window
from django.db.models.functions import Coalesce, RowNumber
from django.shortcuts import render, get_object_or_404
from django.views.generic import DetailView
from apps.results.models import ResultEntry
from .models import Event, Distance, DistanceRecord, WaitlistEntry
from .forms import WaitlistForm

PARTICIPANTS_PER_PAGE = 25
TOP_RESULTS_LIMIT = 10


def russian_sort_key(value):
    """Alphabetical sort key for Russian text: ё is normalized to е
    (SQLite/Unicode code point order would place it after я or before а
    depending on case), and the text is lowercased so mixed-case names
    compare uniformly."""
    return (value or '').lower().replace('ё', 'е')


def _group_by_heat(registrations):
    """Distances -> heats -> athletes with an assigned heat number.

    Keeps the alphabetical order of `registrations` inside every heat and
    skips athletes without a heat number.
    """
    by_distance = {}
    for registration in registrations:
        if registration.heat is None:
            continue
        heats = by_distance.setdefault(registration.distance_id, {
            'distance': registration.distance,
            'heats': {},
        })['heats']
        heats.setdefault(registration.heat, []).append(registration)

    return [
        {
            'distance': data['distance'],
            'heats': [
                {'number': number, 'athletes': athletes}
                for number, athletes in sorted(data['heats'].items())
            ],
        }
        for _, data in sorted(by_distance.items())
    ]


def get_participants_context(event, request):
    """Paid registrations of the event.

    Normally paginated 25 per page and grouped by distance. When
    `event.participants_by_heat` is set, the whole alphabet list is grouped
    by heat inside each distance instead (no pagination).
    """
    # Sorted in Python: SQLite cannot sort Russian text alphabetically
    # (its LOWER() is ASCII-only and it compares by byte/code point).
    registrations = list(
        event.registrations
        .filter(status='paid')
        .select_related('distance')
    )
    registrations.sort(key=lambda r: (
        r.distance_id,
        russian_sort_key(r.surname),
        russian_sort_key(r.name),
        r.birth_date or date.min,
        r.pk,
    ))

    if event.participants_by_heat:
        heat_groups = _group_by_heat(registrations)
        return {
            'participants_by_heat': True,
            'participant_heat_groups': heat_groups,
            'has_participants': bool(heat_groups),
        }

    paginator = Paginator(registrations, PARTICIPANTS_PER_PAGE)
    page = paginator.get_page(request.GET.get('participants_page'))

    groups = []
    for registration in page.object_list:
        if not groups or groups[-1]['distance'] != registration.distance:
            groups.append({'distance': registration.distance, 'athletes': []})
        groups[-1]['athletes'].append(registration)

    return {
        'participants_by_heat': False,
        'participants_page': page,
        'participant_groups': groups,
        'has_participants': page.paginator.count > 0,
    }


def participants_list(request, slug):
    event = get_object_or_404(Event, slug=slug)
    context = get_participants_context(event, request)
    context['event'] = event
    return render(request, 'events/partials/participants_list.html', context)


def get_top_results(event):
    """Top 10 result times per distance and gender across all event dates."""
    ranked_results = (
        ResultEntry.objects.filter(distance__event=event, status='')
        .exclude(chip_time__isnull=True, gun_time__isnull=True)
        .annotate(
            result_time=Coalesce('chip_time', 'gun_time'),
            rank=Window(
                expression=RowNumber(),
                partition_by=[F('distance_id'), F('gender')],
                order_by=[
                    F('result_time').asc(),
                    F('date').asc(),
                    F('surname').asc(),
                    F('name').asc(),
                    F('pk').asc(),
                ],
            ),
        )
        .filter(rank__lte=TOP_RESULTS_LIMIT)
        .order_by('distance_id', 'gender', 'rank')
    )

    grouped = {}
    for entry in ranked_results:
        distance_group = grouped.setdefault(
            entry.distance_id, {'female': [], 'male': []}
        )
        if entry.gender in distance_group:
            distance_group[entry.gender].append(entry)

    if not grouped:
        return []

    distances = Distance.objects.filter(event=event).order_by('pk')
    return [
        {
            'distance': distance,
            'female': grouped.get(distance.pk, {}).get('female', []),
            'male': grouped.get(distance.pk, {}).get('male', []),
        }
        for distance in distances
    ]


# Create your views here.
class EventDetailView(DetailView):
    model = Event
    template_name = 'events/event_detail.html'
    context_object_name = 'event'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['records'] = DistanceRecord.objects.filter(
            distance__event=self.object
        ).select_related('distance').order_by('distance_id', 'gender')
        context['result_years'] = list(
            ResultEntry.objects.filter(distance__event=self.object)
            .values_list('date__year', flat=True)
            .distinct()
            .order_by('-date__year')
        )
        context['top_results'] = get_top_results(self.object)
        context.update(get_participants_context(self.object, self.request))
        return context


def waitlist_form(request, slug):
    event = get_object_or_404(Event, slug=slug, waitlist_enabled=True)

    if request.method == 'POST':
        form = WaitlistForm(request.POST, event=event)
        if form.is_valid():
            if event.waitlist_entries.count() >= WaitlistEntry.MAX_ENTRIES_PER_EVENT:
                return render(request, 'events/partials/waitlist_full.html', {'event': event})

            entry = form.save(commit=False)
            entry.event = event
            try:
                entry.save()
            except IntegrityError:
                form.add_error('email', 'С этим email уже есть запись в лист ожидания на это событие')
                return render(request, 'events/partials/waitlist_form.html', {'form': form, 'event': event})

            return render(request, 'events/partials/waitlist_success.html', {'event': event})
        return render(request, 'events/partials/waitlist_form.html', {'form': form, 'event': event})

    if event.waitlist_entries.count() >= WaitlistEntry.MAX_ENTRIES_PER_EVENT:
        return render(request, 'events/partials/waitlist_full.html', {'event': event})

    form = WaitlistForm(event=event)
    return render(request, 'events/partials/waitlist_form.html', {'form': form, 'event': event})
