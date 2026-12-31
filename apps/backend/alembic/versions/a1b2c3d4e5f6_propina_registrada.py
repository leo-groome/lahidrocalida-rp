"""Columnas de registro de propina para distinguir $0 registrado de $0 sin registrar."""

import sqlalchemy as sa

from alembic import op

revision = "a1b2c3d4e5f6"
down_revision = "e7f809ba2041"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "pedidos", sa.Column("propina_registrada_en", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "pedidos",
        sa.Column(
            "propina_registrada_por_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=True
        ),
    )

    # Backfill: pedidos pagados con propina > 0 se marcan como ya registrados
    op.execute("""
        UPDATE pedidos
        SET propina_registrada_en = COALESCE(fecha_pago, fecha_creacion),
            propina_registrada_por_id = usuario_id
        WHERE estado = 'pagado'
          AND (propina_efectivo > 0 OR propina_tarjeta > 0)
    """)


def downgrade():
    op.drop_column("pedidos", "propina_registrada_por_id")
    op.drop_column("pedidos", "propina_registrada_en")
