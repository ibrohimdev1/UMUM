from django.core.management.base import BaseCommand
from apps.accounts.models import User
from apps.categories.models import Category


class Command(BaseCommand):
    help = 'Seeds initial admin user and root categories for UMUM platform'

    def handle(self, *args, **options):
        self.stdout.write("Seeding initial data...")

        # 1. Admin Superuser
        admin_user, created = User.objects.get_or_create(
            phone='+998901234567',
            defaults={
                'full_name': 'Bosh Administrator',
                'is_staff': True,
                'is_superuser': True,
                'role': User.Role.ADMIN,
                'status': User.Status.ACTIVE,
                'seller_profile_completed': True,
                'city': 'Toshkent'
            }
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()
            self.stdout.write(self.style.SUCCESS("Superuser created: phone=+998901234567, pass=admin123"))

        # 2. Categories
        categories_data = [
            {'name': 'Avtomobillar', 'icon': 'fas fa-car', 'order': 1},
            {'name': 'Ko‘chmas mulk', 'icon': 'fas fa-home', 'order': 2},
            {'name': 'Elektronika', 'icon': 'fas fa-laptop', 'order': 3},
            {'name': 'Xizmatlar', 'icon': 'fas fa-tools', 'order': 4},
            {'name': 'Ish o‘rinlari', 'icon': 'fas fa-briefcase', 'order': 5},
            {'name': 'Moda va Kiyimlar', 'icon': 'fas fa-tshirt', 'order': 6},
        ]

        for c_data in categories_data:
            Category.objects.get_or_create(
                name=c_data['name'],
                defaults={'icon': c_data['icon'], 'order': c_data['order']}
            )

        self.stdout.write(self.style.SUCCESS("Initial categories and admin seeded successfully!"))
