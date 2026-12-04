from django.core.management.base import BaseCommand

from devices.models import Device


DEVICES = [
    ('RTR-CHN-001', 'Chennai Core Router', 'Router', '10.10.1.1', 'Online', 'Chennai'),
    ('RTR-BLR-001', 'Bengaluru Edge Router', 'Router', '10.10.2.1', 'Online', 'Bengaluru'),
    ('RTR-HYD-001', 'Hyderabad Branch Router', 'Router', '10.10.3.1', 'Offline', 'Hyderabad'),
    ('RTR-CBE-001', 'Coimbatore WAN Router', 'Router', '10.10.4.1', 'Online', 'Coimbatore'),
    ('RTR-MUM-001', 'Mumbai Gateway Router', 'Router', '10.10.5.1', 'Online', 'Mumbai'),
    ('SWT-CHN-001', 'Chennai Distribution Switch', 'Switch', '10.10.1.21', 'Online', 'Chennai'),
    ('SWT-BLR-001', 'Bengaluru Access Switch', 'Switch', '10.10.2.21', 'Offline', 'Bengaluru'),
    ('SWT-HYD-001', 'Hyderabad Campus Switch', 'Switch', '10.10.3.21', 'Online', 'Hyderabad'),
    ('SWT-CBE-001', 'Coimbatore Floor Switch', 'Switch', '10.10.4.21', 'Online', 'Coimbatore'),
    ('SWT-MUM-001', 'Mumbai Data Center Switch', 'Switch', '10.10.5.21', 'Online', 'Mumbai'),
    ('SRV-CHN-001', 'Chennai Monitoring Server', 'Server', '10.10.1.101', 'Online', 'Chennai'),
    ('SRV-BLR-001', 'Bengaluru DNS Server', 'Server', '10.10.2.101', 'Offline', 'Bengaluru'),
    ('SRV-HYD-001', 'Hyderabad Application Server', 'Server', '10.10.3.101', 'Online', 'Hyderabad'),
    ('SRV-CBE-001', 'Coimbatore Backup Server', 'Server', '10.10.4.101', 'Offline', 'Coimbatore'),
    ('SRV-MUM-001', 'Mumbai Database Server', 'Server', '10.10.5.101', 'Online', 'Mumbai'),
]


class Command(BaseCommand):
    help = 'Add the 15 NetPulse sample devices without changing existing records.'

    def handle(self, *args, **options):
        created_count = 0
        existing_count = 0

        for device_id, name, device_type, ip, status, location in DEVICES:
            _, created = Device.objects.get_or_create(
                device_id=device_id,
                defaults={
                    'device_name': name,
                    'device_type': device_type,
                    'ip_address': ip,
                    'status': status,
                    'location': location,
                },
            )
            if created:
                created_count += 1
            else:
                existing_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Created: {created_count}; already existing: {existing_count}; '
                f'current total: {Device.objects.count()}'
            )
        )
