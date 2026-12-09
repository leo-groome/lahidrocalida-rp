"""Registrar jornadas liquidadas en pagos parciales de nómina."""

import sqlalchemy as sa

from alembic import op

revision = "b3c4d5e6f708"
down_revision = "a2b3c4d5e6f7"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "nomina_jornadas_pagadas",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("sucursal_id", sa.Integer, sa.ForeignKey("sucursales.id"), nullable=False),
        sa.Column("periodo_id", sa.Integer, sa.ForeignKey("nomina_periodos.id"), nullable=False),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column(
            "registro_id",
            sa.Integer,
            sa.ForeignKey("registros_asistencia.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column("fecha", sa.Date, nullable=False),
        sa.Column(
            "gasto_id", sa.Integer, sa.ForeignKey("gastos.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.UniqueConstraint("usuario_id", "fecha", name="uq_nomina_jornada_pagada"),
    )
    op.create_index(
        "ix_nomina_jornadas_pagadas_periodo_id", "nomina_jornadas_pagadas", ["periodo_id"]
    )


def downgrade():
    op.drop_index("ix_nomina_jornadas_pagadas_periodo_id", table_name="nomina_jornadas_pagadas")
    op.drop_table("nomina_jornadas_pagadas")
