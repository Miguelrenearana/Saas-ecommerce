import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

try:
    from backend.main import app
except ModuleNotFoundError:
    from main import app

from app.auth.jwt import create_access_token
from app.auth.hash import hash_password
from app.core.database import SessionLocal
from app.packages.p0_saas_plataforma.models.company import Company
from app.packages.p1_gestion_usuarios_acceso.models.branch import Branch
from app.packages.p1_gestion_usuarios_acceso.models.user import User
from app.packages.p1_gestion_usuarios_acceso.schemas.enums import GenderEnum, RolEnum
from app.packages.p2_gestion_productos_catalogo.models.category import Category
from app.packages.p2_gestion_productos_catalogo.models.color import Color
from app.packages.p2_gestion_productos_catalogo.models.product import Product
from app.packages.p2_gestion_productos_catalogo.models.product_review import ProductReview
from app.packages.p2_gestion_productos_catalogo.models.product_variant import ProductVariant
from app.packages.p2_gestion_productos_catalogo.models.size import Size
from app.packages.p2_gestion_productos_catalogo.schemas.catalog_enums import ProductStatusEnum
from app.packages.p4_gestion_compras_reservas.models.order import Order
from app.packages.p4_gestion_compras_reservas.models.order_item import OrderItem
from app.packages.p4_gestion_compras_reservas.schemas.order_schema import (
    OrderStatusEnum,
    PaymentMethodEnum,
    PaymentStatusEnum,
)
from app.packages.p5_gestion_ventas_pos.models.sale import Sale
from app.packages.p5_gestion_ventas_pos.models.sale_item import SaleItem
from app.packages.p5_gestion_ventas_pos.schemas.sales_schema import SaleStatusEnum


