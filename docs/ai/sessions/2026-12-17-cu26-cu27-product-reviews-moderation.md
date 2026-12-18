# Sesión 2026-12-17 — Implementación Fullstack de CU26 y CU27 (Reseñas Verificadas y Moderación)

## Casos de Uso Implementados
- **CU26:** Publicar Reseña y Calificación de Prenda Comprada (`p2_gestion_productos_catalogo`).
- **CU27:** Moderar Reseñas y Consultar Reputación de Prendas (`p2_gestion_productos_catalogo`).

## Cambios en Base de Datos y Backend
- **Migración Alembic `0045`:** `backend/alembic/versions/0045_add_product_reviews_cu26_cu27.py`
  - Creación de `public.fitfeedbackenum` (`'tight'`, `'true_to_size'`, `'loose'`).
  - Creación de `public.product_reviews` con FKs (`companies.id ON DELETE RESTRICT`, `products.id ON DELETE CASCADE`, `users.id ON DELETE RESTRICT`, `moderated_by -> users.id ON DELETE SET NULL`), `CHECK (rating BETWEEN 1 AND 5)`, `uq_product_reviews_tenant_product_user`, e índice `idx_product_reviews_tenant_product (tenant_id, product_id, is_visible)`.
- **Enum y Modelo:**
  - `backend/app/packages/p2_gestion_productos_catalogo/schemas/catalog_enums.py` (`FitFeedbackEnum`).
  - `backend/app/packages/p2_gestion_productos_catalogo/models/product_review.py` (`ProductReview`) + shim `backend/app/models/product_review.py` + registro en `backend/alembic/env.py`.
- **Schemas, Servicio y Rutas:**
  - `backend/app/packages/p2_gestion_productos_catalogo/schemas/review_schema.py` + shim `backend/app/schemas/review_schema.py`.
  - `backend/app/packages/p2_gestion_productos_catalogo/services/review_service.py` (`ReviewService`: RN-19 compra verificada en `orders` `paid` o `sales` `completed`, RN-20 unicidad/rango, RN-21 borrado lógico y recálculo de reputación, RNF-02 aislamiento multitenant) + shim `backend/app/services/review_service.py`.
  - `backend/app/packages/p2_gestion_productos_catalogo/routes/review_routes.py` y registro en `backend/app/packages/p2_gestion_productos_catalogo/router.py`:
    - `GET /api/products/{product_id}/reviews`
    - `POST /api/products/{product_id}/reviews`
    - `GET /api/admin/reviews`
    - `PATCH /api/admin/reviews/{review_id}/visibility`

## Cambios en Frontend Web (Angular 21)
- **Modelos y Servicio HTTP:**
  - `frontend/src/app/features/shared/models/review.model.ts`
  - `frontend/src/app/features/shared/services/review-api.service.ts` (`ReviewApiService`)
- **Ficha de Producto Cliente (CU26):**
  - `frontend/src/app/features/cliente/pages/product-detail-page.component.ts` y `.html`: resumen de reputación (promedio de estrellas, conteo de reseñas verificadas, badge y desglose de calce), formulario interactivo con estrellas 1–5, selector de calce, comentario con contador a 500 caracteres, actualización inmediata sin recarga y toasts usando `response.message`.
- **Moderación Administrativa (CU27):**
  - `frontend/src/app/features/admin/pages/admin-reviews-page.component.ts` y `.html`: métricas agregadas, filtros por prenda/calificación/estado, tabla de moderación, modal de motivo de ocultamiento y restauración instantánea.
  - `frontend/src/app/features/admin/pages/admin-catalog-page.component.ts` y `.html`: añadida pestaña **"Reseñas"** junto a Productos, Categorías, Tallas, Colores, Temporadas y Colecciones.
  - `frontend/src/app/app.routes.ts`: añadida ruta `/app/admin/reviews`.

## Comandos Ejecutados y Verificaciones
- `cd backend; py -3 -m alembic upgrade head` -> `0044 -> 0045` aplicada sin errores.
- `cd backend; py -3 -m pytest tests/test_reviews_cu26_cu27.py -v` -> **4/4 PASSED** (CP-CU26-01, CP-CU26-02, CP-CU27-01, CP-CU27-02).
- `cd frontend; npm run build` -> Compilación limpia con **0 errores** en 13.7s.
