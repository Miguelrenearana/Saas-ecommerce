"""add product_reviews table and fitfeedbackenum for CU26 and CU27

Revision ID: 0045
Revises: 0044
Create Date: 2026-12-17 22:15:00.000000

"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    fitfeedbackenum = postgresql.ENUM(
        "tight",
        "true_to_size",
        "loose",
        name="fitfeedbackenum",
        schema="public",
        create_type=False,
    )
    postgresql.ENUM(
        "tight",
        "true_to_size",
        "loose",
        name="fitfeedbackenum",
        schema="public",
    ).create(bind, checkfirst=True)

    op.create_table(
        "product_reviews",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("fit_feedback", fitfeedbackenum, nullable=True),
        sa.Column("comment", sa.String(length=500), nullable=True),
        sa.Column("is_visible", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("moderation_reason", sa.String(length=255), nullable=True),
        sa.Column("moderated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="ck_product_reviews_rating_range"),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["companies.id"],
            name="fk_product_reviews_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name="fk_product_reviews_product_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_product_reviews_user_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["moderated_by"],
            ["users.id"],
            name="fk_product_reviews_moderated_by",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_product_reviews"),
        sa.UniqueConstraint(
            "tenant_id",
            "product_id",
            "user_id",
            name="uq_product_reviews_tenant_product_user",
        ),
        schema="public",
    )

    op.create_index(
        "idx_product_reviews_tenant_product",
        "product_reviews",
        ["tenant_id", "product_id", "is_visible"],
        unique=False,
        schema="public",
    )


def downgrade() -> None:
    op.drop_index(
        "idx_product_reviews_tenant_product",
        table_name="product_reviews",
        schema="public",
    )
    op.drop_table("product_reviews", schema="public")
    postgresql.ENUM(
        "tight",
        "true_to_size",
        "loose",
        name="fitfeedbackenum",
        schema="public",
    ).drop(op.get_bind(), checkfirst=True)
