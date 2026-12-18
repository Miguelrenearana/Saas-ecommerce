import { Injectable, inject } from '@angular/core';

import { ApiService } from '../../../core/services/api.service';
import {
  AdminReviewsApiResponse,
  AdminReviewsFilter,
  CreateProductReviewApiResponse,
  ModerateReviewApiResponse,
  ProductReviewCreateRequest,
  ProductReviewsApiResponse,
} from '../models/review.model';

@Injectable({ providedIn: 'root' })
export class ReviewApiService {
  private readonly api = inject(ApiService);

  getProductReviews(productId: string) {
    return this.api.get<ProductReviewsApiResponse>(`/products/${productId}/reviews`);
  }

  createReview(productId: string, payload: ProductReviewCreateRequest) {
    return this.api.post<CreateProductReviewApiResponse>(`/products/${productId}/reviews`, payload);
  }

  listTenantReviews(filters?: AdminReviewsFilter) {
    const params = new URLSearchParams();
    if (filters?.product_id) {
      params.set('product_id', filters.product_id);
    }
    if (filters?.rating !== null && filters?.rating !== undefined) {
      params.set('rating', String(filters.rating));
    }
    if (filters?.min_rating !== null && filters?.min_rating !== undefined) {
      params.set('min_rating', String(filters.min_rating));
    }
    if (filters?.max_rating !== null && filters?.max_rating !== undefined) {
      params.set('max_rating', String(filters.max_rating));
    }
    if (filters?.is_visible !== null && filters?.is_visible !== undefined) {
      params.set('is_visible', String(filters.is_visible));
    }
    const query = params.toString();
    return this.api.get<AdminReviewsApiResponse>(`/admin/reviews${query ? `?${query}` : ''}`);
  }

  toggleVisibility(reviewId: string, isVisible: boolean, reason?: string | null) {
    return this.api.patch<ModerateReviewApiResponse>(`/admin/reviews/${reviewId}/visibility`, {
      is_visible: isVisible,
      moderation_reason: reason?.trim() ? reason.trim() : null,
    });
  }
}
