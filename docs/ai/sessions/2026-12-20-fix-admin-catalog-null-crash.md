# Sesión 2026-12-20 — Fix de Renderizado en Catálogo Admin y Acceso Directo a Reseñas (CU27)

## Problema Resuelto
- Al ingresar a `/app/admin/catalog` como `administrador`, la pantalla quedaba sin cargar contenido debido a un `TypeError: Cannot read properties of null (reading 'variants')` en tiempo de ejecución durante el primer renderizado de Angular.
- **Causa raíz:** `<app-modal-lectura>` proyecta su contenido mediante `<ng-content />`, por lo que Angular evalúa su contenido aunque `[isOpen]` sea `false`. La línea `@for (variant of productVariants(viewProduct!); track variant.id)` llamaba a `productVariants(null)`, donde `product.variants` lanzaba excepción fatal abortando la detección de cambios de todo el componente `AdminCatalogPageComponent`.

## Cambios en Frontend Web (Angular 21)
- `frontend/src/app/features/admin/pages/admin-catalog-page.component.ts`: `productVariants` y `primaryVariant` convertidos a null-safe (`product?.variants ?? []`).
- `frontend/src/app/features/admin/pages/admin-catalog-page.component.html`:
  - Contenido de `<app-modal-lectura>` protegido con `@if (viewProduct; as vp)` eliminando el non-null assertion `viewProduct!`.
  - Contenido de `<app-modal-formulario>` protegido con `@if (modalOpen() && modalMode() !== 'view')` para evitar instanciar controles de formulario y selects cuando el modal está cerrado.
  - Pasado `[embedded]="true"` a `<app-admin-reviews-page>`.
- `frontend/src/app/features/admin/pages/admin-reviews-page.component.ts` y `.html`: añadido `@Input() embedded = false` para mostrar encabezado completo cuando se abre en `/app/admin/reviews` y estilizado del pie `modal-footer`.
- `frontend/src/app/core/layouts/app-shell.component.ts`: añadido acceso directo **Reseñas** (`/app/admin/reviews`) en el grupo **Catálogo y Productos** del menú lateral del administrador, complementando la pestaña **Reseñas** dentro de **Catálogo**.

## Verificaciones
- Verificados los 8 endpoints del backend (`/api/catalog/categories`, `/sizes`, `/colors`, `/seasons`, `/collections`, `/products/admin`, `/api/providers`, `/api/admin/reviews`) → todos responden `200 OK`.
- `cd frontend; npx tsc --noEmit --skipLibCheck` → 0 errores.
- `cd frontend; npm run build` → 0 errores y 0 warnings.
