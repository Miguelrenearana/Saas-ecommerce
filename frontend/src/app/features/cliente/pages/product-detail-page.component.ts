import { CommonModule } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { NgIcon, provideIcons } from '@ng-icons/core';
import { lucideShoppingCart } from '@ng-icons/lucide';

import { toast } from '@spartan-ng/brain/sonner';

import { HlmBadgeImports } from '../../../components/badge/src';
import { HlmButton } from '../../../components/button/src';
import { HlmCardImports } from '../../../components/card/src';
import { getErrorMessage } from '../../../core/utils/http-error.util';
import { requestWithToast } from '../../../core/utils/request-toast.util';
import {
  BranchStockItem,
  CatalogNameItem,
  CatalogProduct,
  CatalogProductVariant,
  VariantMultiBranchAvailability,
} from '../../shared/models/catalog.model';
import {
  FitFeedback,
  ProductReviewsPayload,
} from '../../shared/models/review.model';
import { CatalogApiService } from '../../shared/services/catalog-api.service';
import { CartApiService } from '../../shared/services/cart-api.service';
import { ChatbotUiService } from '../../shared/services/chatbot-ui.service';
import { ReviewApiService } from '../../shared/services/review-api.service';
import { VirtualTryOnComponent } from '../../shared/components/virtual-try-on.component';
import { DetectorRopaComponent } from '../../shared/components/detector-ropa.component';
import { DetectorMediapipeComponent } from '../../shared/components/detector-mediapipe.component';