client = TestClient(app)


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        {
            "sub": str(user.id),
            "rol": user.rol.value,
            "tenant_id": str(user.tenant_id) if user.tenant_id else None,
        }
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def reviews_fixture():
    """
    Crea un escenario aislado y reproducible con dos empresas (Tenant A y Tenant B),
    una prenda en Tenant A, un cliente con orden pagada, un cliente con venta POS completada,
    un cliente sin compra, y administradores de Tenant A y Tenant B.
    Al finalizar el módulo elimina todos los registros sintéticos creados.
    """
    db = SessionLocal()
    suffix = uuid.uuid4().hex[:8]

    created_ids = {
        "order_item_ids": [],
        "order_ids": [],
        "sale_item_ids": [],
        "sale_ids": [],
        "review_product_ids": [],
        "variant_ids": [],
        "product_ids": [],
        "user_ids": [],
        "branch_ids": [],
        "company_ids": [],
        "category_ids": [],
        "size_ids": [],
        "color_ids": [],
    }

    try:
        # 1. Dos tenants independientes (RNF-02)
        company_a = Company(
            name=f"Boutique Reviews A {suffix}",
            business_name=f"Boutique Reviews A S.R.L. {suffix}",
            nit_rut=f"NIT-A-{suffix}",
            subdomain=f"reviews-a-{suffix}",
            email=f"contacto-a-{suffix}@fashionstore.test",
            status="ACTIVO",
        )
        company_b = Company(
            name=f"Boutique Reviews B {suffix}",
            business_name=f"Boutique Reviews B S.R.L. {suffix}",
            nit_rut=f"NIT-B-{suffix}",
            subdomain=f"reviews-b-{suffix}",
            email=f"contacto-b-{suffix}@fashionstore.test",
            status="ACTIVO",
        )
        db.add_all([company_a, company_b])
        db.flush()
        created_ids["company_ids"].extend([company_a.id, company_b.id])

        # Sucursal para Tenant A (requerida por Sale)
        branch_a = Branch(
            tenant_id=company_a.id,
            name=f"Sucursal Central {suffix}",
            city="Santa Cruz",
            address="Av. Prueba 123",
            is_active=True,
        )
        db.add(branch_a)
        db.flush()
        created_ids["branch_ids"].append(branch_a.id)

        # 2. Catálogo base (categoría, talla, color, producto y variante en Tenant A)
        category = Category(name=f"CatRev_{suffix}")
        size = Size(name=f"SZ_{suffix[:4]}")
        color = Color(name=f"ColRev_{suffix}", hex_code="#111111")
        db.add_all([category, size, color])
        db.flush()
        created_ids["category_ids"].append(category.id)
        created_ids["size_ids"].append(size.id)
        created_ids["color_ids"].append(color.id)

        product_a = Product(
            name=f"Chaqueta Cuero {suffix}",
            description="Prenda de prueba para reseñas verificadas CU26/CU27",
            tenant_id=company_a.id,
            category_id=category.id,
        )
        db.add(product_a)
        db.flush()
        created_ids["product_ids"].append(product_a.id)
        created_ids["review_product_ids"].append(product_a.id)

        variant_a = ProductVariant(
            product_id=product_a.id,
            size_id=size.id,
            color_id=color.id,
            sku=f"SKU-REV-{suffix}",
            price=Decimal("250.00"),
            status=ProductStatusEnum.active,
        )
        db.add(variant_a)
        db.flush()
        created_ids["variant_ids"].append(variant_a.id)

        # 3. Usuarios:
        # - buyer_order_user: cliente de Tenant A con orden pagada (payment_status='paid')
        # - buyer_sale_user: cliente de Tenant A con venta POS completada (status='completed')
        # - non_buyer_user: cliente de Tenant A SIN compras
        # - admin_a: administrador de Tenant A
        # - admin_b: administrador de Tenant B
        pw_hash = hash_password("Tiendafashion123!")

        buyer_order_user = User(
            name="Lucía Compradora Online",
            email=f"buyer.order.{suffix}@fashionstore.test",
            hashed_password=pw_hash,
            gender=GenderEnum.femenino,
            rol=RolEnum.cliente,
            tenant_id=company_a.id,
            is_active=True,
        )
        buyer_sale_user = User(
            name="Carlos Comprador POS",
            email=f"buyer.sale.{suffix}@fashionstore.test",
            hashed_password=pw_hash,
            gender=GenderEnum.masculino,
            rol=RolEnum.cliente,
            tenant_id=company_a.id,
            is_active=True,
        )
        non_buyer_user = User(
            name="Marcos Sin Compra",
            email=f"nonbuyer.{suffix}@fashionstore.test",
            hashed_password=pw_hash,
            gender=GenderEnum.masculino,
            rol=RolEnum.cliente,
            tenant_id=company_a.id,
            is_active=True,
        )
        admin_a = User(
            name="Admin Empresa A",
            email=f"admin.a.{suffix}@fashionstore.test",
            hashed_password=pw_hash,
            gender=GenderEnum.femenino,
            rol=RolEnum.administrador,
            tenant_id=company_a.id,
            is_active=True,
        )
        admin_b = User(
            name="Admin Empresa B",
            email=f"admin.b.{suffix}@fashionstore.test",
            hashed_password=pw_hash,
            gender=GenderEnum.masculino,
            rol=RolEnum.administrador,
            tenant_id=company_b.id,
            is_active=True,
        )
        db.add_all([buyer_order_user, buyer_sale_user, non_buyer_user, admin_a, admin_b])
        db.flush()
        created_ids["user_ids"].extend(
            [buyer_order_user.id, buyer_sale_user.id, non_buyer_user.id, admin_a.id, admin_b.id]
        )

        # 4. Orden pagada (RN-19 vía orders)
        paid_order = Order(
            tenant_id=company_a.id,
            user_id=buyer_order_user.id,
            status=OrderStatusEnum.paid,
            payment_method=PaymentMethodEnum.stripe,
            payment_status=PaymentStatusEnum.paid,
            subtotal=Decimal("250.00"),
            discount_amount=Decimal("0.00"),
            total_amount=Decimal("250.00"),
            currency="bob",
        )
        db.add(paid_order)
        db.flush()
        created_ids["order_ids"].append(paid_order.id)

        paid_order_item = OrderItem(
            tenant_id=company_a.id,
            order_id=paid_order.id,
            variant_id=variant_a.id,
            quantity=1,
            unit_price=Decimal("250.00"),
            line_total=Decimal("250.00"),
            product_id=product_a.id,
            product_name=product_a.name,
            variant_sku=variant_a.sku,
            size_id=size.id,
            color_id=color.id,
        )
        db.add(paid_order_item)
        db.flush()
        created_ids["order_item_ids"].append(paid_order_item.id)

        # 5. Venta POS completada (RN-19 vía sales)
        completed_sale = Sale(
            tenant_id=company_a.id,
            branch_id=branch_a.id,
            user_id=buyer_sale_user.id,
            status=SaleStatusEnum.completed,
            payment_method=PaymentMethodEnum.cash,
            payment_status=PaymentStatusEnum.paid,
            subtotal=Decimal("250.00"),
            discount_amount=Decimal("0.00"),
            total_amount=Decimal("250.00"),
            currency="bob",
        )
        db.add(completed_sale)
        db.flush()
        created_ids["sale_ids"].append(completed_sale.id)

        completed_sale_item = SaleItem(
            tenant_id=company_a.id,
            sale_id=completed_sale.id,
            variant_id=variant_a.id,
            quantity=1,
            unit_price=Decimal("250.00"),
            line_total=Decimal("250.00"),
            product_id=product_a.id,
            product_name=product_a.name,
            variant_sku=variant_a.sku,
            size_id=size.id,
            color_id=color.id,
        )
        db.add(completed_sale_item)
        db.flush()
        created_ids["sale_item_ids"].append(completed_sale_item.id)

        db.commit()

        yield {
            "tenant_a_id": str(company_a.id),
            "tenant_b_id": str(company_b.id),
            "product_a_id": str(product_a.id),
            "product_a_name": product_a.name,
            "buyer_order_headers": _auth_header(buyer_order_user),
            "buyer_sale_headers": _auth_header(buyer_sale_user),
            "non_buyer_headers": _auth_header(non_buyer_user),
            "admin_a_headers": _auth_header(admin_a),
            "admin_b_headers": _auth_header(admin_b),
            "admin_a_id": str(admin_a.id),
        }
    finally:
        # Limpieza ordenada respetando FKs (ON DELETE RESTRICT)
        try:
            db.rollback()
            if created_ids["review_product_ids"]:
                db.query(ProductReview).filter(
                    ProductReview.product_id.in_(created_ids["review_product_ids"])
                ).delete(synchronize_session=False)
            if created_ids["order_item_ids"]:
                db.query(OrderItem).filter(
                    OrderItem.id.in_(created_ids["order_item_ids"])
                ).delete(synchronize_session=False)
            if created_ids["order_ids"]:
                db.query(Order).filter(Order.id.in_(created_ids["order_ids"])).delete(
                    synchronize_session=False
                )
            if created_ids["sale_item_ids"]:
                db.query(SaleItem).filter(
                    SaleItem.id.in_(created_ids["sale_item_ids"])
                ).delete(synchronize_session=False)
            if created_ids["sale_ids"]:
                db.query(Sale).filter(Sale.id.in_(created_ids["sale_ids"])).delete(
                    synchronize_session=False
                )
            if created_ids["variant_ids"]:
                db.query(ProductVariant).filter(
                    ProductVariant.id.in_(created_ids["variant_ids"])
                ).delete(synchronize_session=False)
            if created_ids["product_ids"]:
                db.query(Product).filter(Product.id.in_(created_ids["product_ids"])).delete(
                    synchronize_session=False
                )
            if created_ids["user_ids"]:
                db.query(User).filter(User.id.in_(created_ids["user_ids"])).delete(
                    synchronize_session=False
                )
            if created_ids["branch_ids"]:
                db.query(Branch).filter(Branch.id.in_(created_ids["branch_ids"])).delete(
                    synchronize_session=False
                )
            if created_ids["company_ids"]:
                db.query(Company).filter(Company.id.in_(created_ids["company_ids"])).delete(
                    synchronize_session=False
                )
            if created_ids["category_ids"]:
                db.query(Category).filter(Category.id.in_(created_ids["category_ids"])).delete(
                    synchronize_session=False
                )
            if created_ids["size_ids"]:
                db.query(Size).filter(Size.id.in_(created_ids["size_ids"])).delete(
                    synchronize_session=False
                )
            if created_ids["color_ids"]:
                db.query(Color).filter(Color.id.in_(created_ids["color_ids"])).delete(
                    synchronize_session=False
                )
            db.commit()
        finally:
            db.close()


