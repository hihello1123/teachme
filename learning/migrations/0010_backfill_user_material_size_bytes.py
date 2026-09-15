from django.db import migrations


def backfill_user_material_sizes(apps, schema_editor):
    UserMaterial = apps.get_model("learning", "UserMaterial")

    for material in UserMaterial.objects.filter(size_bytes=0).exclude(file=""):
        try:
            material.size_bytes = material.file.storage.size(material.file.name)
        except (FileNotFoundError, OSError):
            continue
        material.save(update_fields=["size_bytes"])


class Migration(migrations.Migration):
    dependencies = [
        ("learning", "0009_user_material_size_bytes"),
    ]

    operations = [
        migrations.RunPython(backfill_user_material_sizes, migrations.RunPython.noop),
    ]
