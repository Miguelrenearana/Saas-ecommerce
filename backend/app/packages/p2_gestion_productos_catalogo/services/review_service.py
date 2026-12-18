from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.packages.p1_gestion_usuarios_acceso.models.user import User
from app.packages.p2_gestion_productos_catalogo.models.product import Product
from app.packages.p2_gestion_productos_catalogo.models.product_review import ProductReview
from app.packages.p2_gestion_productos_catalogo.schemas.catalog_enums import FitFeedbackEnum
from app.packages.p2_gestion_productos_catalogo.schemas.review_schema import (
    AdminProductReviewRead,
    AdminReviewsListResponse,
    AdminReviewsMetricsRead,
    FitSummaryRead,
    ProductReputationSummaryRead,
    ProductReviewCreatedRead,
    ProductReviewCreate,
    ProductReviewCreateResult,
    ProductReviewMetricByProduct,
    ProductReviewPublicRead,
    ProductReviewsListResponse,
    ProductReviewVisibilityUpdate,
)
from app.packages.p4_gestion_compras_reservas.models.order import Order
from app.packages.p4_gestion_compras_reservas.models.order_item import OrderItem
from app.packages.p4_gestion_compras_reservas.schemas.order_schema import PaymentStatusEnum
from app.packages.p5_gestion_ventas_pos.models.sale import Sale
from app.packages.p5_gestion_ventas_pos.models.sale_item import SaleItem
from app.packages.p5_gestion_ventas_pos.schemas.sales_schema import SaleStatusEnum


