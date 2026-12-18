# Re-export from canonical package location for backward compatibility
from app.packages.p2_gestion_productos_catalogo.schemas.review_schema import (
    AdminProductReviewRead,
    AdminReviewsListResponse,
    AdminReviewsMetricsRead,
    FitSummaryRead,
    ProductReputationSummaryRead,
    ProductReviewCreate,
    ProductReviewCreatedRead,
    ProductReviewCreateResult,
    ProductReviewMetricByProduct,
    ProductReviewPublicRead,
    ProductReviewsListResponse,
    ProductReviewVisibilityUpdate,
)

__all__ = [
    "AdminProductReviewRead",
    "AdminReviewsListResponse",
    "AdminReviewsMetricsRead",
    "FitSummaryRead",
    "ProductReputationSummaryRead",
    "ProductReviewCreate",
    "ProductReviewCreatedRead",
    "ProductReviewCreateResult",
    "ProductReviewMetricByProduct",
    "ProductReviewPublicRead",
    "ProductReviewsListResponse",
    "ProductReviewVisibilityUpdate",
]
