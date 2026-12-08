"""Dispositivos KDS: token de larga duración por sucursal, sin re-login diario."""

import sqlalchemy as sa

from alembic import op

revision = "c1d4f7a92b36"
down_revision = "a81c0f29b345"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "kds_devices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sucursal_id", sa.Integer(), sa.ForeignKey("sucursales.id"), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("creado_por_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=True),
        sa.Column("creado_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ultimo_uso_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocado_en", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_kds_devices_token_hash", "kds_devices", ["token_hash"], unique=True)


def downgrade():
    op.drop_index("ix_kds_devices_token_hash", table_name="kds_devices")
    op.drop_table("kds_devices")
