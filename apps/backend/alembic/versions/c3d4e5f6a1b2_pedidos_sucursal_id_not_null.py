"""NOT NULL en pedidos.sucursal_id — pedidos sin sucursal quedan fuera del reparto."""

from sqlalchemy import text

from alembic import op

revision = "c3d4e5f6a1b2"
down_revision = "b2c3d4e5f6a1"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()

    # Backfill solo desde el turno — registro histórico inmutable que preserva
    # tenant isolation. No usar usuarios.sucursal_id porque un empleado puede
    # haber cambiado de sucursal después de tomar la orden.
    conn.execute(
        text(
            "UPDATE pedidos p SET sucursal_id = t.sucursal_id "
            "FROM turnos t WHERE p.turno_id = t.id AND p.sucursal_id IS NULL"
        )
    )

    # Si quedan NULLs, abortar y listar los IDs para revisión manual.
    # No asumir sucursal por defecto — asignar mal es un bug de tenant isolation.
    rows = conn.execute(
        text("SELECT id FROM pedidos WHERE sucursal_id IS NULL ORDER BY id")
    ).fetchall()
    if rows:
        ids = ", ".join(str(r[0]) for r in rows)
        raise Exception(
            f"Migración abortada: {len(rows)} pedidos sin sucursal_id tras backfill "
            f"(ids: {ids}). Asignar manualmente antes de aplicar NOT NULL."
        )

    op.alter_column("pedidos", "sucursal_id", nullable=False)


def downgrade():
    op.alter_column("pedidos", "sucursal_id", nullable=True)
