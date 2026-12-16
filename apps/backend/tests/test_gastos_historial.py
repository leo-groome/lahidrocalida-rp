"""Historial y analítica de compras (SA PR4): total del filtro calculado en servidor,
filtro por categoría sin inflar la suma, analítica por proveedor/artículo y alerta
de días sin compras."""

from datetime import datetime, timedelta

from app.models import Articulo, CategoriaArticulo, Gasto, GastoDetalle, Proveedor, Sucursal
from app.utils.timezone import MEXICO_TZ, jornada_actual

DIA = "2026-10-16"
SIGUIENTE = "2026-10-17"


def _mx(dia: str, hora: int, minuto: int = 0) -> datetime:
    y, m, d = map(int, dia.split("-"))
    return datetime(y, m, d, hora, minuto, tzinfo=MEXICO_TZ)


def _gasto(db, seed, ts, total, tipo="directo", proveedor=None, lineas=()):
    g = Gasto(
        proveedor_id=proveedor.id if proveedor else None,
        tipo_gasto=tipo,
        metodo_pago="efectivo",
        subtotal=total,
        total=total,
        fecha_gasto=ts,
        sucursal_id=seed["sucursal"].id,
    )
    db.add(g)
    db.flush()
    for articulo, cantidad, precio in lineas:
        db.add(
            GastoDetalle(
                gasto_id=g.id,
                articulo_id=articulo.id,
                cantidad=cantidad,
                precio_unitario=precio,
                subtotal_linea=cantidad * precio,
            )
        )
    db.commit()
    return g


def _catalogo(db):
    cat = CategoriaArticulo(nombre="lacteos")
    otra = CategoriaArticulo(nombre="carnes")
    db.add_all([cat, otra])
    db.flush()
    leche = Articulo(nombre="Leche", unidad="lt", categoria_id=cat.id, costo_estandar=20)
    crema = Articulo(nombre="Crema", unidad="lt", categoria_id=cat.id, costo_estandar=30)
    res = Articulo(nombre="Res", unidad="kg", categoria_id=otra.id, costo_estandar=150)
    db.add_all([leche, crema, res])
    db.commit()
    return cat, leche, crema, res


def test_historial_precios_respeta_sucursal_antes_del_limite(como_rol, seed, db_session):
    _, leche, _, _ = _catalogo(db_session)
    otra = Sucursal(nombre="Norte")
    db_session.add(otra)
    db_session.flush()
    local = Proveedor(nombre="Local", sucursal_id=seed["sucursal"].id)
    externa = Proveedor(nombre="Externa", sucursal_id=otra.id)
    db_session.add_all([local, externa])
    db_session.commit()
    _gasto(db_session, seed, _mx(DIA, 9), 20, proveedor=local, lineas=[(leche, 1, 20)])
    _gasto(
        db_session, {"sucursal": otra}, _mx(DIA, 10), 30, proveedor=externa, lineas=[(leche, 1, 30)]
    )
    url = f"/gastos/analiticas/historial-precios/{leche.id}?limit=1"
    for rol in ("compras", "cajero"):
        response = como_rol(rol).get(url)
        assert response.status_code == 200
        assert [item["proveedor_nombre"] for item in response.json()["historial"]] == ["Local"]
    response = como_rol("administrador").get(url)
    assert [item["proveedor_nombre"] for item in response.json()["historial"]] == ["Externa"]
    assert como_rol("cocina").get(url).status_code == 403


def test_sugerencias_priorizan_cobertura_frecuencia_y_aislan_sucursal(como_rol, seed, db_session):
    _, leche, crema, _ = _catalogo(db_session)
    sucursal = seed["sucursal"]
    otra = Sucursal(nombre="Otra")
    db_session.add(otra)
    db_session.flush()
    frecuente = Proveedor(nombre="Frecuente", sucursal_id=sucursal.id)
    completo = Proveedor(nombre="Completo", sucursal_id=sucursal.id)
    externo = Proveedor(nombre="Externo", sucursal_id=otra.id)
    db_session.add_all([frecuente, completo, externo])
    db_session.commit()
    for hora in (9, 10, 11):
        _gasto(db_session, seed, _mx(DIA, hora), 20, proveedor=frecuente, lineas=[(leche, 1, 20)])
    _gasto(
        db_session,
        seed,
        _mx(DIA, 12),
        50,
        proveedor=completo,
        lineas=[(leche, 1, 20), (crema, 1, 30)],
    )
    _gasto(
        db_session, {"sucursal": otra}, _mx(DIA, 13), 20, proveedor=externo, lineas=[(leche, 1, 20)]
    )
    client = como_rol("compras")
    uno = client.get("/gastos/proveedores/sugerencias", params=[("articulo_id", leche.id)])
    assert uno.status_code == 200
    assert [p["nombre"] for p in uno.json()] == ["Frecuente", "Completo"]
    varios = client.get(
        "/gastos/proveedores/sugerencias",
        params=[("articulo_id", leche.id), ("articulo_id", crema.id)],
    )
    assert [p["nombre"] for p in varios.json()] == ["Completo", "Frecuente"]
    assert (
        client.get("/gastos/proveedores/sugerencias", params={"articulo_id": -1}).status_code == 400
    )
    assert (
        como_rol("mesero")
        .get("/gastos/proveedores/sugerencias", params={"articulo_id": leche.id})
        .status_code
        == 403
    )


