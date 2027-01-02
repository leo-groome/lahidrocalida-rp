"""Conservar idempotencia al reanudar conteos existentes."""

import sqlalchemy as sa

from alembic import op

revision = "a4b5c6d7e8f9"
down_revision = "f1a2b3c4d5e6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "inventario_inicio_solicitudes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("sucursal_id", sa.Integer, sa.ForeignKey("sucursales.id"), nullable=False),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("conteo_id", sa.Integer, sa.ForeignKey("inventario_conteos.id"), nullable=False),
        sa.Column("client_request_id", sa.String(36), nullable=False),
        sa.UniqueConstraint(
            "sucursal_id", "client_request_id", name="uq_inventario_inicio_solicitud"
        ),
    )


def downgrade():
    op.drop_table("inventario_inicio_solicitudes")
