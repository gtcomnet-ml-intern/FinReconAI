"""optimize financial transaction analytics index

Revision ID: e2250eaf6924
Revises: 59ffe76d0fa1
Create Date: 2026-12-10 10:09:39.185766

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e2250eaf6924'
down_revision: Union[str, Sequence[str], None] = '59ffe76d0fa1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index(
        "ix_financial_transactions_account_created",
        table_name="financial_transactions",
    )

    op.create_index(
        "ix_financial_transactions_account_created_id",
        "financial_transactions",
        ["account_id", "created_at", "id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_financial_transactions_account_created_id",
        table_name="financial_transactions",
    )

    op.create_index(
        "ix_financial_transactions_account_created",
        "financial_transactions",
        ["account_id", "created_at"],
        unique=False,
    )
