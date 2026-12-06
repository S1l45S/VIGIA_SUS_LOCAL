from django.db import models


class ResultadoDeteccao(models.Model):
    """Resultado do detector para uma semana de uma série (agravo × município).

    Guarda o observado, a média móvel e o desvio padrão das semanas anteriores, o
    limite μ + 2σ e se a semana é anomalia (observado estritamente maior que o
    limite, RN02). Há no máximo um resultado por série e semana; reprocessar
    atualiza o registro e ``calculado_em``.
    """
    agravo_codigo = models.CharField(max_length=30)
    municipio_codigo = models.CharField(max_length=7)
    semana_inicio = models.DateField()
    quantidade_observada = models.PositiveIntegerField()
    media_movel = models.FloatField()
    desvio_padrao = models.FloatField()
    limite_superior = models.FloatField()
    anomalia = models.BooleanField(default=False)
    janela_semanas = models.PositiveSmallIntegerField(default=8)
    calculado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "resultados_deteccao"
        constraints = [
            models.UniqueConstraint(
                fields=("agravo_codigo", "municipio_codigo", "semana_inicio"),
                name="uq_deteccao_agravo_municipio_semana",
            )
        ]
        indexes = [
            models.Index(
                fields=("municipio_codigo", "semana_inicio"),
                name="idx_deteccao_mun_semana",
            )
        ]

    def __str__(self):
        return f"{self.agravo_codigo} - {self.municipio_codigo} - {self.semana_inicio}"
