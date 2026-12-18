import { ApiResponse } from '../../../core/models/api.model';

export type FitFeedback = 'tight' | 'true_to_size' | 'loose';

export interface FitSummary {
  tight_count: number;
  true_to_size_count: number;
  loose_count: number;
  tight_percentage: number;
  true_to_size_percentage: number;
  loose_percentage: number;
  total_fit_responses: number;
  predominant_fit: FitFeedback | null;
}

export interface ProductReviewPublic {
  id: string;
  user_name: string;
  rating: number;
  fit_feedback: FitFeedback | null;
  comment: string | null;
  created_at: string;
}

export interface ProductReputationSummary {
  product_id: string;
  average_rating: number;
  total_reviews: number;
  fit_summary: FitSummary;
}

export interface ProductReviewsPayload {
  product_id: string;
  average_rating: number;
  total_reviews: number;
  fit_summary: FitSummary;
  reviews: ProductReviewPublic[];
}

export interface ProductReviewCreateRequest {
  rating: number;
  fit_feedback?: FitFeedback | null;
  comment?: string | null;
}

export interface ProductReviewCreated {
  id: string;
  tenant_id: string;
  product_id: string;
  user_id: string;
  user_name: string;
  rating: number;
  fit_feedback: FitFeedback | null;
  comment: string | null;
  is_visible: boolean;
  created_at: string;
}

export interface ProductReviewCreateResult {
  review: ProductReviewCreated;
  summary: ProductReputationSummary;
}

export interface AdminProductReview {
  id: string;
  tenant_id: string;
  product_id: string;
  product_name: string;
  user_id: string;
  user_name: string;
  rating: number;
  fit_feedback: FitFeedback | null;
  comment: string | null;
  is_visible: boolean;
  moderation_reason: string | null;
  moderated_by: string | null;
  moderated_by_name: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface ProductReviewMetricByProduct {
  product_id: string;
  product_name: string;
  total_reviews: number;
  visible_reviews: number;
  hidden_reviews: number;
  average_rating: number;
}

export interface AdminReviewsMetrics {
  total_reviews: number;
  visible_reviews: number;
  hidden_reviews: number;
  average_rating: number;
  by_product: ProductReviewMetricByProduct[];
}

export interface AdminReviewsPayload {
  metrics: AdminReviewsMetrics;
  reviews: AdminProductReview[];
}

export interface AdminReviewsFilter {
  product_id?: string | null;
  rating?: number | null;
  min_rating?: number | null;
  max_rating?: number | null;
  is_visible?: boolean | null;
}

export type ProductReviewsApiResponse = ApiResponse<ProductReviewsPayload>;
export type CreateProductReviewApiResponse = ApiResponse<ProductReviewCreateResult>;
export type AdminReviewsApiResponse = ApiResponse<AdminReviewsPayload>;
export type ModerateReviewApiResponse = ApiResponse<AdminProductReview>;
