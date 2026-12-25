from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.results.models import ResultEntry

from .models import Distance, Event
from .views import TOP_RESULTS_LIMIT, get_top_results


class TopResultsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.event = Event.objects.create(
            title='Весенний забег',
            slug='spring',
            location='Москва',
            cover_image='events/covers/spring.jpg',
        )
        cls.five_km = Distance.objects.create(
            event=cls.event,
            name='5 км',
            length_km=Decimal('5.00'),
        )
        cls.ten_km = Distance.objects.create(
            event=cls.event,
            name='10 км',
            length_km=Decimal('10.00'),
        )
        cls.other_event = Event.objects.create(
            title='Другое событие',
            slug='other',
            location='Москва',
            cover_image='events/covers/other.jpg',
        )
        cls.other_distance = Distance.objects.create(
            event=cls.other_event,
            name='5 км',
            length_km=Decimal('5.00'),
        )

    def create_result(self, distance, *, gender='male', chip_time=None,
                      gun_time=None, result_date=date(2026, 5, 1),
                      surname='Иванов', name='Иван', status='', **kwargs):
        return ResultEntry.objects.create(
            distance=distance,
            date=result_date,
            gender=gender,
            surname=surname,
            name=name,
            bib_number=kwargs.pop('bib_number', 1),
            chip_time=chip_time,
            gun_time=gun_time,
            status=status,
            **kwargs,
        )

    def test_returns_fastest_ten_per_gender_and_distance_ever(self):
        for index in range(12):
            self.create_result(
                self.five_km,
                gender='male',
                chip_time=timedelta(minutes=20 - index),
                result_date=date(2024 + index % 3, 5, 1),
                surname=f'Мужчина{index}',
                bib_number=index + 1,
            )
        for index in range(11):
            self.create_result(
                self.five_km,
                gender='female',
                chip_time=timedelta(minutes=25 - index),
                result_date=date(2024 + index % 3, 5, 1),
                surname=f'Женщина{index}',
                bib_number=index + 101,
            )
        # A faster result on another distance and event must not interfere.
        self.create_result(
            self.ten_km,
            chip_time=timedelta(minutes=1),
            surname='ДругаяДистанция',
        )
        self.create_result(
            self.other_distance,
            chip_time=timedelta(minutes=1),
            surname='ДругоеСобытие',
        )

        groups = get_top_results(self.event)

        self.assertEqual(
            [group['distance'] for group in groups],
            [self.five_km, self.ten_km],
        )
        self.assertEqual(len(groups[0]['male']), TOP_RESULTS_LIMIT)
        self.assertEqual(len(groups[0]['female']), TOP_RESULTS_LIMIT)
        self.assertEqual(
            [entry.result_time for entry in groups[0]['male']],
            [timedelta(minutes=minutes) for minutes in range(9, 19)],
        )
        self.assertEqual(groups[0]['male'][0].surname, 'Мужчина11')
        self.assertEqual(groups[0]['female'][0].surname, 'Женщина10')
        self.assertEqual(
            [entry.surname for entry in groups[1]['male']],
            ['ДругаяДистанция'],
        )
        self.assertEqual(groups[1]['female'], [])

    def test_skips_invalid_results_and_falls_back_to_gun_time(self):
        self.create_result(
            self.five_km,
            chip_time=timedelta(minutes=1),
            status='DNF',
            surname='DNF',
        )
        self.create_result(
            self.five_km,
            chip_time=timedelta(minutes=2),
            status='DSQ',
            surname='DSQ',
        )
        self.create_result(
            self.five_km,
            chip_time=timedelta(minutes=3),
            status='DNS',
            surname='DNS',
        )
        self.create_result(self.five_km, surname='Без времени')
        self.create_result(
            self.five_km,
            gun_time=timedelta(minutes=30),
            surname='ТолькоGun',
        )
        self.create_result(
            self.five_km,
            chip_time=timedelta(minutes=25),
            gun_time=timedelta(minutes=40),
            surname='ChipИGun',
        )

        male = get_top_results(self.event)[0]['male']

        self.assertEqual([entry.surname for entry in male], ['ChipИGun', 'ТолькоGun'])
        self.assertEqual(
            [entry.result_time for entry in male],
            [timedelta(minutes=25), timedelta(minutes=30)],
        )

    def test_event_detail_renders_top_results_with_distance_tabs(self):
        self.create_result(
            self.five_km,
            gender='female',
            chip_time=timedelta(minutes=25),
            surname='Петрова',
            name='Анна',
            city='Тверь',
        )
        self.create_result(
            self.five_km,
            gender='male',
            chip_time=timedelta(minutes=20),
            surname='Иванов',
            name='Иван',
        )
        self.create_result(
            self.ten_km,
            gender='male',
            chip_time=timedelta(minutes=45),
            surname='Сидоров',
            name='Пётр',
        )
        empty_distance = Distance.objects.create(
            event=self.event,
            name='3 км',
            length_km=Decimal('3.00'),
        )

        response = self.client.get(
            reverse('events:detail', kwargs={'slug': self.event.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Топ-10')
        self.assertContains(response, 'data-top-results-tab')
        self.assertContains(response, 'top-results-panel-1')
        self.assertContains(response, 'top-results-panel-2')
        self.assertContains(response, f'top-results-panel-{empty_distance.pk}')
        self.assertContains(response, 'grid-cols-1 md:grid-cols-2')
        self.assertContains(response, 'Женщины')
        self.assertContains(response, 'Мужчины')
        self.assertContains(response, 'Нет результатов')
        self.assertContains(response, 'Петрова Анна')
        self.assertContains(response, '0:20:00')
        self.assertContains(response, '0:25:00')
        self.assertContains(response, '0:45:00')
        self.assertContains(response, 'top-results-tabs.js')

    def test_event_detail_hides_top_results_without_results(self):
        response = self.client.get(
            reverse('events:detail', kwargs={'slug': self.event.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Топ-10')
        self.assertNotContains(response, 'top-results-tabs.js')
