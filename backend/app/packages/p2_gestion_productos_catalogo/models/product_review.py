import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum as SQLAlchemyEnum,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base
from app.packages.p2_gestion_productos_catalogo.schemas.catalog_enums import FitFeedbackEnum


class ProductReview(Base):
    __tablename__ = "product_reviews"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="RESTRICT"),
        nullable=False,
    )
    product_id = Column(
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    rating = Column(SmallInteger, nullable=False)
    fit_feedback = Column(
        SQLAlchemyEnum(FitFeedbackEnum, name="fitfeedbackenum", create_type=False),
        nullable=True,
    )
    comment = Column(String(500), nullable=True)
    is_visible = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    moderation_reason = Column(String(255), nullable=True)
    moderated_by = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=True,
        onupdate=func.now(),
    )

    company = relationship("Company", foreign_keys=[tenant_id])
    product = relationship("Product", foreign_keys=[product_id])
    user = relationship("User", foreign_keys=[user_id])
    moderator = relationship("User", foreign_keys=[moderated_by])

    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_product_reviews_rating_range"),
        UniqueConstraint(
            "tenant_id",
            "product_id",
            "user_id",
            name="uq_product_reviews_tenant_product_user",
        ),
        Index(
            "idx_product_reviews_tenant_product",
            "tenant_id",
            "product_id",
            "is_visible",
        ),
    )