@Component({
  selector: 'app-product-detail-page',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    RouterLink,
    NgIcon,
    HlmButton,
    VirtualTryOnComponent,
    DetectorRopaComponent,
    DetectorMediapipeComponent,
    ...HlmBadgeImports,
    ...HlmCardImports,
  ],
  providers: [provideIcons({ lucideShoppingCart })],
  templateUrl: './product-detail-page.component.html',
})
export class ProductDetailPageComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly api = inject(CatalogApiService);
  private readonly cartApi = inject(CartApiService);
  private readonly chatbotUi = inject(ChatbotUiService);
  private readonly reviewApi = inject(ReviewApiService);

  protected readonly product = signal<CatalogProduct | null>(null);
  protected readonly sizes = signal<CatalogNameItem[]>([]);
  protected readonly colors = signal<CatalogNameItem[]>([]);
  protected readonly selectedVariantId = signal<string | null>(null);
  protected readonly loading = signal(true);
  protected readonly addingToCart = signal(false);
  protected readonly origin = signal('/app/cliente');
  protected readonly selectedQuantity = signal(1);
  protected readonly showAvailabilityModal = signal(false);
  protected readonly loadingAvailability = signal(false);
  protected readonly availabilityData = signal<VariantMultiBranchAvailability | null>(null);

  // Estado de Reseñas y Reputación (CU26)
  protected readonly reviewsData = signal<ProductReviewsPayload | null>(null);
  protected readonly loadingReviews = signal(false);
  protected readonly showReviewForm = signal(false);
  protected readonly submittingReview = signal(false);
  protected readonly reviewRating = signal<number>(0);
  protected readonly hoverRating = signal<number>(0);
  protected readonly reviewFitFeedback = signal<FitFeedback | null>(null);
  protected readonly reviewComment = signal<string>('');
  protected readonly starScale = [1, 2, 3, 4, 5];
  protected readonly fitOptions: Array<{ value: FitFeedback; label: string }> = [
    { value: 'tight', label: 'Ajustado' },
    { value: 'true_to_size', label: 'Fiel a la talla' },
    { value: 'loose', label: 'Holgado' },
  ];

  protected readonly canSubmitReview = computed(() => {
    const rating = this.reviewRating();
    const commentLen = this.reviewComment().length;
    return !this.submittingReview() && rating >= 1 && rating <= 5 && commentLen <= 500;
  });

  constructor() {
    this.chatbotUi.requestClose();
    void this.loadProduct();
  }

  protected variants(): CatalogProductVariant[] {
    return this.product()?.variants ?? [];
  }

  protected selectedVariant(): CatalogProductVariant | null {
    const variants = this.variants();
    return variants.find((variant) => variant.id === this.selectedVariantId()) ?? variants[0] ?? null;
  }

  protected selectVariant(variantId: string): void {
    this.selectedVariantId.set(variantId);
  }

  protected incrementQuantity(): void {
    this.selectedQuantity.update((q) => Math.min(q + 1, 99));
  }

  protected decrementQuantity(): void {
    this.selectedQuantity.update((q) => Math.max(q - 1, 1));
  }

  protected async addToCart(): Promise<void> {
    const variant = this.selectedVariant();
    if (!variant) {
      toast.error('Selecciona una variante primero');
      return;
    }
    this.addingToCart.set(true);
    try {
      const query = this.route.snapshot.queryParamMap;
      const branchId = query.get('branch_id') ?? undefined;
      await requestWithToast(
        this.cartApi.addItem({
          variant_id: variant.id,
          branch_id: branchId,
          quantity: this.selectedQuantity(),
        }),
        {
          loading: 'Agregando al carrito...',
          success: 'Producto agregado al carrito.',
          error: 'No se pudo agregar al carrito.',
        },
      );
    } catch {
      // Toast gestionado por requestWithToast
    } finally {
      this.addingToCart.set(false);
    }
  }

  protected variantLabel(variant: CatalogProductVariant): string {
    const size = this.sizes().find((item) => item.id === variant.size_id)?.name ?? 'Sin talla';
    const color = this.colors().find((item) => item.id === variant.color_id)?.name ?? 'Sin color';
    return `${size} / ${color}`;
  }

  protected async openAvailabilityModal(): Promise<void> {
    const variant = this.selectedVariant();
    if (!variant) {
      toast.error('Selecciona una variante primero');
      return;
    }
    this.showAvailabilityModal.set(true);
    this.loadingAvailability.set(true);
    try {
      const resp = await firstValueFrom(this.api.getVariantMultiBranchAvailability(variant.id));
      this.availabilityData.set(resp.data ?? null);
    } catch (error) {
      toast.error(getErrorMessage(error, 'No se pudo consultar la disponibilidad en sucursales.'));
    } finally {
      this.loadingAvailability.set(false);
    }
  }

  protected closeAvailabilityModal(): void {
    this.showAvailabilityModal.set(false);
  }

  protected getStockStatus(available: number): { label: string; bgClass: string; textClass: string; borderClass: string } {
    if (available > 5) {
      return {
        label: `Disponible (${available} unid.)`,
        bgClass: 'bg-emerald-50',
        textClass: 'text-emerald-700',
        borderClass: 'border-emerald-200',
      };
    }
    if (available > 0) {
      return {
        label: `Últimas ${available} unid.`,
        bgClass: 'bg-amber-50',
        textClass: 'text-amber-700',
        borderClass: 'border-amber-200',
      };
    }
    return {
      label: 'Sin stock en tienda',
      bgClass: 'bg-slate-100',
      textClass: 'text-slate-500',
      borderClass: 'border-slate-200',
    };
  }

  protected goBack(): void {
    void this.router.navigateByUrl(this.origin());
  }

  protected toggleReviewForm(): void {
    this.showReviewForm.update((open) => !open);
  }

  protected selectReviewRating(star: number): void {
    this.reviewRating.set(star);
  }

  protected setHoverRating(star: number): void {
    this.hoverRating.set(star);
  }

  protected selectFitFeedback(value: FitFeedback): void {
    this.reviewFitFeedback.update((current) => (current === value ? null : value));
  }

  protected roundRating(value: number): number {
    return Math.round(value);
  }

  protected fitLabel(fit: FitFeedback | null | undefined): string {
    if (fit === 'tight') return 'Ajustado';
    if (fit === 'true_to_size') return 'Fiel a la talla';
    if (fit === 'loose') return 'Holgado';
    return 'Sin especificar';
  }

  protected fitBadgeClass(fit: FitFeedback | null | undefined): string {
    if (fit === 'tight') return 'bg-amber-50 text-amber-800 border-amber-200';
    if (fit === 'true_to_size') return 'bg-emerald-50 text-emerald-800 border-emerald-200';
    if (fit === 'loose') return 'bg-sky-50 text-sky-800 border-sky-200';
    return 'bg-slate-100 text-slate-600 border-slate-200';
  }

  protected async submitReview(): Promise<void> {
    const currentProduct = this.product();
    if (!currentProduct || !this.canSubmitReview()) {
      return;
    }

    this.submittingReview.set(true);
    try {
      const res = await firstValueFrom(
        this.reviewApi.createReview(currentProduct.id, {
          rating: this.reviewRating(),
          fit_feedback: this.reviewFitFeedback(),
          comment: this.reviewComment().trim() || null,
        }),
      );

      toast.success(res.message || 'Reseña publicada exitosamente.');

      if (res.data) {
        const created = res.data.review;
        const summary = res.data.summary;
        const existingReviews = this.reviewsData()?.reviews ?? [];
        this.reviewsData.set({
          product_id: summary.product_id,
          average_rating: summary.average_rating,
          total_reviews: summary.total_reviews,
          fit_summary: summary.fit_summary,
          reviews: [
            {
              id: created.id,
              user_name: created.user_name,
              rating: created.rating,
              fit_feedback: created.fit_feedback,
              comment: created.comment,
              created_at: created.created_at,
            },
            ...existingReviews,
          ],
        });
      } else {
        await this.loadReviews(currentProduct.id);
      }

      this.reviewRating.set(0);
      this.hoverRating.set(0);
      this.reviewFitFeedback.set(null);
      this.reviewComment.set('');
      this.showReviewForm.set(false);
    } catch (error) {
      toast.error(getErrorMessage(error, 'No se pudo publicar tu reseña.'));
    } finally {
      this.submittingReview.set(false);
    }
  }

  private async loadReviews(productId: string): Promise<void> {
    this.loadingReviews.set(true);
    try {
      const res = await firstValueFrom(this.reviewApi.getProductReviews(productId));
      this.reviewsData.set(res.data ?? null);
    } catch {
      this.reviewsData.set(null);
    } finally {
      this.loadingReviews.set(false);
    }
  }

  private async loadProduct(): Promise<void> {
    try {
      const productId = this.route.snapshot.paramMap.get('productId');
      if (!productId) throw new Error('Producto inválido');

      const query = this.route.snapshot.queryParamMap;
      const from = query.get('from');
      this.origin.set(from === 'reservations' ? '/app/cliente/reservations' : from === 'catalog' ? '/app/cliente/catalog' : '/app/cliente');
      const [productResponse, sizes, colors] = await Promise.all([
        firstValueFrom(this.api.getProduct(productId, query.get('branch_id') ?? undefined)),
        firstValueFrom(this.api.listSizes()),
        firstValueFrom(this.api.listColors()),
      ]);
      this.product.set(productResponse.data ?? null);
      this.selectedVariantId.set(productResponse.data?.variants?.[0]?.id ?? null);
      this.sizes.set(sizes.data ?? []);
      this.colors.set(colors.data ?? []);
      void this.loadReviews(productId);
    } catch (error) {
      toast.error(getErrorMessage(error, 'No se pudo cargar el producto.'));
    } finally {
      this.loading.set(false);
    }
  }
}
