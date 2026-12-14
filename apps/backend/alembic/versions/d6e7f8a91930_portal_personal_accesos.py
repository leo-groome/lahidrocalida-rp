"""Permisos independientes; conserva el módulo del rol existente."""

import sqlalchemy as sa

from alembic import op

revision = "d6e7f8a91930"
down_revision = "c4d5e6f70819"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "usuarios",
        sa.Column("puede_cocina", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "usuarios",
        sa.Column("puede_meseros", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "usuarios",
        sa.Column("puede_caja", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    # Preservar exactamente el acceso de las cuentas existentes.
    op.execute("UPDATE usuarios SET puede_cocina = true WHERE rol = 'cocina'")
    op.execute("UPDATE usuarios SET puede_meseros = true WHERE rol = 'mesero'")
    op.execute("UPDATE usuarios SET puede_caja = true WHERE rol = 'cajero'")


def downgrade():
    op.drop_column("usuarios", "puede_caja")
    op.drop_column("usuarios", "puede_meseros")
    op.drop_column("usuarios", "puede_cocina")