class TestProductReviewsCU26CU27:
    """
    Suite automatizada para:
    - CU26: Publicar Reseña y Calificación de Prenda Comprada (RN-19, RN-20)
    - CU27: Moderar Reseñas y Consultar Reputación de Prendas (RN-21, RNF-02)
    """

    created_review_id: str | None = None

    def test_cp_cu26_01_sunny_day_publish_review_and_reputation_summary(self, reviews_fixture):
        product_id = reviews_fixture["product_a_id"]
        headers = reviews_fixture["buyer_order_headers"]

        # 1. Publicar reseña con orden pagada (rating=5, fit_feedback='true_to_size')
        resp = client.post(
            f"/api/products/{product_id}/reviews",
            headers=headers,
            json={
                "rating": 5,
                "fit_feedback": "true_to_size",
                "comment": "Excelente calidad de confección y la talla calza exactamente como esperaba.",
            },
        )
        assert resp.status_code == 201, resp.text
        body = resp.json()
        assert body["statusCode"] == 201
        assert "message" in body

        review_data = body["data"]["review"]
        summary_data = body["data"]["summary"]
        assert review_data["rating"] == 5
        assert review_data["fit_feedback"] == "true_to_size"
        assert review_data["is_visible"] is True
        assert summary_data["average_rating"] == 5.0
        assert summary_data["total_reviews"] == 1
        assert summary_data["fit_summary"]["predominant_fit"] == "true_to_size"
        assert summary_data["fit_summary"]["true_to_size_count"] == 1

        TestProductReviewsCU26CU27.created_review_id = review_data["id"]

        # 2. Verificar persistencia en PostgreSQL
        db = SessionLocal()
        try:
            persisted = (
                db.query(ProductReview)
                .filter(ProductReview.id == uuid.UUID(review_data["id"]))
                .first()
            )
            assert persisted is not None
            assert persisted.is_visible is True
            assert persisted.rating == 5
        finally:
            db.close()

        # 3. Verificar GET público reflejando el promedio y la reseña
        pub_resp = client.get(
            f"/api/products/{product_id}/reviews",
            headers=headers,
        )
        assert pub_resp.status_code == 200, pub_resp.text
        pub_data = pub_resp.json()["data"]
        assert pub_data["average_rating"] == 5.0
        assert pub_data["total_reviews"] == 1
        assert pub_data["fit_summary"]["predominant_fit"] == "true_to_size"
        assert len(pub_data["reviews"]) == 1
        assert pub_data["reviews"][0]["id"] == review_data["id"]
        assert pub_data["reviews"][0]["user_name"] == "Lucía Compradora Online"

    def test_cp_cu26_02_rainy_day_unverified_duplicate_and_invalid_range(self, reviews_fixture):
        product_id = reviews_fixture["product_a_id"]

        # A. Cliente sin compra previa -> 403 Forbidden (RN-19)
        no_buy_resp = client.post(
            f"/api/products/{product_id}/reviews",
            headers=reviews_fixture["non_buyer_headers"],
            json={
                "rating": 4,
                "fit_feedback": "loose",
                "comment": "Nunca la compré pero quiero opinar.",
            },
        )
        assert no_buy_resp.status_code == 403, no_buy_resp.text
        assert "compra verificada" in no_buy_resp.json()["message"].lower()

        # B. Mismo cliente intenta enviar segunda reseña para la misma prenda -> 409 Conflict (RN-20)
        dup_resp = client.post(
            f"/api/products/{product_id}/reviews",
            headers=reviews_fixture["buyer_order_headers"],
            json={
                "rating": 4,
                "fit_feedback": "tight",
                "comment": "Segundo intento de reseña duplicada.",
            },
        )
        assert dup_resp.status_code == 409, dup_resp.text

        # C. Calificación fuera de rango (0 y 6) -> 422
        low_resp = client.post(
            f"/api/products/{product_id}/reviews",
            headers=reviews_fixture["buyer_sale_headers"],
            json={"rating": 0, "comment": "Calificación cero inválida"},
        )
        assert low_resp.status_code in (400, 422), low_resp.text

        high_resp = client.post(
            f"/api/products/{product_id}/reviews",
            headers=reviews_fixture["buyer_sale_headers"],
            json={"rating": 6, "comment": "Calificación seis inválida"},
        )
        assert high_resp.status_code in (400, 422), high_resp.text

        # D. Compra verificada vía venta POS completada también es aceptada (rating=3, calce='tight')
        pos_resp = client.post(
            f"/api/products/{product_id}/reviews",
            headers=reviews_fixture["buyer_sale_headers"],
            json={
                "rating": 3,
                "fit_feedback": "tight",
                "comment": "Compré en tienda física y queda un poco ajustada.",
            },
        )
        assert pos_resp.status_code == 201, pos_resp.text
        # Ahora el promedio entre 5 y 3 debe ser 4.0 con 2 reseñas visibles
        assert pos_resp.json()["data"]["summary"]["average_rating"] == 4.0
        assert pos_resp.json()["data"]["summary"]["total_reviews"] == 2

    def test_cp_cu27_01_sunny_day_hide_recalculate_and_restore(self, reviews_fixture):
        product_id = reviews_fixture["product_a_id"]
        review_id = TestProductReviewsCU26CU27.created_review_id
        assert review_id is not None

        admin_headers = reviews_fixture["admin_a_headers"]

        # 1. Admin oculta la reseña de calificación 5 con motivo "Lenguaje inapropiado"
        hide_resp = client.patch(
            f"/api/admin/reviews/{review_id}/visibility",
            headers=admin_headers,
            json={
                "is_visible": False,
                "moderation_reason": "Lenguaje inapropiado",
            },
        )
        assert hide_resp.status_code == 200, hide_resp.text
        hidden_data = hide_resp.json()["data"]
        assert hidden_data["is_visible"] is False
        assert hidden_data["moderation_reason"] == "Lenguaje inapropiado"
        assert hidden_data["moderated_by"] == reviews_fixture["admin_a_id"]
        assert hidden_data["updated_at"] is not None

        # 2. GET público excluye la reseña oculta y recalcula el promedio (solo queda la de rating=3)
        pub_after_hide = client.get(
            f"/api/products/{product_id}/reviews",
            headers=reviews_fixture["buyer_order_headers"],
        )
        assert pub_after_hide.status_code == 200
        pub_data = pub_after_hide.json()["data"]
        assert pub_data["total_reviews"] == 1
        assert pub_data["average_rating"] == 3.0
        assert all(r["id"] != review_id for r in pub_data["reviews"])

        # 3. GET admin lista ambas reseñas (1 visible, 1 oculta) con filtros y métricas
        admin_list = client.get(
            "/api/admin/reviews",
            headers=admin_headers,
            params={"product_id": product_id},
        )
        assert admin_list.status_code == 200, admin_list.text
        admin_data = admin_list.json()["data"]
        assert admin_data["metrics"]["total_reviews"] == 2
        assert admin_data["metrics"]["visible_reviews"] == 1
        assert admin_data["metrics"]["hidden_reviews"] == 1
        assert admin_data["metrics"]["average_rating"] == 3.0
        assert len(admin_data["reviews"]) == 2

        only_hidden = client.get(
            "/api/admin/reviews",
            headers=admin_headers,
            params={"is_visible": "false"},
        )
        assert only_hidden.status_code == 200
        assert len(only_hidden.json()["data"]["reviews"]) == 1
        assert only_hidden.json()["data"]["reviews"][0]["id"] == review_id

        # 4. Admin restaura la reseña -> is_visible = True y promedio vuelve a 4.0
        restore_resp = client.patch(
            f"/api/admin/reviews/{review_id}/visibility",
            headers=admin_headers,
            json={"is_visible": True},
        )
        assert restore_resp.status_code == 200, restore_resp.text
        restored_data = restore_resp.json()["data"]
        assert restored_data["is_visible"] is True
        assert restored_data["moderated_by"] == reviews_fixture["admin_a_id"]

        pub_after_restore = client.get(
            f"/api/products/{product_id}/reviews",
            headers=reviews_fixture["buyer_order_headers"],
        )
        assert pub_after_restore.status_code == 200
        restored_pub = pub_after_restore.json()["data"]
        assert restored_pub["total_reviews"] == 2
        assert restored_pub["average_rating"] == 4.0

    def test_cp_cu27_02_rainy_day_cross_tenant_moderation_denied(self, reviews_fixture):
        review_id = TestProductReviewsCU26CU27.created_review_id
        assert review_id is not None

        # Admin de Empresa B intenta moderar reseña perteneciente a Empresa A -> 404 (RNF-02)
        cross_patch = client.patch(
            f"/api/admin/reviews/{review_id}/visibility",
            headers=reviews_fixture["admin_b_headers"],
            json={
                "is_visible": False,
                "moderation_reason": "Intento cross-tenant no autorizado",
            },
        )
        assert cross_patch.status_code in (403, 404), cross_patch.text

        # Admin de Empresa B tampoco ve reseñas de Empresa A en su bandeja de moderación
        cross_list = client.get(
            "/api/admin/reviews",
            headers=reviews_fixture["admin_b_headers"],
        )
        assert cross_list.status_code == 200, cross_list.text
        assert all(r["id"] != review_id for r in cross_list.json()["data"]["reviews"])
