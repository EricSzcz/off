from django.db import migrations

EXPENSE_CATEGORIES = [
    ("Alimentação", "🍽️", "#FF5722"),
    ("Transporte", "🚗", "#2196F3"),
    ("Saúde", "🏥", "#4CAF50"),
    ("Educação", "📚", "#9C27B0"),
    ("Lazer", "🎮", "#FF9800"),
    ("Moradia", "🏠", "#795548"),
    ("Vestuário", "👗", "#E91E63"),
    ("Assinaturas", "📱", "#607D8B"),
    ("Outros", "📦", "#9E9E9E"),
]

INCOME_CATEGORIES = [
    ("Salário", "💼", "#4CAF50"),
    ("Freelance", "💻", "#2196F3"),
    ("Investimentos", "📈", "#FF9800"),
    ("Outros", "💰", "#9E9E9E"),
]


def seed_categories(apps, schema_editor):
    Category = apps.get_model("categories", "Category")
    for name, icon, color in EXPENSE_CATEGORIES:
        Category.objects.get_or_create(
            name=name,
            type="expense",
            is_system=True,
            defaults={"icon": icon, "color": color, "user": None},
        )
    for name, icon, color in INCOME_CATEGORIES:
        Category.objects.get_or_create(
            name=name,
            type="income",
            is_system=True,
            defaults={"icon": icon, "color": color, "user": None},
        )


def unseed_categories(apps, schema_editor):
    Category = apps.get_model("categories", "Category")
    Category.objects.filter(is_system=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("categories", "0002_initial_category"),
    ]

    operations = [
        migrations.RunPython(seed_categories, reverse_code=unseed_categories),
    ]
