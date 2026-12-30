"""PUT /pedidos/{id}: la máquina de estados real (S2 2.4) valida origen y
destino, no solo destino."""


def _crear_pedido_pendiente(db_session, seed):
    from app.models import Pedido

    pedido = Pedido(
        numero_display="900",
        total=100,
        estado="pendiente",
        tipo_orden="aqui",
        sucursal_id=seed["sucursal"].id,
        usuario_id=seed["usuario"].id,
    )
    db_session.add(pedido)
    db_session.commit()
    db_session.refresh(pedido)
    return pedido


def _con_turno_abierto(db_session, seed, pedido):
    """La excepción sin PIN para registrar propina exige que el pedido
    pertenezca al turno ABIERTO de su sucursal (hallazgo de auditoría
    VAL-303) — los tests que la ejercitan necesitan un turno real."""
    from app.models import Turno

    turno = Turno(
        sucursal_id=seed["sucursal"].id,
        usuario_id=seed["usuario"].id,
        estado="abierto",
        total_inicial=0,
    )
    db_session.add(turno)
    db_session.commit()
    pedido.turno_id = turno.id
    db_session.commit()
    return pedido


def test_cocina_pasa_pendiente_a_preparando(como_rol, seed, db_session):
    pedido = _crear_pedido_pendiente(db_session, seed)
    r = como_rol("cocina").put(f"/pedidos/{pedido.id}", json={"estado": "preparando"})
    assert r.status_code == 200
    assert r.json()["estado"] == "preparando"


def test_mesero_no_puede_mandar_a_preparando(como_rol, seed, db_session):
    pedido = _crear_pedido_pendiente(db_session, seed)
    r = como_rol("mesero").put(f"/pedidos/{pedido.id}", json={"estado": "preparando"})
    assert r.status_code == 403


def test_mesero_con_acceso_adicional_a_cocina_si_puede(como_rol, seed, db_session):
    """VAL-289: puede_cocina=True otorga el mismo paso que el rol 'cocina',
    sin que el usuario deje de ser mesero."""
    pedido = _crear_pedido_pendiente(db_session, seed)
    r = como_rol("mesero", puede_cocina=True).put(
        f"/pedidos/{pedido.id}", json={"estado": "preparando"}
    )
    assert r.status_code == 200
    assert r.json()["estado"] == "preparando"


def test_pedido_pagado_no_admite_ninguna_transicion(como_rol, seed, db_session):
    """El bug que cierra 2.4: antes nada impedía reabrir un pedido ya pagado."""
    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "pagado"
    db_session.commit()

    r = como_rol("administrador").put(f"/pedidos/{pedido.id}", json={"estado": "pendiente"})
    assert r.status_code == 403


def test_estado_invalido_devuelve_400(como_rol, seed, db_session):
    pedido = _crear_pedido_pendiente(db_session, seed)
    r = como_rol("administrador").put(f"/pedidos/{pedido.id}", json={"estado": "no-existe"})
    assert r.status_code == 400


def test_administrador_con_pin_puede_editar_propina_de_pedido_pagado(
    como_rol, seed, db_session, admin_pin
):
    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "pagado"
    pedido.propina_tarjeta = 0
    db_session.commit()

    r = como_rol("administrador").put(
        f"/pedidos/{pedido.id}",
        json={
            "estado": "pagado",
            "propina_tarjeta": 50.0,
            "propina_efectivo": 0.0,
            "pin_autorizacion": admin_pin["pin"],
        },
    )
    assert r.status_code == 200
    assert float(r.json()["propina_tarjeta"]) == 50.0
    assert float(r.json()["propina_efectivo"]) == 0.0


def test_administrador_sin_pin_no_puede_editar_propina_ya_registrada(
    como_rol, seed, db_session, admin_pin
):
    """Sin cajero fijo, ni el propio administrador queda exento: debe
    reconfirmar con PIN aunque su sesión ya sea de rol administrador — pero
    solo para MODIFICAR una propina que ya tiene timestamp (VAL-303: registrar
    una que no existía no pide PIN, ver test_registrar_propina_faltante_*)."""
    from app.utils.timezone import get_mexico_now

    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "pagado"
    pedido.propina_tarjeta = 30.0
    pedido.propina_registrada_en = get_mexico_now()
    db_session.commit()

    r = como_rol("administrador").put(
        f"/pedidos/{pedido.id}",
        json={"estado": "pagado", "propina_tarjeta": 50.0},
    )
    assert r.status_code == 400


