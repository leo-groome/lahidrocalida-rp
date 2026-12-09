"""Base diaria por empleado para calcular el pago semanal."""

import sqlalchemy as sa

from alembic import op

revision = "a2b3c4d5e6f7"
down_revision = "f1a274b64c20"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("empleados_pago", sa.Column("base_diaria", sa.Numeric(10, 2)))
    op.add_column("nomina_lineas", sa.Column("base_diaria_calculada", sa.Numeric(10, 2)))


def downgrade():
    op.drop_column("nomina_lineas", "base_diaria_calculada")
    op.drop_column("empleados_pago", "base_diaria")
