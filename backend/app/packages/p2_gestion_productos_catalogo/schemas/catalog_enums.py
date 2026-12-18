from enum import Enum


class ProductStatusEnum(str, Enum):
    pending = "pending"
    active = "active"
    inactive = "inactive"


class FitFeedbackEnum(str, Enum):
    tight = "tight"
    true_to_size = "true_to_size"
    loose = "loose"
