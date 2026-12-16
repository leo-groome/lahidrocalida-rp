"""Tests para app/routers/users.py: verificar gate de autorización en GET /usuarios/."""


class TestListUsuarios:
    def test_lista_usuarios_requiere_administrador(self, client):
        """GET /usuarios/ con rol mesero debe devolver 403."""
        r = client.get("/usuarios/")
        assert r.status_code == 403
        assert "administrador" in r.json()["detail"].lower()

    def test_lista_usuarios_con_admin(self, admin_client):
        """GET /usuarios/ con rol administrador devuelve 200 y lista."""
        r = admin_client.get("/usuarios/")
        assert r.status_code == 200
        assert isinstance(r.json(), list)


class TestAccesosAdicionalesPortalPersonal:
    """VAL-289: puede_cocina/puede_meseros/puede_caja en create/update."""

    def test_crear_usuario_con_accesos_adicionales(self, admin_client, seed):
        r = admin_client.post(
            "/usuarios/",
            json={
                "nombre": "Ana Mesera",
                "rol": "mesero",
                "sucursal_id": seed["sucursal"].id,
                "pin": "1234",
                "puede_caja": True,
            },
        )
        assert r.status_code == 201
        body = r.json()
        assert body["puede_caja"] is True
        assert body["puede_cocina"] is False
        assert body["puede_meseros"] is False

    def test_crear_usuario_sin_accesos_adicionales_quedan_en_false(self, admin_client, seed):
        """Por default (cuentas existentes no tocadas): nada habilitado extra."""
        r = admin_client.post(
            "/usuarios/",
            json={
                "nombre": "Beto Cocina",
                "rol": "cocina",
                "sucursal_id": seed["sucursal"].id,
                "pin": "1234",
            },
        )
        assert r.status_code == 201
        body = r.json()
        assert body["puede_cocina"] is False
        assert body["puede_meseros"] is False
        assert body["puede_caja"] is False

    def test_actualizar_revoca_acceso_adicional(self, admin_client, db_session, seed):
        from app.models import Usuario

        usuario = Usuario(
            nombre="Carla Caja",
            pin="x",
            rol="mesero",
            sucursal_id=seed["sucursal"].id,
            puede_caja=True,
        )
        db_session.add(usuario)
        db_session.commit()
        db_session.refresh(usuario)

        r = admin_client.put(f"/usuarios/{usuario.id}", json={"puede_caja": False})

        assert r.status_code == 200
        assert r.json()["puede_caja"] is False


def test_revocar_modulo_del_rol_se_aplica_en_sesion_vigente(client, como_rol, db_session, seed):
    from app.auth import get_current_active_user
    from app.main import app

    user = seed["usuario"]
    app.dependency_overrides[get_current_active_user] = lambda: user
    assert client.get("/asistencia/anomalias/resumen").status_code != 403
    response = como_rol("administrador").put(f"/usuarios/{user.id}", json={"puede_meseros": False})
    assert response.status_code == 200
    db_session.refresh(user)
    app.dependency_overrides[get_current_active_user] = lambda: user
    assert client.get("/asistencia/anomalias/resumen").status_code == 403
