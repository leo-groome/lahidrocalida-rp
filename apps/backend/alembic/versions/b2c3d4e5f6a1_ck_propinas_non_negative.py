"""CHECK constraints: propina_efectivo >= 0 y propina_tarjeta >= 0."""

from alembic import op

revision = "b2c3d4e5f6a1"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "ALTER TABLE pedidos ADD CONSTRAINT ck_propina_efectivo_non_negative "
        "CHECK (propina_efectivo >= 0)"
    )
    op.execute(
        "ALTER TABLE pedidos ADD CONSTRAINT ck_propina_tarjeta_non_negative "
        "CHECK (propina_tarjeta >= 0)"
    )


def downgrade():
    op.execute("ALTER TABLE pedidos DROP CONSTRAINT IF EXISTS ck_propina_efectivo_non_negative")
    op.execute("ALTER TABLE pedidos DROP CONSTRAINT IF EXISTS ck_propina_tarjeta_non_negative")