def test_cajero_con_pin_de_admin_puede_editar_propina_de_pedido_pagado(
    como_rol, seed, db_session, admin_pin
):
    """Antes bloqueado por completo para cajero; ahora se abre con PIN."""
    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "pagado"
    db_session.commit()

    r = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={
            "estado": "pagado",
            "propina_tarjeta": 50.0,
            "pin_autorizacion": admin_pin["pin"],
        },
    )
    assert r.status_code == 200
    assert float(r.json()["propina_tarjeta"]) == 50.0


def test_cajero_con_pin_incorrecto_no_puede_editar_propina_ya_registrada(
    como_rol, seed, db_session, admin_pin
):
    from app.utils.timezone import get_mexico_now

    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "pagado"
    pedido.propina_tarjeta = 30.0
    pedido.propina_registrada_en = get_mexico_now()
    db_session.commit()

    r = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={
            "estado": "pagado",
            "propina_tarjeta": 50.0,
            "pin_autorizacion": "0000",
        },
    )
    assert r.status_code == 403


def test_registrar_propina_faltante_no_exige_pin(como_rol, seed, db_session):
    """VAL-303: una mesa pagada sin propina registrada puede recibirla desde
    Caja sin interrumpir con un PIN — el acceso de Caja ya es suficiente."""
    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "pagado"
    db_session.commit()
    _con_turno_abierto(db_session, seed, pedido)
    assert pedido.propina_registrada_en is None

    r = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={"estado": "pagado", "propina_efectivo": 40.0},
    )
    assert r.status_code == 200, r.text
    assert float(r.json()["propina_efectivo"]) == 40.0

    db_session.refresh(pedido)
    assert pedido.propina_registrada_en is not None


def test_cambiar_metodo_pago_aprovechando_propina_vacia_exige_pin(
    como_rol, seed, db_session, admin_pin
):
    """La excepción sin PIN es solo para registrar una propina faltante — no
    para colar otros cambios (metodo_pago) aprovechando que aún no hay
    propina registrada."""
    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "pagado"
    pedido.metodo_pago = "efectivo"
    db_session.commit()

    sin_pin = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={
            "estado": "pagado",
            "metodo_pago": "tarjeta",
            "propina_efectivo": 40.0,
        },
    )
    assert sin_pin.status_code == 400

    con_pin = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={
            "estado": "pagado",
            "metodo_pago": "tarjeta",
            "propina_efectivo": 40.0,
            "pin_autorizacion": admin_pin["pin"],
        },
    )
    assert con_pin.status_code == 200
    assert con_pin.json()["metodo_pago"] == "tarjeta"


def test_segunda_edicion_de_propina_ya_exige_pin(como_rol, seed, db_session, admin_pin):
    """Tras registrarse una vez, la propina queda protegida igual que antes:
    modificarla exige PIN de administrador."""
    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "pagado"
    db_session.commit()
    _con_turno_abierto(db_session, seed, pedido)

    primera = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={"estado": "pagado", "propina_efectivo": 40.0},
    )
    assert primera.status_code == 200

    sin_pin = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={"estado": "pagado", "propina_efectivo": 60.0},
    )
    assert sin_pin.status_code == 400

    con_pin = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={
            "estado": "pagado",
            "propina_efectivo": 60.0,
            "pin_autorizacion": admin_pin["pin"],
        },
    )
    assert con_pin.status_code == 200
    assert float(con_pin.json()["propina_efectivo"]) == 60.0


def test_cancelar_cuenta_requiere_pin_de_admin(como_rol, seed, db_session, admin_pin):
    pedido = _crear_pedido_pendiente(db_session, seed)
    db_session.commit()

    sin_pin = como_rol("cajero").put(f"/pedidos/{pedido.id}", json={"estado": "cancelado"})
    assert sin_pin.status_code == 400

    con_pin = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={"estado": "cancelado", "pin_autorizacion": admin_pin["pin"]},
    )
    assert con_pin.status_code == 200
    assert con_pin.json()["estado"] == "cancelado"


