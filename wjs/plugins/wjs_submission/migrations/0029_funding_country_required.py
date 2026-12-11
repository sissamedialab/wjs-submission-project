from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("wjs_submission", "0028_unaccent_extension"),
    ]

    operations = [
        migrations.AlterField(
            model_name="revisionsubmissionarticlefunding",
            name="country",
            field=models.CharField(max_length=128),
        ),
        migrations.AlterField(
            model_name="revisionsubmissionarticlefunding",
            name="funding_statement",
            field=models.TextField(
                blank=True,
                default="",
                help_text="Additional information regarding this funding entry",
            ),
        ),
        migrations.AlterField(
            model_name="submissionarticlefunding",
            name="country",
            field=models.CharField(max_length=128),
        ),
    ]
