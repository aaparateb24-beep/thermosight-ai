from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Auth / Users ---
class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="engineer", pattern="^(administrator|engineer|researcher)$")
    department: Optional[str] = Field(default=None, max_length=120)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdateProfile(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    department: Optional[str] = Field(default=None, max_length=120)


class UserRoleUpdate(BaseModel):
    role: str = Field(pattern="^(administrator|engineer|researcher)$")
    is_active: Optional[bool] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str
    role: str
    department: Optional[str] = None
    is_active: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Equipment ---
class EquipmentCreate(BaseModel):
    asset_tag: str = Field(min_length=2, max_length=100)
    name: str = Field(min_length=2, max_length=255)
    category: str = Field(
        pattern="^(electric_motor|transformer|solar_panel|industrial_machinery|electrical_panel|other)$"
    )
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None
    location: str = Field(min_length=1, max_length=255)
    installation_date: Optional[date] = None
    inspection_frequency: Optional[str] = None
    description: Optional[str] = None
    notes: Optional[str] = None
    assigned_engineer_id: Optional[str] = None


class EquipmentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    category: Optional[str] = Field(
        default=None,
        pattern="^(electric_motor|transformer|solar_panel|industrial_machinery|electrical_panel|other)$",
    )
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None
    location: Optional[str] = None
    installation_date: Optional[date] = None
    inspection_frequency: Optional[str] = None
    description: Optional[str] = None
    notes: Optional[str] = None
    assigned_engineer_id: Optional[str] = None


class EquipmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    asset_tag: str
    name: str
    category: str
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None
    location: str
    installation_date: Optional[date] = None
    inspection_frequency: Optional[str] = None
    description: Optional[str] = None
    notes: Optional[str] = None
    assigned_engineer_id: Optional[str] = None
    assigned_engineer_name: Optional[str] = None
    inspection_count: int = 0
    latest_anomaly_status: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- Inspections ---
class InspectionCreate(BaseModel):
    equipment_id: str
    inspection_date: Optional[datetime] = None
    camera_device: Optional[str] = None
    environmental_conditions: Optional[str] = None
    operating_state: Optional[str] = None
    notes: Optional[str] = None


class InspectionUpdate(BaseModel):
    camera_device: Optional[str] = None
    environmental_conditions: Optional[str] = None
    operating_state: Optional[str] = None
    notes: Optional[str] = None
    review_status: Optional[str] = Field(
        default=None, pattern="^(pending_review|reviewed|escalated|closed)$"
    )


class ReviewCreate(BaseModel):
    status: str = Field(pattern="^(pending_review|reviewed|escalated|closed)$")
    notes: str = Field(min_length=2, max_length=4000)


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    inspection_id: str
    reviewer_id: Optional[str] = None
    reviewer_name: Optional[str] = None
    status: str
    notes: str
    created_at: datetime


class ThermalImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    inspection_id: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    sha256_hash: str
    width: int
    height: int
    channels: int
    image_format: str
    data_kind: str
    has_radiometric_data: bool
    exif_metadata: Optional[Dict[str, Any]] = None
    thermal_metadata: Optional[Dict[str, Any]] = None
    validation_status: str
    created_at: datetime


class InspectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    inspection_code: str
    equipment_id: str
    equipment_name: Optional[str] = None
    equipment_asset_tag: Optional[str] = None
    engineer_id: Optional[str] = None
    engineer_name: Optional[str] = None
    inspection_date: datetime
    processing_status: str
    anomaly_status: str
    review_status: str
    camera_device: Optional[str] = None
    environmental_conditions: Optional[str] = None
    operating_state: Optional[str] = None
    notes: Optional[str] = None
    primary_image_id: Optional[str] = None
    images: List[ThermalImageOut] = []
    created_at: datetime
    updated_at: datetime


# --- Image Processing ---
class ProcessingRequest(BaseModel):
    operation: str = Field(
        pattern="^(pipeline|gaussian_blur|median_blur|bilateral_filter|clahe|hist_eq|contrast_brightness|normalize|grayscale|resize|roi|hotspot_candidates)$"
    )
    parameters: Dict[str, Any] = Field(default_factory=dict)


class ProcessingJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    image_id: str
    operation: str
    parameters: Dict[str, Any]
    status: str
    has_output: bool = False
    has_overlay: bool = False
    result_summary: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    duration_ms: Optional[float] = None
    created_at: datetime


# --- Features ---
class ExtractedFeatureOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    inspection_id: str
    image_id: str
    statistical_features: Dict[str, Any]
    texture_features: Dict[str, Any]
    spatial_features: Dict[str, Any]
    flat_vector: Dict[str, float]
    histogram_bins: Optional[List[int]] = None
    notes: Optional[str] = None
    created_at: datetime


# --- Datasets & ML ---
class DemoDatasetCreate(BaseModel):
    name: str = Field(default="ThermoSight Synthetic Motor Demo", min_length=3, max_length=180)
    version: str = Field(default="1.0.0", min_length=1, max_length=40)
    samples_per_class: int = Field(default=36, ge=12, le=120)


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    version: str
    description: Optional[str] = None
    source: str
    license_info: str
    intended_purpose: Optional[str] = None
    is_synthetic: bool
    has_radiometric_temp: bool
    num_images: int
    class_distribution: Dict[str, int]
    dimension_summary: Optional[Dict[str, Any]] = None
    quality_report: Optional[Dict[str, Any]] = None
    split_strategy: str
    limitations: Optional[str] = None
    created_at: datetime


class TrainRequest(BaseModel):
    experiment_name: str = Field(min_length=2, max_length=200)
    dataset_id: str
    model_name: str = Field(min_length=2, max_length=200)
    model_type: str = Field(
        pattern="^(logistic_regression|random_forest|svm|gradient_boosting|isolation_forest|cnn_classifier|conv_autoencoder)$"
    )
    hyperparameters: Dict[str, Any] = Field(default_factory=dict)


class PredictRequest(BaseModel):
    model_version_id: str
    threshold: Optional[float] = None


class EvaluationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    model_version_id: str
    split_name: str
    num_samples: int
    has_ground_truth: bool
    accuracy: Optional[float] = None
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1_score: Optional[float] = None
    roc_auc: Optional[float] = None
    confusion_matrix: Optional[List[List[int]]] = None
    roc_curve: Optional[Dict[str, List[float]]] = None
    pr_curve: Optional[Dict[str, List[float]]] = None
    class_labels: Optional[List[str]] = None
    notes: Optional[str] = None
    inference_time_ms: Optional[float] = None
    created_at: datetime


class ModelVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    model_id: str
    model_name: Optional[str] = None
    model_type: Optional[str] = None
    task_type: Optional[str] = None
    version: str
    artifact_size_bytes: Optional[int] = None
    feature_names: Optional[List[str]] = None
    class_labels: Optional[List[str]] = None
    hyperparameters: Dict[str, Any]
    dataset_id: Optional[str] = None
    dataset_name: Optional[str] = None
    is_trained: bool
    avg_inference_ms: Optional[float] = None
    hardware_info: Optional[str] = None
    latest_evaluation: Optional[EvaluationOut] = None
    created_at: datetime


class ExperimentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    dataset_id: Optional[str] = None
    dataset_name: Optional[str] = None
    model_version_id: Optional[str] = None
    model_type: str
    hyperparameters: Dict[str, Any]
    status: str
    progress_pct: float
    current_epoch: int
    total_epochs: int
    history: Optional[List[Dict[str, Any]]] = None
    logs: Optional[str] = None
    error_message: Optional[str] = None
    duration_seconds: Optional[float] = None
    created_at: datetime


# --- Anomaly ---
class AnomalyAnalyzeRequest(BaseModel):
    model_version_id: Optional[str] = None
    threshold: Optional[float] = None
    include_candidate_regions: bool = True
    region_percentile: float = Field(default=92.0, ge=50.0, le=99.9)


class AnomalyResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    inspection_id: str
    image_id: str
    model_version_id: Optional[str] = None
    model_name: str
    model_version_str: str
    method: str
    anomaly_score: float
    threshold: float
    is_flagged: bool
    predicted_label: Optional[str] = None
    class_probabilities: Optional[Dict[str, float]] = None
    candidate_regions: Optional[List[Dict[str, Any]]] = None
    score_interpretation: str
    inference_time_ms: Optional[float] = None
    has_overlay: bool = False
    created_at: datetime


# --- Explainability ---
class ExplainRequest(BaseModel):
    model_version_id: Optional[str] = None


class ExplainabilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    inspection_id: str
    image_id: str
    model_version_id: Optional[str] = None
    method: str
    model_used: str
    model_version_str: str
    target_label: Optional[str] = None
    output_summary: str
    has_heatmap: bool = False
    has_overlay: bool = False
    feature_attributions: Optional[List[Dict[str, Any]]] = None
    limitations: str
    created_at: datetime


# --- Comparison ---
class ComparisonCreate(BaseModel):
    equipment_id: str
    previous_inspection_id: str
    current_inspection_id: str


class ComparisonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    equipment_id: str
    previous_inspection_id: str
    current_inspection_id: str
    previous_image_id: str
    current_image_id: str
    alignment_status: str
    registration_quality: Optional[float] = None
    diff_statistics: Dict[str, Any]
    feature_deltas: Dict[str, Any]
    anomaly_delta: Optional[Dict[str, Any]] = None
    comparability_warnings: List[str]
    has_diff: bool = False
    has_overlay: bool = False
    created_at: datetime


# --- Assistant ---
class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=3000)
    conversation_id: Optional[str] = None
    inspection_id: Optional[str] = None
    equipment_id: Optional[str] = None


class AssistantMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    conversation_id: str
    role: str
    content: str
    provider_used: Optional[str] = None
    source_references: Optional[List[Dict[str, Any]]] = None
    created_at: datetime


class AssistantConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    inspection_id: Optional[str] = None
    equipment_id: Optional[str] = None
    messages: List[AssistantMessageOut] = []
    created_at: datetime
    updated_at: datetime


# --- Reports ---
class ReportGenerateRequest(BaseModel):
    include_comparison_id: Optional[str] = None


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    report_code: str
    inspection_id: str
    inspection_code: Optional[str] = None
    equipment_name: Optional[str] = None
    file_size_bytes: int
    model_version_summary: Optional[str] = None
    created_at: datetime
