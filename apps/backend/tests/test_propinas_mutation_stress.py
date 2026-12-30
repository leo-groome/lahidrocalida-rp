"""
Pruebas de mutación y estrés para VAL-303: Propinas en Caja.

Busca bypasses de PIN, inyecciones, overflows, race conditions y casos edge
en:
1. PUT /pedidos/{id} con propinas en estado PAGADO
2. GET /propinas/turno y GET /propinas/reparto (nuevos endpoints)
"""

from app.models import Pedido, Turno


def _crear_turno(db_session, seed):
    """Helper: crea un turno abierto para el test."""
    turno = Turno(
        sucursal_id=seed["sucursal"].id,
        usuario_id=seed["usuario"].id,
        estado="abierto",
        total_inicial=0,
    )
    db_session.add(turno)
    db_session.commit()
    db_session.refresh(turno)
    return turno


def _crear_pedido_pagado(db_session, seed, *, turno_id=None):
    """Helper: crea un pedido en estado PAGADO sin propina previa, ligado a un
    turno ABIERTO (requisito de la excepción sin PIN desde la auditoría
    VAL-303) salvo que se pase turno_id explícito (p. ej. None a propósito
    para probar el caso sin turno)."""
    if turno_id is None:
        turno_id = _crear_turno(db_session, seed).id
    pedido = Pedido(
        numero_display="TEST-999",
        total=100,
        estado="pagado",
        tipo_orden="aqui",
        sucursal_id=seed["sucursal"].id,
        usuario_id=seed["usuario"].id,
        turno_id=turno_id,
        propina_efectivo=0,
        propina_tarjeta=0,
        propina_registrada_en=None,
    )
    db_session.add(pedido)
    db_session.commit()
    db_session.refresh(pedido)
    return pedido


class TestPropinasNegativasSmuggle:
    """Escenario 1: Registrar propina NEGATIVA sin PIN, aprovechando propina previa ausente."""

    def test_propina_efectivo_negativa_sin_pin_debe_fallar(self, como_rol, seed, db_session):
        """Intentar -50 en propina_efectivo sin propina previa, sin PIN.
        Debe rechazarse con 400, NO debe colarse."""
        pedido = _crear_pedido_pagado(db_session, seed)

        r = como_rol("cajero").put(
            f"/pedidos/{pedido.id}",
            json={
                "estado": "pagado",
                "propina_efectivo": -50.0,
                "propina_tarjeta": 0.0,
            },
        )
        # Debe rechazarse, no permitir. El validador de propinas negativas
        # y la verificación de PIN ambos resultan en 400, pero el orden
        # puede variar (PIN primero, luego validación de negativos).
        assert r.status_code in (400, 403), f"Esperaba 400/403, got {r.status_code}: {r.text}"
        # El importante es que NO pasó (no 200)
        assert r.status_code != 200


class TestPropinaCeroSinValorNuevo:
    """Escenario 2: Enviar propina_efectivo=0 y propina_tarjeta=0 sin PIN.
    Según la regla, como propina_nueva = 0 (no > 0), debe EXIGIR PIN."""

    def test_propina_cero_sin_pin_debe_exigir_pin(self, como_rol, seed, db_session, admin_pin):
        """Registrar cero propina en ambos campos sin PIN.
        Aunque sea "sin propina", debe exigir PIN porque está modificando un pedido PAGADO."""
        pedido = _crear_pedido_pagado(db_session, seed)

        r = como_rol("cajero").put(
            f"/pedidos/{pedido.id}",
            json={
                "estado": "pagado",
                "propina_efectivo": 0.0,
                "propina_tarjeta": 0.0,
            },
        )
        # Debe exigir PIN: status 400 (falta PIN) o 403 (PIN inválido)
        assert r.status_code in (400, 403), (
            f"Esperaba 400/403 por falta de PIN, got {r.status_code}"
        )


