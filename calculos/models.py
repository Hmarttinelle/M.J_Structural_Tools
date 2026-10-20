"""Modelos persistentes da aplicação e campos legados de compatibilidade."""
from django.db import models

class HistoricoCalculo(models.Model):
    ELEMENTO_CHOICES = [
        ('Viga', 'Viga'),
        ('Pilar', 'Pilar'),
    ]

    elemento = models.CharField(max_length=10, choices=ELEMENTO_CHOICES)
    timestamp = models.DateTimeField(auto_now_add=True)
    input_data = models.JSONField()
    resultado_final = models.JSONField()

    def __str__(self):
        return f"{self.elemento} - {self.timestamp.strftime('%d/%m/%Y %H:%M')}"

class SystemConfiguration(models.Model):
    THEME_CHOICES = [
        ('light', 'Claro'),
        ('dark', 'Escuro'),
    ]
    background_image = models.ImageField(upload_to='backgrounds/', null=True, blank=True, verbose_name="Imagem de Fundo")
    sidebar_image = models.ImageField(upload_to='sidebar/', null=True, blank=True, verbose_name="Imagem da Barra Lateral")

    theme_mode = models.CharField(
        max_length=10,
        choices=THEME_CHOICES,
        default='light',
        verbose_name="Tema da Aplicação"
    )

    primary_color = models.CharField(
        max_length=7,
        default='#0d6efd',
        verbose_name="Cor Principal"
    )

    c_nom_pilar_cm = models.FloatField(
        default=3.0,
        verbose_name="Recobrimento nominal do pilar [cm]",
    )
    phi_estribo_pilar_mm = models.FloatField(
        default=8.0,
        verbose_name="Diâmetro do estribo do pilar [mm]",
    )
    dg_pilar_mm = models.FloatField(
        default=20.0,
        verbose_name="Dimensão máxima do agregado [mm]",
    )

    c_nom_viga_cm = models.FloatField(
        default=3.0,
        verbose_name="Recobrimento nominal da viga [cm]",
    )
    phi_estribo_viga_mm = models.FloatField(
        default=8.0,
        verbose_name="Diâmetro do estribo da viga [mm]",
    )
    dg_viga_mm = models.FloatField(
        default=20.0,
        verbose_name="Dimensão máxima do agregado da viga [mm]",
    )

    def __str__(self):
        return "Configuração do Sistema"

    class Meta:
        # Designação utilizada na interface de administração.
        verbose_name_plural = "Configuração do Sistema"