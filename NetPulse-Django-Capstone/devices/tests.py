from io import StringIO

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .admin import DeviceAdmin
from .management.commands.seed_devices import DEVICES
from .models import Device


def make_device(**overrides):
    values = {
        'device_id': 'RTR-TST-001',
        'device_name': 'Test Core Router',
        'device_type': Device.DeviceType.ROUTER,
        'ip_address': '10.20.0.1',
        'location': 'Test City',
    }
    values.update(overrides)
    return Device.objects.create(**values)


class DeviceModelAdminTests(TestCase):
    def test_defaults_string_representation_and_unique_device_id(self):
        device = make_device()
        self.assertEqual(device.status, Device.Status.ONLINE)
        self.assertEqual(str(device), 'RTR-TST-001 - Test Core Router')
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_device(device_name='Duplicate ID')

    def test_device_is_registered_with_expected_admin_controls(self):
        self.assertIn(Device, admin.site._registry)
        model_admin = DeviceAdmin(Device, admin.site)
        self.assertEqual(
            model_admin.list_display,
            ('device_id', 'device_name', 'device_type', 'ip_address', 'status', 'location'),
        )
        self.assertEqual(model_admin.search_fields, ('device_id', 'device_name', 'ip_address'))
        self.assertEqual(model_admin.list_filter, ('device_type', 'status'))
        self.assertEqual(model_admin.ordering, ('device_id',))

    def test_authenticated_admin_add_search_and_filter(self):
        make_device()
        admin_user = get_user_model().objects.create_user(
            username='admin-test-user',
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(admin_user)

        add_url = reverse('admin:devices_device_add')
        self.assertEqual(self.client.get(add_url).status_code, 200)
        response = self.client.post(
            add_url,
            {
                'device_id': 'SWT-ADMIN-001',
                'device_name': 'Admin-created Switch',
                'device_type': Device.DeviceType.SWITCH,
                'ip_address': '10.20.0.4',
                'status': Device.Status.ONLINE,
                'location': 'Admin Lab',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Device.objects.filter(device_id='SWT-ADMIN-001').exists())

        changelist = reverse('admin:devices_device_changelist')
        search_response = self.client.get(changelist, {'q': 'RTR-TST-001'})
        self.assertEqual(
            list(search_response.context['cl'].result_list.values_list('device_id', flat=True)),
            ['RTR-TST-001'],
        )
        filter_response = self.client.get(changelist, {'device_type__exact': 'Switch'})
        self.assertEqual(
            list(filter_response.context['cl'].result_list.values_list('device_id', flat=True)),
            ['SWT-ADMIN-001'],
        )


class DashboardInventoryTests(TestCase):
    def test_empty_dashboard_has_zero_counts(self):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_devices'], 0)
        self.assertEqual(response.context['online_devices'], 0)
        self.assertEqual(response.context['offline_devices'], 0)
        self.assertEqual(response.context['location_count'], 0)

    def test_dashboard_counts_and_add_device_link(self):
        make_device()
        make_device(
            device_id='SRV-TST-001',
            device_name='Test Offline Server',
            device_type=Device.DeviceType.SERVER,
            ip_address='10.20.0.2',
            status=Device.Status.OFFLINE,
            location='Other City',
        )
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_devices'], 2)
        self.assertEqual(response.context['online_devices'], 1)
        self.assertEqual(response.context['offline_devices'], 1)
        self.assertEqual(response.context['location_count'], 2)
        self.assertContains(response, reverse('admin:devices_device_add'))

    def test_inventory_lists_and_searches_all_requested_fields(self):
        make_device()
        response = self.client.get(reverse('device_list'), {'q': 'Test City'})
        self.assertContains(response, 'RTR-TST-001')
        self.assertContains(response, 'Test Core Router')
        self.assertEqual(response.context['devices'].count(), 1)
        for search in ('10.20.0.1', 'RTR-TST', 'core'):
            with self.subTest(search=search):
                result = self.client.get(reverse('device_list'), {'q': search})
                self.assertEqual(result.context['devices'].count(), 1)

    def test_inventory_applies_type_and_status_filters_together(self):
        make_device()
        make_device(
            device_id='SWT-TST-001',
            device_name='Test Offline Switch',
            device_type=Device.DeviceType.SWITCH,
            ip_address='10.20.0.3',
            status=Device.Status.OFFLINE,
        )
        response = self.client.get(
            reverse('device_list'),
            {'device_type': Device.DeviceType.SWITCH, 'status': Device.Status.OFFLINE},
        )
        self.assertEqual(
            [device.device_id for device in response.context['devices']],
            ['SWT-TST-001'],
        )
        self.assertContains(response, 'value="Switch" selected')
        self.assertContains(response, 'value="Offline" selected')

    def test_empty_inventory_has_empty_state_and_ignores_invalid_filter(self):
        response = self.client.get(reverse('device_list'), {'device_type': 'unknown'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'No devices found')
        self.assertEqual(response.context['devices'].count(), 0)
        self.assertEqual(response.context['selected_type'], '')


class SeedDevicesTests(TestCase):
    def test_seed_creates_expected_records_and_second_run_is_idempotent(self):
        self.assertEqual(len(DEVICES), 15)
        self.assertEqual({row[2] for row in DEVICES}, {'Router', 'Switch', 'Server'})

        output = StringIO()
        call_command('seed_devices', stdout=output)
        self.assertIn('Created: 15; already existing: 0; current total: 15', output.getvalue())
        self.assertEqual(Device.objects.count(), 15)
        self.assertEqual(Device.objects.filter(status=Device.Status.ONLINE).count(), 11)
        self.assertEqual(Device.objects.filter(status=Device.Status.OFFLINE).count(), 4)
        self.assertEqual(Device.objects.values('location').distinct().count(), 5)
        self.assertEqual(Device.objects.filter(device_type=Device.DeviceType.ROUTER).count(), 5)
        self.assertEqual(Device.objects.filter(location='Chennai').count(), 3)
        self.assertEqual(Device.objects.filter(device_name__icontains='server').count(), 5)

        output = StringIO()
        call_command('seed_devices', stdout=output)
        self.assertIn('Created: 0; already existing: 15; current total: 15', output.getvalue())
        self.assertEqual(Device.objects.count(), 15)

    def test_seed_preserves_existing_learner_record(self):
        original = make_device(
            device_id=DEVICES[0][0],
            device_name='Learner-owned router',
            ip_address='10.99.0.1',
            location='Learner Lab',
        )
        call_command('seed_devices', stdout=StringIO())
        original.refresh_from_db()
        self.assertEqual(original.device_name, 'Learner-owned router')
        self.assertEqual(original.ip_address, '10.99.0.1')
        self.assertEqual(original.location, 'Learner Lab')
        self.assertEqual(Device.objects.count(), 15)