class TestCambioMetodoPagoConPropina:
    """Escenario 3: Intentar colar cambio_metodo_pago junto con propina sin PIN."""

    def test_metodo_pago_y_propina_sin_pin_debe_exigir_pin(
        self, como_rol, seed, db_session, admin_pin
    ):
        """Cambiar método de pago Y registrar propina simultáneamente sin PIN.
        La condición "data.metodo_pago is None" falla, así que debe exigir PIN."""
        pedido = _crear_pedido_pagado(db_session, seed)

        r = como_rol("cajero").put(
            f"/pedidos/{pedido.id}",
            json={
                "estado": "pagado",
                "metodo_pago": "tarjeta",
                "propina_efectivo": 50.0,
                "propina_tarjeta": 0.0,
            },
        )
        # Debe exigir PIN: sin PIN debe fallar con 400/403
        assert r.status_code in (400, 403), f"Esperaba 400/403, got {r.status_code}"


class TestPropinaMonstruosa:
    """Escenario 4: Registrar propina enorme (overflow de DECIMAL(8,2)) sin PIN.

    Hallado por pruebas de mutación: la excepción "propina sin previo" no
    validaba un límite superior, permitiendo un valor que desbordaría la
    columna DECIMAL(8,2) en Postgres (500 feo en vez de 400 limpio). Se
    corrigió agregando un tope explícito (999999.99) junto al chequeo de
    negativos existente — este test fija el comportamiento correcto."""

    def test_propina_enorme_sin_pin_se_rechaza_con_400(self, como_rol, seed, db_session, admin_pin):
        """Enviar propina_efectivo=99999999999999.99 sin PIN debe rechazarse
        con 400 (excede el límite), nunca 200 ni un 500 de overflow de DB."""
        pedido = _crear_pedido_pagado(db_session, seed)

        r = como_rol("cajero").put(
            f"/pedidos/{pedido.id}",
            json={
                "estado": "pagado",
                "propina_efectivo": 99999999999999.99,
                "propina_tarjeta": 0.0,
            },
        )
        assert r.status_code == 400, f"Esperaba 400 por límite excedido, got {r.status_code}"
        db_session.refresh(pedido)
        assert pedido.propina_efectivo == 0, "La propina no debe quedar grabada si se rechazó"

    def test_propina_razonable_sin_pin_primera_es_permitida(
        self, como_rol, seed, db_session, admin_pin
    ):
        """Enviar propina_efectivo=50 sin PIN cuando no hay propina previa.
        Esto SÍ debe permitirse según VAL-303 (excepción legítima)."""
        pedido = _crear_pedido_pagado(db_session, seed)

        r = como_rol("cajero").put(
            f"/pedidos/{pedido.id}",
            json={
                "estado": "pagado",
                "propina_efectivo": 50.0,
                "propina_tarjeta": 0.0,
            },
        )
        # VAL-303 permite esto: propina primera sin PIN
        assert r.status_code == 200
        db_session.refresh(pedido)
        assert pedido.propina_efectivo == 50.0


class TestPropinaDosVecesReplay:
    """Escenario 5: Registrar propina dos veces sin PIN (replay).
    La primera (si se permitiera) registraría; la segunda debe exigir PIN porque ya existe."""

    def test_replay_propina_segunda_sin_pin_debe_exigir(
        self, como_rol, seed, db_session, admin_pin
    ):
        """Enviar PUT con propina dos veces desde el mismo test.
        Primera: si se permitiera, registro sin PIN (bug potencial).
        Segunda: debe exigir PIN porque ya quedó registrada (propina_registrada_en != None)."""
        pedido = _crear_pedido_pagado(db_session, seed)

        # Primera llamada (si tuviera excepción "propina_sin_previo", podría pasar; aquí fallará)
        r1 = como_rol("cajero").put(
            f"/pedidos/{pedido.id}",
            json={
                "estado": "pagado",
                "propina_efectivo": 20.0,
                "propina_tarjeta": 0.0,
            },
        )
        # Si r1 es 400 (falta PIN), eso es correcto
        if r1.status_code != 200:
            assert r1.status_code in (400, 403), f"Primera: esperaba 400/403, got {r1.status_code}"
            # Ahora reintentar con PIN válido para que sí pase
            r1_con_pin = como_rol("cajero").put(
                f"/pedidos/{pedido.id}",
                json={
                    "estado": "pagado",
                    "propina_efectivo": 20.0,
                    "propina_tarjeta": 0.0,
                    "pin_autorizacion": admin_pin["pin"],
                },
            )
            assert r1_con_pin.status_code == 200

        # Segunda: intentar sin PIN (debe fallar porque ya quedó registrada)
        r2 = como_rol("cajero").put(
            f"/pedidos/{pedido.id}",
            json={
                "estado": "pagado",
                "propina_efectivo": 30.0,
                "propina_tarjeta": 0.0,
            },
        )
        # Segunda intención: cambiar propina existente → debe exigir PIN
        assert r2.status_code in (400, 403), f"Segunda: debe exigir PIN, got {r2.status_code}"


