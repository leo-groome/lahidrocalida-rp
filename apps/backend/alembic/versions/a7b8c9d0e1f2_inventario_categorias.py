"""Inventario: categorías propias, separadas de las de compras."""

import sqlalchemy as sa

from alembic import op

revision = "a7b8c9d0e1f2"
down_revision = "f0a1b2c3d4e5"
branch_labels = None
depends_on = None

FK = "inventario_articulos_categoria_id_fkey"


def upgrade():
    op.create_table(
        "inventario_categorias",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("sucursal_id", sa.Integer, sa.ForeignKey("sucursales.id"), nullable=False),
        sa.Column("nombre", sa.String(80), nullable=False),
        sa.UniqueConstraint("sucursal_id", "nombre", name="uq_inventario_categoria_nombre"),
    )
    op.create_index(
        "ix_inventario_categorias_sucursal_id", "inventario_categorias", ["sucursal_id"]
    )
    op.drop_constraint(FK, "inventario_articulos", type_="foreignkey")
    # Entornos que ya capturaron artículos: copia sus categorías y reapunta.
    op.execute(
        """
        INSERT INTO inventario_categorias (sucursal_id, nombre)
        SELECT DISTINCT i.sucursal_id, c.nombre
        FROM inventario_articulos i JOIN categorias_articulo c ON c.id = i.categoria_id
        """
    )
    op.execute(
        """
        UPDATE inventario_articulos i SET categoria_id = n.id
        FROM categorias_articulo c, inventario_categorias n
        WHERE c.id = i.categoria_id AND n.nombre = c.nombre AND n.sucursal_id = i.sucursal_id
        """
    )
    op.create_foreign_key(
        FK, "inventario_articulos", "inventario_categorias", ["categoria_id"], ["id"]
    )


def downgrade():
    op.drop_constraint(FK, "inventario_articulos", type_="foreignkey")
    op.execute(
        """
        INSERT INTO categorias_articulo (nombre)
        SELECT DISTINCT n.nombre FROM inventario_categorias n
        WHERE NOT EXISTS (SELECT 1 FROM categorias_articulo c WHERE c.nombre = n.nombre)
        """
    )
    op.execute(
        """
        UPDATE inventario_articulos i SET categoria_id = c.id
        FROM inventario_categorias n, categorias_articulo c
        WHERE n.id = i.categoria_id AND c.nombre = n.nombre
        """
    )
    op.create_foreign_key(
        FK, "inventario_articulos", "categorias_articulo", ["categoria_id"], ["id"]
    )
    op.drop_table("inventario_categorias")
