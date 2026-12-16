"""Autorizaciones temporales de analíticas vinculadas a sesión."""

import sqlalchemy as sa

from alembic import op

revision = "e7f809ba2041"
down_revision = "d6e7f8a91930"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "accesos_analiticas",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("sesion_hash", sa.String(64), nullable=False),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("autorizador_id", sa.Integer, sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("expira_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revocado_en", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_accesos_analiticas_token_hash", "accesos_analiticas", ["token_hash"])


def downgrade():
    op.drop_index("ix_accesos_analiticas_token_hash", table_name="accesos_analiticas")
    op.drop_table("accesos_analiticas")