class TestTurnoNoExisteGet:
    """Escenario 6: GET /propinas/turno?turno_id=999999 (no existe).
    Debe devolver 404 limpio, no 500."""

    def test_turno_inexistente_devuelve_404(self, como_rol, seed, db_session):
        """Consultar un turno que no existe."""
        r = como_rol("cajero").get("/propinas/turno?turno_id=999999")

        # Si el endpoint existe, debe devolver 404
        if r.status_code != 404:
            # Endpoint podría no existir aún (VAL-303 incompleto)
            assert r.status_code == 404, f"Esperaba 404 para turno inexistente, got {r.status_code}"


class TestTurnoOtraSucursal:
    """Escenario 7: Acceder a turno de otra sucursal siendo cajero.
    Debe devolver 404, no exponer datos."""

    def test_turno_otra_sucursal_cajero_devuelve_404(self, como_rol, seed, db_session, admin_pin):
        """Crear turno en sucursal 2, intentar verlo como cajero de sucursal 1."""
        # Crear segunda sucursal
        from app.models import Sucursal

        sucursal2 = Sucursal(nombre="Sucursal 2")
        db_session.add(sucursal2)
        db_session.flush()

        turno = Turno(
            sucursal_id=sucursal2.id,
            usuario_id=seed["usuario"].id,
            estado="abierto",
            total_inicial=0,
        )
        db_session.add(turno)
        db_session.commit()

        # Intentar como cajero de sucursal 1
        r = como_rol("cajero", sucursal_id=seed["sucursal"].id).get(
            f"/propinas/turno?turno_id={turno.id}"
        )

        # Debe ser 404, no 200 ni exponer datos
        if r.status_code != 404:
            assert r.status_code in (403, 404), f"Debe rechazar acceso cruzado: got {r.status_code}"

    def test_admin_otra_sucursal_turno_propio_vs_ajeno(self, como_rol, seed, db_session, admin_pin):
        """¿Puede un admin de sucursal 1 ver un turno de sucursal 2?
        Repórtalo — información para validar alcance de admin."""
        from app.models import Sucursal

        sucursal2 = Sucursal(nombre="Sucursal 2")
        db_session.add(sucursal2)
        db_session.flush()

        turno1 = Turno(
            sucursal_id=seed["sucursal"].id,
            usuario_id=seed["usuario"].id,
            estado="abierto",
            total_inicial=0,
        )
        turno2 = Turno(
            sucursal_id=sucursal2.id,
            usuario_id=seed["usuario"].id,
            estado="abierto",
            total_inicial=0,
        )
        db_session.add_all([turno1, turno2])
        db_session.commit()

        # Admin de sucursal 1
        admin_client = como_rol("administrador", sucursal_id=seed["sucursal"].id)

        # Ver turno de su propia sucursal (esperado: 200 o 404 si no hay datos)
        r1 = admin_client.get(f"/propinas/turno?turno_id={turno1.id}")
        # Ver turno de otra sucursal (información: ¿qué pasa?)
        r2 = admin_client.get(f"/propinas/turno?turno_id={turno2.id}")

        # Reporte: documenta el comportamiento
        # Si r2 es 200, admin ve TODAS las sucursales (posible bug si no es intención)
        # Si r2 es 403/404, admin está limitado a su sucursal (correcto)


class TestAnalyticsTokenVacio:
    """Escenario 8: GET /propinas/reparto sin o con X-Analytics-Token basura."""

    def test_analytics_token_vacio_devuelve_403(self, como_rol, seed, db_session, admin_pin):
        """Enviar header X-Analytics-Token vacío."""
        r = como_rol("administrador").get(
            "/propinas/reparto",
            headers={"X-Analytics-Token": ""},
        )
        # Debe rechazarse con 403, no 500 ni bypass
        assert r.status_code in (400, 403), (
            f"Esperaba 400/403 para token inválido, got {r.status_code}"
        )

    def test_analytics_token_inyeccion_sql(self, como_rol, seed, db_session):
        """Enviar payload de inyección SQL en X-Analytics-Token."""
        payload = "' OR '1'='1"
        r = como_rol("administrador").get(
            "/propinas/reparto",
            headers={"X-Analytics-Token": payload},
        )
        # No debe ejecutar inyección; esperar 403 limpio
        assert r.status_code in (400, 403, 404), f"Debe rechazar inyección, got {r.status_code}"
        assert r.status_code != 500, "No debe tirar 500 por inyección SQL"


