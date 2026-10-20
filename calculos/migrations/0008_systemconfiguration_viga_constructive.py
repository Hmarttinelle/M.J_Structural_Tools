from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("calculos", "0007_systemconfiguration_pilar_constructive"),
    ]

    operations = [
        migrations.AddField(
            model_name="systemconfiguration",
            name="c_nom_viga_cm",
            field=models.FloatField(
                default=3.0,
                verbose_name="Recobrimento nominal da viga [cm]",
            ),
        ),
        migrations.AddField(
            model_name="systemconfiguration",
            name="phi_estribo_viga_mm",
            field=models.FloatField(
                default=8.0,
                verbose_name="Diâmetro do estribo da viga [mm]",
            ),
        ),
        migrations.AddField(
            model_name="systemconfiguration",
            name="dg_viga_mm",
            field=models.FloatField(
                default=20.0,
                verbose_name="Dimensão máxima do agregado da viga [mm]",
            ),
        ),
    ]
