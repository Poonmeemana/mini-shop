"""Initial schema from SQL

Revision ID: 001
Revises:
Create Date: 2024-01-01

This migration applies the full database schema from database/schema.sql.
It includes all tables, indexes, triggers, and PL/pgSQL procedures.
"""
from typing import Sequence, Union
from pathlib import Path

from alembic import op
import sqlalchemy as sa

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Read and execute the full schema SQL
    schema_path = (
    Path(__file__).resolve().parents[4]
        / "database"
        / "schema.sql"
    )
    sql = schema_path.read_text(encoding="utf-8")

    # Execute the full schema
    op.execute(sa.text(sql))


def downgrade() -> None:
    op.execute(sa.text("DROP SCHEMA IF EXISTS app CASCADE"))
