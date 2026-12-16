from django.db import migrations, models


def send_existing_public_to_moderation(apps, schema_editor):
    Pattern = apps.get_model('patterns', 'Pattern')

    Pattern.objects.using(
        schema_editor.connection.alias
    ).filter(
        is_public=True
    ).update(
        moderation_status='pending'
    )


class Migration(migrations.Migration):

    dependencies = [
        (
            'patterns',
            '0010_remove_profile_pending_email_confirmation_and_more'
        ),
    ]

    operations = [
        migrations.AddField(
            model_name='pattern',
            name='moderation_status',
            field=models.CharField(
                'Статус модерации',
                max_length=10,
                choices=[
                    ('draft', 'Черновик'),
                    ('pending', 'На модерации'),
                    ('approved', 'Опубликована'),
                    ('rejected', 'Отклонена'),
                ],
                default='draft',
                db_index=True,
            ),
        ),

        migrations.AddField(
            model_name='pattern',
            name='moderation_reason',
            field=models.CharField(
                'Причина отклонения',
                max_length=500,
                blank=True,
                default='',
            ),
        ),

        migrations.AddField(
            model_name='pattern',
            name='moderation_revision',
            field=models.PositiveIntegerField(
                default=0,
                editable=False
            ),
        ),

        migrations.RunPython(
            send_existing_public_to_moderation,
            reverse_code=migrations.RunPython.noop,
        ),
    ]