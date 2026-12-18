from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.packages.p2_gestion_productos_catalogo.schemas.catalog_enums import FitFeedbackEnum


class ProductReviewCreate(BaseModel):
    rating: int = Field(..., ge=1, le=5, description="Calificación entera entre 1 y 5 estrellas")
    fit_feedback: FitFeedbackEnum | None = Field(
        default=None,
        description="Percepción de calce: tight, true_to_size o loose",
    )
    comment: str | None = Field(
        default=None,
        max_length=500,
        description="Comentario opcional de hasta 500 caracteres",
    )

    @field_validator("comment")
    @classmethod
    def normalize_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) > 500:
            raise ValueError("El comentario no puede superar los 500 caracteres")
        return cleaned


class ProductReviewVisibilityUpdate(BaseModel):
    is_visible: bool
    moderation_reason: str | None = Field(
        default=None,
        max_length=255,
        description="Motivo de moderación (hasta 255 caracteres)",
    )

    @field_validator("moderation_reason")
    @classmethod
    def normalize_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class FitSummaryRead(BaseModel):
    tight_count: int = 0
    true_to_size_count: int = 0
    loose_count: int = 0
    tight_percentage: float = 0.0
    true_to_size_percentage: float = 0.0
    loose_percentage: float = 0.0
    total_fit_responses: int = 0
    predominant_fit: FitFeedbackEnum | None = None


class ProductReviewPublicRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_name: str
    rating: int
    fit_feedback: FitFeedbackEnum | None = None
    comment: str | None = None
    created_at: datetime


class ProductReputationSummaryRead(BaseModel):
    product_id: UUID
    average_rating: float
    total_reviews: int
    fit_summary: FitSummaryRead


class ProductReviewsListResponse(BaseModel):
    product_id: UUID
    average_rating: float
    total_reviews: int
    fit_summary: FitSummaryRead
    reviews: list[ProductReviewPublicRead]


class ProductReviewCreatedRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    product_id: UUID
    user_id: UUID
    user_name: str
    rating: int
    fit_feedback: FitFeedbackEnum | None = None
    comment: str | None = None
    is_visible: bool
    created_at: datetime


class ProductReviewCreateResult(BaseModel):
    review: ProductReviewCreatedRead
    summary: ProductReputationSummaryRead


class AdminProductReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    product_id: UUID
    product_name: str
    user_id: UUID
    user_name: str
    rating: int
    fit_feedback: FitFeedbackEnum | None = None
    comment: str | None = None
    is_visible: bool
    moderation_reason: str | None = None
    moderated_by: UUID | None = None
    moderated_by_name: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class ProductReviewMetricByProduct(BaseModel):
    product_id: UUID
    product_name: str
    total_reviews: int
    visible_reviews: int
    hidden_reviews: int
    average_rating: float


class AdminReviewsMetricsRead(BaseModel):
    total_reviews: int
    visible_reviews: int
    hidden_reviews: int
    average_rating: float
    by_product: list[ProductReviewMetricByProduct]


class AdminReviewsListResponse(BaseModel):
    metrics: AdminReviewsMetricsRead
    reviews: list[AdminProductReviewRead]
