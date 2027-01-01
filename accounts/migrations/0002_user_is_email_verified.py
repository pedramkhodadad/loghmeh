from django.db import migrations, models


def mark_existing_users_verified(apps, schema_editor):
    """کاربرهای قبل از این قابلیت (seed، admin و ...) تأییدشده حساب می‌شوند."""
    User = apps.get_model("accounts", "User")
    User.objects.update(is_email_verified=True)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="is_email_verified",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(mark_existing_users_verified, migrations.RunPython.noop),
    ]