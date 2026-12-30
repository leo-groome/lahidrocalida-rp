"""NOT NULL en pedidos.sucursal_id — pedidos sin sucursal quedan fuera del reparto."""

from alembic import op

revision = "c3d4e5f6a1b2"
down_revision = "b2c3d4e5f6a1"
branch_labels = None
depends_on = None


def upgrade():
    # Primero asigna cualquier NULL residual a sucursal 1 (por si acaso)
    op.execute("UPDATE pedidos SET sucursal_id = 1 WHERE sucursal_id IS NULL")
    op.alter_column("pedidos", "sucursal_id", nullable=False)


def downgrade():
    op.alter_column("pedidos", "sucursal_id", nullable=True)