def test_suma_total_es_numero_y_cubre_todo_el_filtro(como_rol, seed, db_session):
    for i in range(3):
        _gasto(db_session, seed, _mx(DIA, 10 + i), 100)

    r = como_rol("administrador").get(
        f"/gastos/?fecha_inicio={DIA}&fecha_fin={DIA}&page=1&page_size=2"
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["items"]) == 2  # paginado
    assert body["total"] == 3
    assert body["suma_total"] == 300  # todo el filtro, no solo la página


def test_suma_total_con_categoria_no_se_infla_por_lineas(como_rol, seed, db_session):
    cat, leche, crema, res = _catalogo(db_session)
    # 1 gasto de $100 con DOS líneas de lacteos: el join las duplica, la suma no.
    _gasto(db_session, seed, _mx(DIA, 11), 100, lineas=[(leche, 2, 20), (crema, 2, 30)])
    _gasto(db_session, seed, _mx(DIA, 12), 500, lineas=[(res, 1, 500)])

    r = como_rol("administrador").get(f"/gastos/?categoria_id={cat.id}")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 1
    assert body["suma_total"] == 100


def test_filtro_por_jornada_incluye_madrugada(como_rol, seed, db_session):
    _gasto(db_session, seed, _mx(DIA, 23, 50), 40)
    _gasto(db_session, seed, _mx(SIGUIENTE, 0, 20), 60)  # misma jornada del 16
    _gasto(db_session, seed, _mx(SIGUIENTE, 15, 0), 999)  # jornada del 17

    r = como_rol("administrador").get(f"/gastos/?fecha_inicio={DIA}&fecha_fin={DIA}")
    assert r.json()["suma_total"] == 100


def test_fecha_invalida_da_400(como_rol):
    r = como_rol("administrador").get("/gastos/?fecha_inicio=no-es-fecha")
    assert r.status_code == 400


def test_analitica_por_proveedor_y_articulo(como_rol, seed, db_session):
    cat, leche, crema, res = _catalogo(db_session)
    prov = Proveedor(nombre="Lala", sucursal_id=seed["sucursal"].id)
    db_session.add(prov)
    db_session.commit()
    _gasto(db_session, seed, _mx(DIA, 11), 100, proveedor=prov, lineas=[(leche, 5, 20)])
    _gasto(db_session, seed, _mx(DIA, 12), 60, proveedor=prov, lineas=[(leche, 3, 20)])
    _gasto(db_session, seed, _mx(DIA, 13), 900, tipo="nomina")

    r = como_rol("administrador").get(
        f"/gastos/analiticas/resumen?fecha_inicio={DIA}&fecha_fin={DIA}"
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["por_proveedor"] == [
        {"id": prov.id, "nombre": "Lala", "total": 160.0, "compras": 2}
    ]  # nómina no tiene proveedor
    assert len(body["por_articulo"]) == 1
    art = body["por_articulo"][0]
    assert (art["nombre"], art["cantidad"], art["total"], art["categoria"]) == (
        "Leche",
        8.0,
        160.0,
        "lacteos",
    )


def test_dias_sin_compras_ignora_nomina(como_rol, seed, db_session):
    hoy = jornada_actual()
    hace3 = datetime.combine(hoy - timedelta(days=3), datetime.min.time(), MEXICO_TZ).replace(
        hour=12
    )
    _gasto(db_session, seed, hace3, 50)
    _gasto(db_session, seed, datetime.now(MEXICO_TZ), 800, tipo="nomina")  # no cuenta

    r = como_rol("administrador").get(f"/admin/analytics?fecha_inicio={hoy}&fecha_fin={hoy}")
    assert r.status_code == 200, r.text
    assert r.json()["resumen"]["dias_sin_compras"] == 3


def test_dias_sin_compras_none_si_nunca_hubo(como_rol):
    hoy = jornada_actual()
    r = como_rol("administrador").get(f"/admin/analytics?fecha_inicio={hoy}&fecha_fin={hoy}")
    assert r.json()["resumen"]["dias_sin_compras"] is None


def test_analitica_exige_autenticacion_de_rol_admin_para_dashboard(como_rol):
    hoy = jornada_actual()
    r = como_rol("mesero").get(f"/admin/analytics?fecha_inicio={hoy}&fecha_fin={hoy}")
    assert r.status_code == 403
