# Re-export from canonical package location for backward compatibility
from app.packages.p2_gestion_productos_catalogo.services.review_service import (
    ReviewService,
    review_service,
)

__all__ = ["ReviewService", "review_service"]
