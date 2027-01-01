"""Las lecturas de gastos exigen acceso operativo, también para nómina."""

import pytest

from app.main import app
from app.services.storage import LocalStorage, get_storage


@pytest.mark.parametrize("rol", ["mesero", "cocina"])
def test_lecturas_gastos_denegadas_sin_modulo(client, seed, rol):
    usuario = seed["usuario"]
    usuario.rol = rol
    usuario.puede_meseros = rol == "mesero"
    usuario.puede_cocina = rol == "cocina"
    for ruta in (
        "/gastos/",
        "/gastos/1",
        "/gastos/analiticas/resumen",
        "/gastos/proveedores",
        "/gastos/articulos",
    ):
        assert client.get(ruta).status_code == 403


@pytest.mark.parametrize("rol", ["compras", "cajero", "administrador"])
def test_lecturas_gastos_permitidas_a_operadores(client, seed, rol):
    usuario = seed["usuario"]
    usuario.rol = rol
    usuario.puede_caja = rol == "cajero"
    usuario.puede_compras = rol == "compras"
    assert client.get("/gastos/").status_code == 200
    assert client.get("/gastos/proveedores").status_code == 200


def test_acceso_caja_adicional_da_permiso(client, seed):
    seed["usuario"].puede_caja = True
    assert client.get("/gastos/").status_code == 200
    seed["usuario"].puede_caja = False
    assert client.get("/gastos/").status_code == 403


def test_revocar_puede_compras_revoca_nomina_aunque_el_rol_siga_siendo_compras(client, seed):
    """El rol 'compras' sin flag no debe colarse por el chequeo de nómina.

    Antes de VAL-289 el acceso a nómina se comparaba contra `current_user.rol`
    directamente; con flags independientes eso queda desactualizado en cuanto
    se revoca `puede_compras` sin cambiar el rol (p. ej. alguien que conserva
    el rol histórico 'compras' pero hoy solo opera caja).
    """
    usuario = seed["usuario"]
    usuario.rol = "compras"
    usuario.puede_compras = False
    usuario.puede_caja = True
    r = client.post(
        "/gastos/",
        json={
            "tipo_gasto": "nomina",
            "metodo_pago": "efectivo",
            "nomina_detalles": [{"usuario_id": usuario.id, "monto": 1}],
        },
    )
    assert r.status_code == 403


def test_caja_no_lee_ni_modifica_nomina(client, db_session, seed, tmp_path):
    from app.models import Gasto

    sucursal = seed["sucursal"].id
    nomina = Gasto(
        tipo_gasto="nomina", metodo_pago="efectivo", subtotal=500, total=500, sucursal_id=sucursal
    )
    compra = Gasto(
        tipo_gasto="directo", metodo_pago="efectivo", subtotal=100, total=100, sucursal_id=sucursal
    )
    db_session.add_all([nomina, compra])
    db_session.commit()
    usuario = seed["usuario"]
    usuario.puede_caja = True
    listado = client.get("/gastos/").json()
    assert [g["id"] for g in listado["items"]] == [compra.id]
    assert client.get(f"/gastos/{nomina.id}").status_code == 404
    assert client.get(f"/gastos/{nomina.id}/adjuntos").status_code == 404
    app.dependency_overrides[get_storage] = lambda: LocalStorage(str(tmp_path))
    try:
        assert client.get(f"/gastos/{nomina.id}/adjuntos/1/archivo").status_code == 404
    finally:
        app.dependency_overrides.pop(get_storage, None)
    assert client.delete(f"/gastos/{nomina.id}").status_code == 404
    assert (
        client.put(
            f"/gastos/{nomina.id}",
            json={"tipo_gasto": "directo", "metodo_pago": "efectivo", "total_manual": 1},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/gastos/",
            json={
                "tipo_gasto": "nomina",
                "metodo_pago": "efectivo",
                "nomina_detalles": [{"usuario_id": usuario.id, "monto": 1}],
            },
        ).status_code
        == 403
    )
    resumen = client.get("/gastos/analiticas/resumen").json()
    assert resumen["total_gastado"] == 100
    usuario.rol = "compras"
    usuario.puede_compras = True
    assert client.get(f"/gastos/{nomina.id}").status_code == 200
    assert client.get("/gastos/analiticas/resumen").json()["total_gastado"] == 600
