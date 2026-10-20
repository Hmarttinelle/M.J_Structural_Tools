from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("calculos", "0006_systemconfiguration_sidebar_image"),
    ]

    operations = [
        migrations.AddField(
            model_name="systemconfiguration",
            name="c_nom_pilar_cm",
            field=models.FloatField(
                default=3.0,
                verbose_name="Recobrimento nominal do pilar [cm]",
            ),
        ),
        migrations.AddField(
            model_name="systemconfiguration",
            name="phi_estribo_pilar_mm",
            field=models.FloatField(
                default=8.0,
                verbose_name="Diâmetro do estribo do pilar [mm]",
            ),
        ),
        migrations.AddField(
            model_name="systemconfiguration",
            name="dg_pilar_mm",
            field=models.FloatField(
                default=20.0,
                verbose_name="Dimensão máxima do agregado [mm]",
            ),
        ),
    ]
