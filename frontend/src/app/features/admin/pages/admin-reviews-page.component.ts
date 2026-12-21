import { CommonModule } from '@angular/common';
import { Component, Input, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { toast } from '@spartan-ng/brain/sonner';

import { HlmButton } from '../../../components/button/src';
import { HlmTable } from '../../../components/table/src';
import { getErrorMessage } from '../../../core/utils/http-error.util';
import { ModalFormularioComponent } from '../../shared/components/modal';
import { CatalogProduct } from '../../shared/models/catalog.model';
import {
  AdminProductReview,
  AdminReviewsMetrics,
  FitFeedback,
} from '../../shared/models/review.model';
import { CatalogApiService } from '../../shared/services/catalog-api.service';
import { ReviewApiService } from '../../shared/services/review-api.service';

@Component({
  selector: 'app-admin-reviews-page',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    HlmButton,
    HlmTable,
    ModalFormularioComponent,
  ],
  templateUrl: './admin-reviews-page.component.html',
})
export class AdminReviewsPageComponent implements OnInit {
  private readonly reviewApi = inject(ReviewApiService);
  private readonly catalogApi = inject(CatalogApiService);

  @Input() embedded = false;

  /**
   * Lista opcional de prendas inyectada desde el contenedor de Catálogo;
   * si el componente se abre de forma independiente (/app/admin/reviews), las carga automáticamente.
   */
  @Input() set products(value: CatalogProduct[] | null | undefined) {
    if (Array.isArray(value) && value.length > 0) {
      this.availableProducts.set(value);
    }
  }

  protected readonly availableProducts = signal<CatalogProduct[]>([]);
  protected readonly reviews = signal<AdminProductReview[]>([]);
  protected readonly metrics = signal<AdminReviewsMetrics | null>(null);
  protected readonly loading = signal(false);
  protected readonly actionInProgressId = signal<string | null>(null);

  // Filtros
  protected readonly selectedProductId = signal<string>('all');
  protected readonly selectedRating = signal<string>('all');
  protected readonly selectedVisibility = signal<'all' | 'visible' | 'hidden'>('all');

  // Modal de Ocultamiento / Moderación (RN-21)
  protected readonly hideModalOpen = signal(false);
  protected readonly moderatingReview = signal<AdminProductReview | null>(null);
  protected readonly moderationReason = signal<string>('');
  protected readonly savingModeration = signal(false);

  protected readonly starScale = [1, 2, 3, 4, 5];

  ngOnInit(): void {
    void this.initialize();
  }

  private async initialize(): Promise<void> {
    if (this.availableProducts().length === 0) {
      try {
        const res = await firstValueFrom(this.catalogApi.listAdminProducts());
        this.availableProducts.set(res.data ?? []);
      } catch {
        // Silencioso; el filtro de prendas simplemente quedará vacío si falla
      }
    }
    await this.loadReviews();
  }

  protected async loadReviews(): Promise<void> {
    this.loading.set(true);
    try {
      const productFilter = this.selectedProductId();
      const ratingFilter = this.selectedRating();
      const visFilter = this.selectedVisibility();

      const res = await firstValueFrom(
        this.reviewApi.listTenantReviews({
          product_id: productFilter !== 'all' ? productFilter : null,
          rating: ratingFilter !== 'all' ? Number(ratingFilter) : null,
          is_visible:
            visFilter === 'all' ? null : visFilter === 'visible',
        }),
      );

      this.reviews.set(res.data?.reviews ?? []);
      this.metrics.set(res.data?.metrics ?? null);
    } catch (error) {
      toast.error(getErrorMessage(error, 'No se pudieron cargar las reseñas del catálogo.'));
    } finally {
      this.loading.set(false);
    }
  }

  protected onProductFilterChange(value: string): void {
    this.selectedProductId.set(value);
    void this.loadReviews();
  }

  protected onRatingFilterChange(value: string): void {
    this.selectedRating.set(value);
    void this.loadReviews();
  }

  protected onVisibilityFilterChange(value: string): void {
    this.selectedVisibility.set(value as 'all' | 'visible' | 'hidden');
    void this.loadReviews();
  }

  protected resetFilters(): void {
    this.selectedProductId.set('all');
    this.selectedRating.set('all');
    this.selectedVisibility.set('all');
    void this.loadReviews();
  }

  protected hasActiveFilters(): boolean {
    return (
      this.selectedProductId() !== 'all' ||
      this.selectedRating() !== 'all' ||
      this.selectedVisibility() !== 'all'
    );
  }

  protected openHideModal(review: AdminProductReview): void {
    this.moderatingReview.set(review);
    this.moderationReason.set(review.moderation_reason ?? '');
    this.hideModalOpen.set(true);
  }

  protected closeHideModal(): void {
    this.hideModalOpen.set(false);
    this.moderatingReview.set(null);
    this.moderationReason.set('');
  }

  protected async confirmHideReview(): Promise<void> {
    const target = this.moderatingReview();
    if (!target) return;

    this.savingModeration.set(true);
    this.actionInProgressId.set(target.id);
    try {
      const res = await firstValueFrom(
        this.reviewApi.toggleVisibility(target.id, false, this.moderationReason()),
      );
      toast.success(res.message || 'Reseña ocultada exitosamente.');
      this.closeHideModal();
      await this.loadReviews();
    } catch (error) {
      toast.error(getErrorMessage(error, 'No se pudo ocultar la reseña.'));
    } finally {
      this.savingModeration.set(false);
      this.actionInProgressId.set(null);
    }
  }

  protected async restoreReview(review: AdminProductReview): Promise<void> {
    this.actionInProgressId.set(review.id);
    try {
      const res = await firstValueFrom(
        this.reviewApi.toggleVisibility(review.id, true, null),
      );
      toast.success(res.message || 'Reseña restaurada exitosamente.');
      await this.loadReviews();
    } catch (error) {
      toast.error(getErrorMessage(error, 'No se pudo restaurar la reseña.'));
    } finally {
      this.actionInProgressId.set(null);
    }
  }

  protected fitLabel(fit: FitFeedback | null | undefined): string {
    if (fit === 'tight') return 'Ajustado';
    if (fit === 'true_to_size') return 'Fiel a la talla';
    if (fit === 'loose') return 'Holgado';
    return '—';
  }

  protected fitBadgeClass(fit: FitFeedback | null | undefined): string {
    if (fit === 'tight') return 'bg-amber-50 text-amber-800 border-amber-200';
    if (fit === 'true_to_size') return 'bg-emerald-50 text-emerald-800 border-emerald-200';
    if (fit === 'loose') return 'bg-sky-50 text-sky-800 border-sky-200';
    return 'bg-slate-100 text-slate-500 border-slate-200';
  }
}
