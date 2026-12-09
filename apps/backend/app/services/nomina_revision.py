"""Reglas preliminares de revisión; no modifican pagos ni checadas."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class EntradaCalculada:
    real: datetime
    redondeada: datetime | None
    extras: Decimal | None
    retraso: Decimal | None


def calcular_entrada(real: datetime, prevista: datetime) -> EntradaCalculada:
    """Compara entradas; el empate xx:45 queda pendiente de definición."""
    if (real.utcoffset() is None) != (prevista.utcoffset() is None):
        raise ValueError("Las fechas deben usar zonas horarias compatibles")
    inicio = real.replace(minute=0, second=0, microsecond=0)
    transcurrido = real - inicio
    if transcurrido == timedelta(minutes=45):
        return EntradaCalculada(real, None, None, None)
    if transcurrido < timedelta(minutes=15):
        redondeada = inicio
    elif transcurrido < timedelta(minutes=45):
        redondeada = inicio + timedelta(minutes=30)
    else:
        redondeada = inicio + timedelta(hours=1)
    diferencia = redondeada - prevista
    segundos = Decimal(diferencia.days * 86400 + diferencia.seconds) + Decimal(
        diferencia.microseconds
    ) / Decimal(1000000)
    horas = segundos / Decimal(3600)
    return EntradaCalculada(real, redondeada, max(-horas, Decimal(0)), max(horas, Decimal(0)))


@dataclass(frozen=True)
class BalanceEntradas:
    extras_brutas: Decimal
    retrasos: Decimal
    extras_netas: Decimal
    retraso_residual: Decimal
    importe_extras: Decimal
    descuento: Decimal
    total: Decimal


def calcular_balance_entradas(
    entradas: list[EntradaCalculada], base: Decimal, tarifa_normal: Decimal, tarifa_extra: Decimal
) -> BalanceEntradas:
    """Compensa retrasos contra extras; rechaza datos sin resolver."""
    if any(valor < 0 for valor in (base, tarifa_normal, tarifa_extra)):
        raise ValueError("La base y las tarifas no pueden ser negativas")
    if any(e.extras is None or e.retraso is None for e in entradas):
        raise ValueError("Hay entradas pendientes de revisión")
    extras = sum((e.extras for e in entradas if e.extras is not None), Decimal(0))
    retrasos = sum((e.retraso for e in entradas if e.retraso is not None), Decimal(0))
    netas = max(extras - retrasos, Decimal(0))
    residual = max(retrasos - extras, Decimal(0))
    centavos = Decimal("0.01")
    importe = (netas * tarifa_extra).quantize(centavos, rounding=ROUND_HALF_UP)
    descuento = (residual * tarifa_normal).quantize(centavos, rounding=ROUND_HALF_UP)
    total = max(Decimal(0), (base + importe - descuento).quantize(centavos, rounding=ROUND_HALF_UP))
    return BalanceEntradas(extras, retrasos, netas, residual, importe, descuento, total)