def test_pedido_cancelado_o_dividido_no_admite_modificaciones(como_rol, seed, db_session):
    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "cancelado"
    db_session.commit()

    r = como_rol("administrador").put(
        f"/pedidos/{pedido.id}",
        json={"estado": "cancelado", "propina_tarjeta": 20.0},
    )
    assert r.status_code == 403


def test_cambio_manual_cajero_con_pin_admin_cambia_estatus(como_rol, seed, db_session, admin_pin):
    from app.models import AutorizacionPin

    pedido = _crear_pedido_pendiente(db_session, seed)
    r = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={
            "estado": "preparando",  # un cajero no podría sin override
            "cambio_manual": True,
            "pin_autorizacion": admin_pin["pin"],
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "preparando"
    auth = db_session.query(AutorizacionPin).filter_by(pedido_id=pedido.id).one()
    assert auth.accion == "cambio_estatus_manual"


def test_cambio_manual_sin_pin_o_pin_malo_es_rechazado(como_rol, seed, db_session, admin_pin):
    pedido = _crear_pedido_pendiente(db_session, seed)
    cliente = como_rol("cajero")
    r = cliente.put(f"/pedidos/{pedido.id}", json={"estado": "listo", "cambio_manual": True})
    assert r.status_code == 400
    r = cliente.put(
        f"/pedidos/{pedido.id}",
        json={"estado": "listo", "cambio_manual": True, "pin_autorizacion": "0000"},
    )
    assert r.status_code == 403
    db_session.refresh(pedido)
    assert pedido.estado == "pendiente"


def test_cambio_manual_no_reabre_pedido_terminal(como_rol, seed, db_session, admin_pin):
    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "pagado"
    db_session.commit()
    r = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={"estado": "pendiente", "cambio_manual": True, "pin_autorizacion": admin_pin["pin"]},
    )
    assert r.status_code == 403


def test_sesion_sin_modulos_no_puede_modificar_pago(como_rol, seed, db_session):
    pedido = _crear_pedido_pendiente(db_session, seed)
    response = como_rol("mesero", puede_meseros=False).put(
        f"/pedidos/{pedido.id}",
        json={"estado": "pendiente", "metodo_pago": "tarjeta", "propina_tarjeta": 50},
    )
    assert response.status_code == 403
    db_session.refresh(pedido)
    assert pedido.metodo_pago is None
    assert not pedido.propina_tarjeta


def test_sin_caja_no_puede_override_con_pin(como_rol, seed, db_session, admin_pin):
    pedido = _crear_pedido_pendiente(db_session, seed)
    response = como_rol("mesero").put(
        f"/pedidos/{pedido.id}",
        json={"estado": "listo", "cambio_manual": True, "pin_autorizacion": admin_pin["pin"]},
    )
    assert response.status_code == 403
    db_session.refresh(pedido)
    assert pedido.estado == "pendiente"


def test_cocina_no_puede_modificar_propina_en_transicion(como_rol, seed, db_session):
    pedido = _crear_pedido_pendiente(db_session, seed)
    response = como_rol("cocina").put(
        f"/pedidos/{pedido.id}",
        json={"estado": "preparando", "propina_efectivo": 50},
    )
    assert response.status_code == 403
    db_session.refresh(pedido)
    assert pedido.estado == "pendiente"
    assert not pedido.propina_efectivo


def test_caja_puede_actualizar_pago_sin_cambiar_estado(como_rol, seed, db_session):
    pedido = _crear_pedido_pendiente(db_session, seed)
    response = como_rol("cajero").put(
        f"/pedidos/{pedido.id}",
        json={"estado": "pendiente", "metodo_pago": "tarjeta", "propina_tarjeta": 20},
    )
    assert response.status_code == 200
    assert response.json()["metodo_pago"] == "tarjeta"
    assert float(response.json()["propina_tarjeta"]) == 20


def test_repetir_estado_no_entrega_articulos(como_rol, seed, db_session):
    from app.models import ArticuloPedido

    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "entregado"
    articulo = ArticuloPedido(
        pedido_id=pedido.id,
        platillo_id=seed["platillos"][0].id,
        cantidad=1,
        precio_cobrado=100,
        estado_item="pendiente",
    )
    db_session.add(articulo)
    db_session.commit()
    response = como_rol("mesero").put(f"/pedidos/{pedido.id}", json={"estado": "entregado"})
    assert response.status_code == 200
    db_session.refresh(articulo)
    assert articulo.estado_item == "pendiente"
