"""Guardar la lista publicada al cerrar cada conteo."""

import sqlalchemy as sa

from alembic import op

revision = "f1a2b3c4d5e6"
down_revision = "e7f8a9b0c1d2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "inventario_listas_compra",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("sucursal_id", sa.Integer, sa.ForeignKey("sucursales.id"), nullable=False),
        sa.Column(
            "conteo_id",
            sa.Integer,
            sa.ForeignKey("inventario_conteos.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("articulos", sa.JSON, nullable=False),
    )
    op.create_index(
        "ix_inventario_listas_compra_sucursal_id", "inventario_listas_compra", ["sucursal_id"]
    )


def downgrade():
    op.drop_table("inventario_listas_compra")