class TestParametrosTurnoEdgeCases:
    """Escenario 9: GET /propinas/turno con turno_id=-1 (negativo) y abc (no numérico)."""

    def test_turno_id_negativo_devuelve_404(self, como_rol, seed, db_session):
        """turno_id=-1 → debe ser 404, no ejecutarse."""
        r = como_rol("cajero").get("/propinas/turno?turno_id=-1")

        # FastAPI parsea y valida; si turno_id=int, esperar 404
        # (el validador de ruta rechaza negativos o no existe el turno)
        if r.status_code not in (404, 422):
            assert False, f"turno_id negativo: esperaba 404/422, got {r.status_code}"

    def test_turno_id_no_numerico_devuelve_422_o_404(self, como_rol, seed, db_session):
        """turno_id=abc → debe ser 422 (validation error) o 404 (no encontrado).
        FastAPI puede coercionar y tratar como "turno no existe"."""
        r = como_rol("cajero").get("/propinas/turno?turno_id=abc")

        # Aceptar ambos: 422 (validation) o 404 (no encontrado)
        assert r.status_code in (
            422,
            404,
        ), f"Esperaba 422 o 404 para turno_id no-numérico, got {r.status_code}"
        # Lo importante es NO permitir acceso (no 200) ni fallar feo (500)
        assert r.status_code != 200
        assert r.status_code != 500


class TestPedidoSinUsuario:
    """Escenario 10: Pedido con usuario_id=None en el ranking/reparto.
    ranking_meseros_turno() ¿truena o lo omite?"""

    def test_reparto_con_pedido_usuario_none_no_truena(
        self, como_rol, seed, db_session, analytics_autorizada, admin_pin
    ):
        """Crear pedido con usuario_id=None (Uber Eats simulado), pagado.
        GET /propinas/reparto debe NO fallar (tratar amablemente)."""

        # Crear turno
        turno = _crear_turno(db_session, seed)

        # Pedido sin usuario (Uber Eats)
        pedido_uber = Pedido(
            numero_display="UBER-999",
            total=200,
            estado="pagado",
            tipo_orden="uber_eats",
            sucursal_id=seed["sucursal"].id,
            usuario_id=None,  # ← null usuario
            turno_id=turno.id,
            propina_efectivo=0,
            propina_tarjeta=10.0,
            propina_registrada_en=None,
        )
        db_session.add(pedido_uber)
        db_session.commit()

        # GET /propinas/reparto (con analytics autorizada)
        r = como_rol("administrador", sucursal_id=seed["sucursal"].id).get(
            "/propinas/reparto",
            headers={"X-Analytics-Token": "dummy-token-autorizado"},
        )

        # No debe tirar 500/excepción por usuario_id=None
        assert r.status_code != 500, "Reparto debe manejar usuario_id=None sin excepción"
        # Esperar 200 (omite el pedido) o 404 (sin datos), pero NO 500
        assert r.status_code in (200, 404), f"Reparto con usuario_id=None: got {r.status_code}"


