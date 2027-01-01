"""Compras, inventario y lista de compra: permisos independientes, no un solo rol."""

import sqlalchemy as sa

from alembic import op

revision = "e7f8a9b0c1d2"
down_revision = "b8c9d0e1f2a3"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "usuarios",
        sa.Column("puede_compras", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "usuarios",
        sa.Column("puede_inventario", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "usuarios",
        sa.Column("puede_lista_compras", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    # Preservar exactamente el acceso de las cuentas existentes: el rol
    # 'compras' daba las tres cosas a la vez.
    op.execute("UPDATE usuarios SET puede_compras = true WHERE rol = 'compras'")
    op.execute("UPDATE usuarios SET puede_inventario = true WHERE rol = 'compras'")
    op.execute("UPDATE usuarios SET puede_lista_compras = true WHERE rol = 'compras'")


def downgrade():
    op.drop_column("usuarios", "puede_lista_compras")
    op.drop_column("usuarios", "puede_inventario")
    op.drop_column("usuarios", "puede_compras")
