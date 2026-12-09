"""Base semanal explícita y snapshot de cálculo de nómina."""

import sqlalchemy as sa

from alembic import op

revision = "f1a274b64c20"
down_revision = "c1d4f7a92b36"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("empleados_pago", sa.Column("base_semanal", sa.Numeric(10, 2)))
    op.add_column("nomina_lineas", sa.Column("revision_nomina", sa.Text()))
    op.add_column("nomina_lineas", sa.Column("retraso_residual", sa.Numeric(5, 2)))
    op.add_column("nomina_lineas", sa.Column("descuento_retraso", sa.Numeric(10, 2)))
    op.add_column("nomina_lineas", sa.Column("base_semanal_calculada", sa.Numeric(10, 2)))


def downgrade():
    for nombre in (
        "base_semanal_calculada",
        "descuento_retraso",
        "retraso_residual",
        "revision_nomina",
    ):
        op.drop_column("nomina_lineas", nombre)
    op.drop_column("empleados_pago", "base_semanal")