class ReviewService:
    """
    Servicio de dominio para reseñas verificadas y moderación de reputación
    (CU26 y CU27 — Paquete P2: Gestión de Catálogo Textil).
    """

    @staticmethod
    def _display_user_name(user: User | None) -> str:
        if user is None:
            return "Cliente"
        if user.name and user.name.strip():
            return user.name.strip()
        if user.email:
            return user.email.split("@")[0]
        return "Cliente"

    @staticmethod
    def _get_scoped_product(
        db: Session,
        product_id: UUID,
        tenant_id: UUID | None,
    ) -> Product:
        query = db.query(Product).filter(Product.id == product_id)
        if tenant_id is not None:
            query = query.filter(Product.tenant_id == tenant_id)
        product = query.first()
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La prenda solicitada no fue encontrada en este catálogo.",
            )
        return product

    @staticmethod
    def _compute_reputation_summary(
        product_id: UUID,
        visible_reviews: list[ProductReview],
    ) -> ProductReputationSummaryRead:
        total_reviews = len(visible_reviews)
        if total_reviews == 0:
            return ProductReputationSummaryRead(
                product_id=product_id,
                average_rating=0.0,
                total_reviews=0,
                fit_summary=FitSummaryRead(),
            )

        average_rating = round(
            sum(int(review.rating) for review in visible_reviews) / total_reviews,
            2,
        )

        tight_count = sum(
            1 for r in visible_reviews if r.fit_feedback == FitFeedbackEnum.tight
        )
        true_to_size_count = sum(
            1 for r in visible_reviews if r.fit_feedback == FitFeedbackEnum.true_to_size
        )
        loose_count = sum(
            1 for r in visible_reviews if r.fit_feedback == FitFeedbackEnum.loose
        )
        total_fit = tight_count + true_to_size_count + loose_count

        if total_fit > 0:
            tight_pct = round((tight_count / total_fit) * 100.0, 1)
            true_pct = round((true_to_size_count / total_fit) * 100.0, 1)
            loose_pct = round((loose_count / total_fit) * 100.0, 1)

            # Desempate determinístico priorizando true_to_size, luego tight, luego loose
            candidates = [
                (true_to_size_count, 3, FitFeedbackEnum.true_to_size),
                (tight_count, 2, FitFeedbackEnum.tight),
                (loose_count, 1, FitFeedbackEnum.loose),
            ]
            predominant_fit = max(candidates, key=lambda item: (item[0], item[1]))[2]
        else:
            tight_pct = 0.0
            true_pct = 0.0
            loose_pct = 0.0
            predominant_fit = None

        return ProductReputationSummaryRead(
            product_id=product_id,
            average_rating=average_rating,
            total_reviews=total_reviews,
            fit_summary=FitSummaryRead(
                tight_count=tight_count,
                true_to_size_count=true_to_size_count,
                loose_count=loose_count,
                tight_percentage=tight_pct,
                true_to_size_percentage=true_pct,
                loose_percentage=loose_pct,
                total_fit_responses=total_fit,
                predominant_fit=predominant_fit,
            ),
        )

    @staticmethod
    def has_verified_purchase(
        db: Session,
        tenant_id: UUID,
        user_id: UUID,
        product_id: UUID,
    ) -> bool:
        """
        RN-19: Verifica si el cliente posee al menos una orden pagada (payment_status='paid')
        o una venta completada (status='completed') que incluya el product_id dentro del mismo tenant_id.
        """
        paid_order_exists = (
            db.query(OrderItem.id)
            .join(Order, Order.id == OrderItem.order_id)
            .filter(
                Order.user_id == user_id,
                Order.tenant_id == tenant_id,
                Order.payment_status == PaymentStatusEnum.paid,
                OrderItem.product_id == product_id,
            )
            .first()
            is not None
        )
        if paid_order_exists:
            return True

        completed_sale_exists = (
            db.query(SaleItem.id)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .filter(
                Sale.user_id == user_id,
                Sale.tenant_id == tenant_id,
                Sale.status == SaleStatusEnum.completed,
                SaleItem.product_id == product_id,
            )
            .first()
            is not None
        )
        return completed_sale_exists

    @classmethod
    def get_public_product_reviews(
        cls,
        db: Session,
        product_id: UUID,
        tenant_id: UUID | None = None,
    ) -> ProductReviewsListResponse:
        product = cls._get_scoped_product(db, product_id, tenant_id)
        effective_tenant_id = tenant_id or product.tenant_id

        query = (
            db.query(ProductReview)
            .options(joinedload(ProductReview.user))
            .filter(
                ProductReview.product_id == product.id,
                ProductReview.is_visible.is_(True),
            )
        )
        if effective_tenant_id is not None:
            query = query.filter(ProductReview.tenant_id == effective_tenant_id)

        visible_reviews = query.order_by(ProductReview.created_at.desc()).all()
        summary = cls._compute_reputation_summary(product.id, visible_reviews)

        review_items = [
            ProductReviewPublicRead(
                id=review.id,
                user_name=cls._display_user_name(review.user),
                rating=int(review.rating),
                fit_feedback=review.fit_feedback,
                comment=review.comment,
                created_at=review.created_at,
            )
            for review in visible_reviews
        ]

        return ProductReviewsListResponse(
            product_id=product.id,
            average_rating=summary.average_rating,
            total_reviews=summary.total_reviews,
            fit_summary=summary.fit_summary,
            reviews=review_items,
        )

    @classmethod
    def create_review(
        cls,
        db: Session,
        tenant_id: UUID,
        user_id: UUID,
        product_id: UUID,
        payload: ProductReviewCreate,
    ) -> ProductReviewCreateResult:
        # Verificar existencia y pertenencia al tenant (RNF-02)
        product = cls._get_scoped_product(db, product_id, tenant_id)

        # RN-19: Compra verificada obligatoria en el mismo tenant
        if not cls.has_verified_purchase(db, tenant_id, user_id, product.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo los clientes con compra verificada pueden opinar sobre esta prenda",
            )

        # RN-20: Unicidad (1 reseña por tenant_id, product_id, user_id)
        existing = (
            db.query(ProductReview.id)
            .filter(
                ProductReview.tenant_id == tenant_id,
                ProductReview.product_id == product.id,
                ProductReview.user_id == user_id,
            )
            .first()
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya publicaste una reseña para esta prenda.",
            )

        review = ProductReview(
            tenant_id=tenant_id,
            product_id=product.id,
            user_id=user_id,
            rating=payload.rating,
            fit_feedback=payload.fit_feedback,
            comment=payload.comment,
            is_visible=True,
        )
        db.add(review)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya publicaste una reseña para esta prenda.",
            ) from exc

        db.refresh(review)

        author = db.query(User).filter(User.id == user_id).first()
        visible_reviews = (
            db.query(ProductReview)
            .filter(
                ProductReview.tenant_id == tenant_id,
                ProductReview.product_id == product.id,
                ProductReview.is_visible.is_(True),
            )
            .all()
        )
        summary = cls._compute_reputation_summary(product.id, visible_reviews)

        created_dto = ProductReviewCreatedRead(
            id=review.id,
            tenant_id=review.tenant_id,
            product_id=review.product_id,
            user_id=review.user_id,
            user_name=cls._display_user_name(author),
            rating=int(review.rating),
            fit_feedback=review.fit_feedback,
            comment=review.comment,
            is_visible=review.is_visible,
            created_at=review.created_at,
        )

        return ProductReviewCreateResult(review=created_dto, summary=summary)

    @classmethod
    def _serialize_admin_review(cls, review: ProductReview) -> AdminProductReviewRead:
        return AdminProductReviewRead(
            id=review.id,
            tenant_id=review.tenant_id,
            product_id=review.product_id,
            product_name=review.product.name if review.product else "Prenda",
            user_id=review.user_id,
            user_name=cls._display_user_name(review.user),
            rating=int(review.rating),
            fit_feedback=review.fit_feedback,
            comment=review.comment,
            is_visible=review.is_visible,
            moderation_reason=review.moderation_reason,
            moderated_by=review.moderated_by,
            moderated_by_name=cls._display_user_name(review.moderator) if review.moderator else None,
            created_at=review.created_at,
            updated_at=review.updated_at,
        )

    @classmethod
    def list_tenant_reviews(
        cls,
        db: Session,
        tenant_id: UUID,
        product_id: UUID | None = None,
        rating: int | None = None,
        min_rating: int | None = None,
        max_rating: int | None = None,
        is_visible: bool | None = None,
    ) -> AdminReviewsListResponse:
        # 1. Consulta filtrada para el listado de la tabla
        query = (
            db.query(ProductReview)
            .options(
                joinedload(ProductReview.product),
                joinedload(ProductReview.user),
                joinedload(ProductReview.moderator),
            )
            .filter(ProductReview.tenant_id == tenant_id)
        )

        if product_id is not None:
            query = query.filter(ProductReview.product_id == product_id)
        if rating is not None:
            query = query.filter(ProductReview.rating == rating)
        if min_rating is not None:
            query = query.filter(ProductReview.rating >= min_rating)
        if max_rating is not None:
            query = query.filter(ProductReview.rating <= max_rating)
        if is_visible is not None:
            query = query.filter(ProductReview.is_visible.is_(is_visible))

        filtered_reviews = query.order_by(ProductReview.created_at.desc()).all()

        # 2. Métricas agregadas del tenant (acotadas al producto si product_id fue seleccionado)
        metrics_query = (
            db.query(ProductReview)
            .options(joinedload(ProductReview.product))
            .filter(ProductReview.tenant_id == tenant_id)
        )
        if product_id is not None:
            metrics_query = metrics_query.filter(ProductReview.product_id == product_id)
        all_scoped_reviews = metrics_query.all()

        total_reviews = len(all_scoped_reviews)
        visible_only = [r for r in all_scoped_reviews if r.is_visible]
        visible_count = len(visible_only)
        hidden_count = total_reviews - visible_count
        avg_rating = (
            round(sum(int(r.rating) for r in visible_only) / visible_count, 2)
            if visible_count > 0
            else 0.0
        )

        # Métricas por prenda
        by_product_map: dict[UUID, dict] = {}
        for rev in all_scoped_reviews:
            bucket = by_product_map.setdefault(
                rev.product_id,
                {
                    "product_id": rev.product_id,
                    "product_name": rev.product.name if rev.product else "Prenda",
                    "total_reviews": 0,
                    "visible_reviews": 0,
                    "hidden_reviews": 0,
                    "visible_ratings_sum": 0,
                },
            )
            bucket["total_reviews"] += 1
            if rev.is_visible:
                bucket["visible_reviews"] += 1
                bucket["visible_ratings_sum"] += int(rev.rating)
            else:
                bucket["hidden_reviews"] += 1

        by_product = [
            ProductReviewMetricByProduct(
                product_id=item["product_id"],
                product_name=item["product_name"],
                total_reviews=item["total_reviews"],
                visible_reviews=item["visible_reviews"],
                hidden_reviews=item["hidden_reviews"],
                average_rating=(
                    round(item["visible_ratings_sum"] / item["visible_reviews"], 2)
                    if item["visible_reviews"] > 0
                    else 0.0
                ),
            )
            for item in sorted(by_product_map.values(), key=lambda x: x["product_name"].lower())
        ]

        return AdminReviewsListResponse(
            metrics=AdminReviewsMetricsRead(
                total_reviews=total_reviews,
                visible_reviews=visible_count,
                hidden_reviews=hidden_count,
                average_rating=avg_rating,
                by_product=by_product,
            ),
            reviews=[cls._serialize_admin_review(r) for r in filtered_reviews],
        )

    @classmethod
    def update_review_visibility(
        cls,
        db: Session,
        tenant_id: UUID,
        admin_user_id: UUID,
        review_id: UUID,
        payload: ProductReviewVisibilityUpdate,
    ) -> AdminProductReviewRead:
        # RNF-02: Filtra obligatoriamente por tenant_id del token del administrador
        review = (
            db.query(ProductReview)
            .options(
                joinedload(ProductReview.product),
                joinedload(ProductReview.user),
                joinedload(ProductReview.moderator),
            )
            .filter(
                ProductReview.id == review_id,
                ProductReview.tenant_id == tenant_id,
            )
            .first()
        )
        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reseña no encontrada en tu empresa.",
            )

        # RN-21: Borrado lógico / restauración con trazabilidad de moderación
        review.is_visible = payload.is_visible
        if payload.is_visible:
            review.moderation_reason = payload.moderation_reason
        else:
            review.moderation_reason = payload.moderation_reason
        review.moderated_by = admin_user_id
        review.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(review)

        # Recargar relaciones actualizadas (incluyendo moderator)
        updated_review = (
            db.query(ProductReview)
            .options(
                joinedload(ProductReview.product),
                joinedload(ProductReview.user),
                joinedload(ProductReview.moderator),
            )
            .filter(ProductReview.id == review.id)
            .first()
        )
        return cls._serialize_admin_review(updated_review or review)


# Alias funcionales para importaciones compatibles
review_service = ReviewService
