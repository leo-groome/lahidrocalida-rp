from datetime import datetime
from decimal import Decimal

import pytest

from app.services.nomina_revision import calcular_balance_entradas, calcular_entrada


def entrada(hora, minuto):
    return calcular_entrada(datetime(2026, 12, 1, hora, minuto), datetime(2026, 12, 1, 16))


def test_empleado_d_y_compensacion_empleado_c():
    empleado_d = [entrada(15, 4), entrada(14, 51), entrada(14, 24)]
    resultado = calcular_balance_entradas(empleado_d, Decimal(945), Decimal(40), Decimal(40))
    assert resultado.extras_netas == Decimal("3.5")
    assert resultado.total == Decimal("1085.00")
    empleado_c = [entrada(16, 40), entrada(16, 56), entrada(17, 26), entrada(14, 27)]
    resultado = calcular_balance_entradas(empleado_c, Decimal(1260), Decimal(40), Decimal(40))
    assert resultado.retraso_residual == Decimal("1.5")
    assert resultado.total == Decimal("1200.00")


def test_empleado_b_compensa_retraso_sin_descontar_dos_veces():
    marcas = [
        entrada(15, 11),
        entrada(15, 32),
        entrada(15, 7),
        entrada(16, 21),
        entrada(14, 51),
        entrada(13, 54),
    ]
    resultado = calcular_balance_entradas(marcas, Decimal(2200), Decimal("39.38"), Decimal(80))
    assert (resultado.extras_brutas, resultado.retrasos, resultado.total) == (
        Decimal("5.5"),
        Decimal(".5"),
        Decimal("2600.00"),
    )


def test_empates_y_datos_pendientes():
    assert entrada(15, 15).redondeada.minute == 30
    pendiente = entrada(15, 45)
    assert pendiente.redondeada is None
    with pytest.raises(ValueError, match="pendientes"):
        calcular_balance_entradas([pendiente], Decimal(0), Decimal(40), Decimal(80))
