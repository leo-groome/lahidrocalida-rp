"""Idempotencia durable de los pagos parciales de nómina."""

import sqlalchemy as sa

from alembic import op

revision = "c4d5e6f70819"
down_revision = "b3c4d5e6f708"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "operaciones_nomina",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("sucursal_id", sa.Integer, sa.ForeignKey("sucursales.id"), nullable=False),
        sa.Column("periodo_id", sa.Integer, sa.ForeignKey("nomina_periodos.id"), nullable=False),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("client_request_id", sa.String(36), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("respuesta_json", sa.Text, nullable=False),
        sa.UniqueConstraint("sucursal_id", "client_request_id", name="uq_nomina_request"),
    )


def downgrade():
    op.drop_table("operaciones_nomina")
