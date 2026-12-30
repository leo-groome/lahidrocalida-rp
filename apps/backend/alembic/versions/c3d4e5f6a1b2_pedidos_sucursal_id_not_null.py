"""NOT NULL en pedidos.sucursal_id — pedidos sin sucursal quedan fuera del reparto."""

from alembic import op
from sqlalchemy import text

revision = "c3d4e5f6a1b2"
down_revision = "b2c3d4e5f6a1"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()

    # Backfill en cascada desde relaciones autoritativas (preserva tenant isolation).
    # 1) Desde el turno asociado al pedido
    conn.execute(text(
        "UPDATE pedidos p SET sucursal_id = t.sucursal_id "
        "FROM turnos t WHERE p.turno_id = t.id AND p.sucursal_id IS NULL"
    ))
    # 2) Desde el mesero que tomó la orden
    conn.execute(text(
        "UPDATE pedidos p SET sucursal_id = u.sucursal_id "
        "FROM usuarios u "
        "WHERE p.usuario_id = u.id AND p.sucursal_id IS NULL AND u.sucursal_id IS NOT NULL"
    ))
    # 3) Si quedan NULLs, abortar — no asumir sucursal 1
    remaining = conn.execute(text("SELECT COUNT(*) FROM pedidos WHERE sucursal_id IS NULL")).scalar()
    if remaining:
        raise Exception(
            f"Migración abortada: {remaining} pedidos sin sucursal_id tras backfill. "
            "Revisar manualmente antes de aplicar NOT NULL."
        )

    op.alter_column("pedidos", "sucursal_id", nullable=False)


def downgrade():
    op.alter_column("pedidos", "sucursal_id", nullable=True)
