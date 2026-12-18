from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_optional_current_payload, require_roles
from app.core.database import get_db
from app.core.tenant_context import get_tenant_id_from_header
from app.packages.p1_gestion_usuarios_acceso.models.user import User
from app.packages.p2_gestion_productos_catalogo.schemas.review_schema import (
    ProductReviewCreate,
    ProductReviewVisibilityUpdate,
)
from app.packages.p2_gestion_productos_catalogo.services.review_service import ReviewService
from app.schemas.enums import RolEnum
from app.utils.response import response


router = APIRouter(tags=["Product Reviews"])


def _extract_user_id(payload: dict) -> UUID:
    raw_sub = payload.get("sub")
    if not raw_sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido: identificador de usuario ausente.",
        )
    try:
        return UUID(str(raw_sub))
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido: identificador de usuario malformado.",
        ) from exc


def _resolve_authenticated_tenant_id(
    payload: dict,
    db: Session,
    header_tenant_id: UUID | None = None,
) -> UUID:
    """
    RNF-02: Resuelve el tenant_id del usuario autenticado priorizando el claim JWT
    y el registro de User en base de datos, impidiendo sobrescritura por headers externos.
    """
    token_tenant = payload.get("tenant_id")
    if token_tenant:
        try:
            return UUID(str(token_tenant))
        except (ValueError, TypeError):
            pass

    user_id = _extract_user_id(payload)
    db_user = db.query(User).filter(User.id == user_id).first()
    if db_user and db_user.tenant_id:
        return db_user.tenant_id

    if payload.get("rol") == RolEnum.superadmin.value and header_tenant_id is not None:
        return header_tenant_id

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="No se pudo determinar la empresa (tenant) del usuario autenticado.",
    )


def _resolve_optional_tenant_id(
    optional_payload: dict | None,
    db: Session,
    header_tenant_id: UUID | None,
) -> UUID | None:
    if optional_payload:
        user_role = optional_payload.get("rol")
        if user_role != RolEnum.superadmin.value:
            token_tenant = optional_payload.get("tenant_id")
            if token_tenant:
                try:
                    return UUID(str(token_tenant))
                except (ValueError, TypeError):
                    pass
            raw_sub = optional_payload.get("sub")
            if raw_sub:
                try:
                    db_user = db.query(User).filter(User.id == UUID(str(raw_sub))).first()
                    if db_user and db_user.tenant_id:
                        return db_user.tenant_id
                except (ValueError, TypeError):
                    pass
    return header_tenant_id


@router.get(
    "/products/{product_id}/reviews",
    summary="Consultar reseñas visibles y resumen de reputación de una prenda",
)
async def get_product_reviews_route(
    product_id: UUID,
    db: Session = Depends(get_db),
    optional_user: dict | None = Depends(get_optional_current_payload),
    header_tenant_id: UUID | None = Depends(get_tenant_id_from_header),
):
    tenant_id = _resolve_optional_tenant_id(optional_user, db, header_tenant_id)
    result = ReviewService.get_public_product_reviews(
        db=db,
        product_id=product_id,
        tenant_id=tenant_id,
    )
    return response(
        status_code=status.HTTP_200_OK,
        message="Reseñas de la prenda obtenidas exitosamente.",
        data=result.model_dump(mode="json"),
        count_data=result.total_reviews,
    )


@router.post(
    "/products/{product_id}/reviews",
    status_code=status.HTTP_201_CREATED,
    summary="Publicar reseña y calificación de prenda comprada (CU26)",
)
async def create_product_review_route(
    product_id: UUID,
    payload: ProductReviewCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_roles(RolEnum.cliente)),
):
    user_id = _extract_user_id(current_user)
    tenant_id = _resolve_authenticated_tenant_id(current_user, db)
    result = ReviewService.create_review(
        db=db,
        tenant_id=tenant_id,
        user_id=user_id,
        product_id=product_id,
        payload=payload,
    )
    return response(
        status_code=status.HTTP_201_CREATED,
        message="Reseña publicada exitosamente.",
        data=result.model_dump(mode="json"),
    )


@router.get(
    "/admin/reviews",
    summary="Listar reseñas del tenant y métricas de reputación para moderación (CU27)",
)
async def list_admin_reviews_route(
    product_id: UUID | None = Query(None, description="Filtrar por ID de prenda"),
    rating: int | None = Query(None, ge=1, le=5, description="Filtrar por calificación exacta (1-5)"),
    min_rating: int | None = Query(None, ge=1, le=5, description="Calificación mínima (1-5)"),
    max_rating: int | None = Query(None, ge=1, le=5, description="Calificación máxima (1-5)"),
    is_visible: bool | None = Query(None, description="Filtrar por visibilidad (true/false)"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_roles(RolEnum.administrador)),
    header_tenant_id: UUID | None = Depends(get_tenant_id_from_header),
):
    tenant_id = _resolve_authenticated_tenant_id(current_user, db, header_tenant_id)
    result = ReviewService.list_tenant_reviews(
        db=db,
        tenant_id=tenant_id,
        product_id=product_id,
        rating=rating,
        min_rating=min_rating,
        max_rating=max_rating,
        is_visible=is_visible,
    )
    return response(
        status_code=status.HTTP_200_OK,
        message="Reseñas del catálogo obtenidas exitosamente.",
        data=result.model_dump(mode="json"),
        count_data=len(result.reviews),
    )


@router.patch(
    "/admin/reviews/{review_id}/visibility",
    summary="Moderar visibilidad de una reseña mediante borrado lógico (CU27)",
)
async def update_review_visibility_route(
    review_id: UUID,
    payload: ProductReviewVisibilityUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_roles(RolEnum.administrador)),
    header_tenant_id: UUID | None = Depends(get_tenant_id_from_header),
):
    admin_user_id = _extract_user_id(current_user)
    tenant_id = _resolve_authenticated_tenant_id(current_user, db, header_tenant_id)
    updated = ReviewService.update_review_visibility(
        db=db,
        tenant_id=tenant_id,
        admin_user_id=admin_user_id,
        review_id=review_id,
        payload=payload,
    )
    action_msg = (
        "Reseña restaurada exitosamente."
        if updated.is_visible
        else "Reseña ocultada exitosamente."
    )
    return response(
        status_code=status.HTTP_200_OK,
        message=action_msg,
        data=updated.model_dump(mode="json"),
    )