class TestRaceConditionDosCajeros:
    """Escenario 11: Dos cajeros (misma sucursal) registran propina en MISMO pedido
    casi simultáneamente. Primera sin PIN (si tuviera excepción), segunda debe exigir PIN."""

    def test_dos_cajeros_propina_sin_pin_luego_con_pin(self, como_rol, seed, db_session, admin_pin):
        """Simular two calls rápido: uno de cajero1, otro de cajero2."""
        pedido = _crear_pedido_pagado(db_session, seed)

        # Cajero 1: intenta registrar propina sin PIN
        cajero1 = como_rol("cajero", id=100, nombre="Cajero1", sucursal_id=seed["sucursal"].id)
        r1 = cajero1.put(
            f"/pedidos/{pedido.id}",
            json={
                "estado": "pagado",
                "propina_efectivo": 15.0,
                "propina_tarjeta": 0.0,
            },
        )

        # Si r1 es 200, significa que se permitió (bug: propina sin PIN)
        # Si r1 es 400, significa que se rechazó (correcto: requiere PIN)
        if r1.status_code == 200:
            # Se permitió la primera → búg potencial, pero continuar
            # Recargar pedido
            db_session.refresh(pedido)

            # Cajero 2: intenta cambiar la propina (ahora ya existe)
            cajero2 = como_rol("cajero", id=101, nombre="Cajero2", sucursal_id=seed["sucursal"].id)
            r2_sin_pin = cajero2.put(
                f"/pedidos/{pedido.id}",
                json={
                    "estado": "pagado",
                    "propina_efectivo": 20.0,
                    "propina_tarjeta": 0.0,
                },
            )
            # Segunda intención DEBE exigir PIN (ya existe propina)
            assert r2_sin_pin.status_code in (
                400,
                403,
            ), f"Segunda modificación debe exigir PIN, got {r2_sin_pin.status_code}"
        else:
            # Primera fue rechazada (correcto), no hay race
            assert r1.status_code in (400, 403), (
                f"Primera rechazada con {r1.status_code} (correcto)"
            )


class TestPropinaSinTurnoAbierto:
    """Hallazgo de auditoría: la excepción sin PIN no debe aplicar a un pedido
    cuyo turno ya está cerrado (o que nunca tuvo turno) — sin esto, se podía
    inyectar una propina en un registro financiero ya cerrado sin autorización."""

    def test_pedido_con_turno_cerrado_exige_pin_para_registrar_propina(
        self, como_rol, seed, db_session, admin_pin
    ):
        turno = _crear_turno(db_session, seed)
        turno.estado = "cerrado"
        db_session.commit()

        pedido = _crear_pedido_pagado(db_session, seed, turno_id=turno.id)

        sin_pin = como_rol("cajero").put(
            f"/pedidos/{pedido.id}",
            json={"estado": "pagado", "propina_efectivo": 25.0},
        )
        assert sin_pin.status_code in (400, 403), (
            f"Turno cerrado: debe exigir PIN, got {sin_pin.status_code}"
        )

        con_pin = como_rol("cajero").put(
            f"/pedidos/{pedido.id}",
            json={
                "estado": "pagado",
                "propina_efectivo": 25.0,
                "pin_autorizacion": admin_pin["pin"],
            },
        )
        assert con_pin.status_code == 200

    def test_pedido_sin_turno_exige_pin_para_registrar_propina(
        self, como_rol, seed, db_session, admin_pin
    ):
        pedido = _crear_pedido_pagado(db_session, seed, turno_id=None)
        # El propio turno_id=None evita el auto-turno del helper: forzarlo aquí.
        pedido.turno_id = None
        db_session.commit()

        r = como_rol("cajero").put(
            f"/pedidos/{pedido.id}",
            json={"estado": "pagado", "propina_efectivo": 25.0},
        )
        assert r.status_code in (400, 403), f"Sin turno: debe exigir PIN, got {r.status_code}"


class TestRepartoDetalladoTurnoCerradoCajero:
    """Hallazgo de auditoría: cajero no debe poder navegar el histórico de
    turnos cerrados vía /propinas/reparto?turno_id=, ni con PIN — ese modo
    queda acotado al turno en curso; el admin conserva acceso histórico."""

    def test_cajero_no_ve_reparto_detallado_de_turno_cerrado(
        self, como_rol, seed, db_session, admin_pin
    ):
        from app.auth import create_access_token, get_current_active_user
        from app.main import app

        turno = _crear_turno(db_session, seed)
        turno.estado = "cerrado"
        db_session.commit()

        app.dependency_overrides.pop(get_current_active_user, None)
        usuario = seed["usuario"]
        usuario.rol = "cajero"
        usuario.puede_caja = True
        db_session.commit()
        headers = {"Authorization": "Bearer " + create_access_token({"sub": str(usuario.id)})}

        token = (
            como_rol("cajero")
            .post("/auth/analytics-access", headers=headers, json={"pin": admin_pin["pin"]})
            .json()["token"]
        )

        r = como_rol("cajero").get(
            "/propinas/reparto",
            params={"turno_id": turno.id},
            headers={**headers, "X-Analytics-Token": token},
        )
        assert r.status_code == 404
