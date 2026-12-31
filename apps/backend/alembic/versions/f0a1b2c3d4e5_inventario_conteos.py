"""Inventario: configuración y lecturas de conteo."""

import sqlalchemy as sa

from alembic import op

revision = "f0a1b2c3d4e5"
down_revision = "e7f809ba2041"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "inventario_articulos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("sucursal_id", sa.Integer, sa.ForeignKey("sucursales.id"), nullable=False),
        sa.Column("articulo_id", sa.Integer, sa.ForeignKey("articulos.id")),
        sa.Column("nombre", sa.String(150), nullable=False),
        sa.Column("alias", sa.String(150)),
        sa.Column(
            "categoria_id", sa.Integer, sa.ForeignKey("categorias_articulo.id"), nullable=False
        ),
        sa.Column("unidad", sa.String(20), nullable=False),
        sa.Column("minimo", sa.Numeric(12, 3)),
        sa.Column("objetivo", sa.Numeric(12, 3)),
        sa.Column("proveedor_id", sa.Integer, sa.ForeignKey("proveedores.id")),
        sa.Column("activo", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.UniqueConstraint("sucursal_id", "articulo_id", name="uq_inventario_articulo_sucursal"),
        sa.CheckConstraint("minimo IS NULL OR minimo >= 0", name="ck_inventario_minimo"),
        sa.CheckConstraint("objetivo IS NULL OR objetivo >= 0", name="ck_inventario_objetivo"),
    )
    op.create_index("ix_inventario_articulos_sucursal_id", "inventario_articulos", ["sucursal_id"])
    op.create_table(
        "inventario_conteos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("sucursal_id", sa.Integer, sa.ForeignKey("sucursales.id"), nullable=False),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("client_request_id", sa.String(36), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cerrado", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("sucursal_id", "client_request_id", name="uq_conteo_request"),
    )
    op.create_index("ix_inventario_conteos_sucursal_id", "inventario_conteos", ["sucursal_id"])
    op.create_table(
        "inventario_lecturas",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("conteo_id", sa.Integer, sa.ForeignKey("inventario_conteos.id"), nullable=False),
        sa.Column(
            "inventario_articulo_id",
            sa.Integer,
            sa.ForeignKey("inventario_articulos.id"),
            nullable=False,
        ),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("client_request_id", sa.String(36), nullable=False),
        sa.Column("cantidad", sa.Numeric(12, 3)),
        sa.Column("estado", sa.String(20)),
        sa.Column("unidad", sa.String(20), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("conteo_id", "client_request_id", name="uq_lectura_request"),
        sa.CheckConstraint("cantidad IS NULL OR cantidad >= 0", name="ck_lectura_cantidad"),
        sa.CheckConstraint(
            "estado IS NULL OR estado IN ('suficiente', 'pedir', 'urgente')",
            name="ck_lectura_estado",
        ),
        sa.CheckConstraint("(cantidad IS NULL) <> (estado IS NULL)", name="ck_lectura_valor"),
    )
    op.create_index("ix_inventario_lecturas_conteo_id", "inventario_lecturas", ["conteo_id"])


def downgrade():
    op.drop_table("inventario_lecturas")
    op.drop_table("inventario_conteos")
    op.drop_table("inventario_articulos")
