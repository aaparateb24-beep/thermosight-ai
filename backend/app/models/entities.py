import uuid
from datetime import datetime, date
from typing import List, Optional, Dict, Any

from sqlalchemy import (
    String,
    Text,
    Integer,
    Float,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    JSON,
    Index,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, utcnow


def new_id() -> str:
    return str(uuid.uuid4())


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="engineer", nullable=False)  # administrator | engineer | researcher
    department: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    equipment_assigned: Mapped[List["Equipment"]] = relationship("Equipment", back_populates="assigned_engineer")
    inspections: Mapped[List["Inspection"]] = relationship("Inspection", back_populates="engineer")
    reviews: Mapped[List["EngineerReview"]] = relationship("EngineerReview", back_populates="reviewer")
    conversations: Mapped[List["AssistantConversation"]] = relationship("AssistantConversation", back_populates="user")


class Equipment(Base, TimestampMixin):
    __tablename__ = "equipment"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    asset_tag: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # electric_motor | transformer | solar_panel | industrial_machinery | electrical_panel | other
    manufacturer: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    model_number: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    location: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    installation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    inspection_frequency: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assigned_engineer_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    assigned_engineer: Mapped[Optional["User"]] = relationship("User", back_populates="equipment_assigned")
    inspections: Mapped[List["Inspection"]] = relationship(
        "Inspection", back_populates="equipment", cascade="all, delete-orphan"
    )


class Inspection(Base, TimestampMixin):
    __tablename__ = "inspections"
    __table_args__ = (
        Index("ix_inspections_equipment_date", "equipment_id", "inspection_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    inspection_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    equipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("equipment.id", ondelete="CASCADE"), nullable=False, index=True
    )
    engineer_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    inspection_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    processing_status: Mapped[str] = mapped_column(String(40), default="pending_upload", nullable=False, index=True)
    # pending_upload | uploaded | processing | completed | failed
    anomaly_status: Mapped[str] = mapped_column(String(40), default="pending_review", nullable=False, index=True)
    # not_analyzed | no_anomaly_flagged | anomaly_flagged | pending_review | failed
    review_status: Mapped[str] = mapped_column(String(40), default="pending_review", nullable=False)
    # pending_review | reviewed | escalated | closed
    camera_device: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    environmental_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    operating_state: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    equipment: Mapped["Equipment"] = relationship("Equipment", back_populates="inspections")
    engineer: Mapped[Optional["User"]] = relationship("User", back_populates="inspections")
    images: Mapped[List["ThermalImage"]] = relationship(
        "ThermalImage", back_populates="inspection", cascade="all, delete-orphan"
    )
    extracted_features: Mapped[List["ExtractedFeature"]] = relationship(
        "ExtractedFeature", back_populates="inspection", cascade="all, delete-orphan"
    )
    anomaly_results: Mapped[List["AnomalyResult"]] = relationship(
        "AnomalyResult", back_populates="inspection", cascade="all, delete-orphan"
    )
    explainability_results: Mapped[List["ExplainabilityResult"]] = relationship(
        "ExplainabilityResult", back_populates="inspection", cascade="all, delete-orphan"
    )
    reports: Mapped[List["InspectionReport"]] = relationship(
        "InspectionReport", back_populates="inspection", cascade="all, delete-orphan"
    )
    reviews: Mapped[List["EngineerReview"]] = relationship(
        "EngineerReview", back_populates="inspection", cascade="all, delete-orphan"
    )


class ThermalImage(Base, TimestampMixin):
    __tablename__ = "thermal_images"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False, unique=True)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    channels: Mapped[int] = mapped_column(Integer, nullable=False)
    image_format: Mapped[str] = mapped_column(String(32), nullable=False)
    data_kind: Mapped[str] = mapped_column(String(40), default="color_rendered", nullable=False)
    # color_rendered | radiometric | synthetic_demo
    has_radiometric_data: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    exif_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    thermal_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    validation_status: Mapped[str] = mapped_column(String(32), default="valid", nullable=False)
    uploaded_by_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    inspection: Mapped["Inspection"] = relationship("Inspection", back_populates="images")
    processing_jobs: Mapped[List["ImageProcessingJob"]] = relationship(
        "ImageProcessingJob", back_populates="image", cascade="all, delete-orphan"
    )
    features: Mapped[List["ExtractedFeature"]] = relationship(
        "ExtractedFeature", back_populates="image", cascade="all, delete-orphan"
    )


class ImageProcessingJob(Base, TimestampMixin):
    __tablename__ = "image_processing_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    image_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("thermal_images.id", ondelete="CASCADE"), nullable=False, index=True
    )
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    # pipeline | gaussian_blur | median_blur | bilateral_filter | clahe | hist_eq | contrast_brightness | normalize | roi | hotspot_candidates
    parameters: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    # queued | running | completed | failed
    output_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    overlay_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    result_summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_by_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    image: Mapped["ThermalImage"] = relationship("ThermalImage", back_populates="processing_jobs")


class ExtractedFeature(Base, TimestampMixin):
    __tablename__ = "extracted_features"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("thermal_images.id", ondelete="CASCADE"), nullable=False, index=True
    )
    statistical_features: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    texture_features: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    spatial_features: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    flat_vector: Mapped[Dict[str, float]] = mapped_column(JSON, default=dict, nullable=False)
    histogram_bins: Mapped[Optional[List[int]]] = mapped_column(JSON, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    inspection: Mapped["Inspection"] = relationship("Inspection", back_populates="extracted_features")
    image: Mapped["ThermalImage"] = relationship("ThermalImage", back_populates="features")


class Dataset(Base, TimestampMixin):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(50), default="1.0.0", nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(500), nullable=False)
    license_info: Mapped[str] = mapped_column(String(255), nullable=False)
    intended_purpose: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_radiometric_temp: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    storage_dir: Mapped[str] = mapped_column(String(500), nullable=False)
    manifest_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    num_images: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    class_distribution: Mapped[Dict[str, int]] = mapped_column(JSON, default=dict, nullable=False)
    dimension_summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    quality_report: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    split_strategy: Mapped[str] = mapped_column(String(64), default="group_aware", nullable=False)
    limitations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    experiments: Mapped[List["TrainingExperiment"]] = relationship("TrainingExperiment", back_populates="dataset")

    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_dataset_name_version"),
    )


class MLModel(Base, TimestampMixin):
    __tablename__ = "ml_models"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)
    # logistic_regression | random_forest | svm | gradient_boosting | isolation_forest | cnn_classifier | conv_autoencoder
    task_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # classification | anomaly_detection
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    versions: Mapped[List["ModelVersion"]] = relationship(
        "ModelVersion", back_populates="model", cascade="all, delete-orphan"
    )


class ModelVersion(Base, TimestampMixin):
    __tablename__ = "model_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    model_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    artifact_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    artifact_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    feature_names: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    class_labels: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    hyperparameters: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    dataset_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True
    )
    is_trained: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    avg_inference_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hardware_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    model: Mapped["MLModel"] = relationship("MLModel", back_populates="versions")
    dataset: Mapped[Optional["Dataset"]] = relationship("Dataset")
    evaluations: Mapped[List["EvaluationResult"]] = relationship(
        "EvaluationResult", back_populates="model_version", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("model_id", "version", name="uq_model_version"),
    )


class TrainingExperiment(Base, TimestampMixin):
    __tablename__ = "training_experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    dataset_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True
    )
    model_version_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True
    )
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)
    hyperparameters: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False, index=True)
    # queued | running | completed | failed | cancelled
    progress_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    current_epoch: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_epochs: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    history: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    logs: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    dataset: Mapped[Optional["Dataset"]] = relationship("Dataset", back_populates="experiments")
    model_version: Mapped[Optional["ModelVersion"]] = relationship("ModelVersion")


class EvaluationResult(Base, TimestampMixin):
    __tablename__ = "evaluation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    model_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    split_name: Mapped[str] = mapped_column(String(32), default="test", nullable=False)
    num_samples: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    has_ground_truth: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    precision: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recall: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    f1_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    roc_auc: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confusion_matrix: Mapped[Optional[List[List[int]]]] = mapped_column(JSON, nullable=True)
    roc_curve: Mapped[Optional[Dict[str, List[float]]]] = mapped_column(JSON, nullable=True)
    pr_curve: Mapped[Optional[Dict[str, List[float]]]] = mapped_column(JSON, nullable=True)
    class_labels: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    inference_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    model_version: Mapped["ModelVersion"] = relationship("ModelVersion", back_populates="evaluations")


class AnomalyResult(Base, TimestampMixin):
    __tablename__ = "anomaly_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("thermal_images.id", ondelete="CASCADE"), nullable=False
    )
    model_version_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True
    )
    model_name: Mapped[str] = mapped_column(String(200), nullable=False)
    model_version_str: Mapped[str] = mapped_column(String(50), nullable=False)
    method: Mapped[str] = mapped_column(String(64), nullable=False)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    predicted_label: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    class_probabilities: Mapped[Optional[Dict[str, float]]] = mapped_column(JSON, nullable=True)
    candidate_regions: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    score_interpretation: Mapped[str] = mapped_column(Text, nullable=False)
    inference_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    overlay_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    inspection: Mapped["Inspection"] = relationship("Inspection", back_populates="anomaly_results")


class ExplainabilityResult(Base, TimestampMixin):
    __tablename__ = "explainability_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("thermal_images.id", ondelete="CASCADE"), nullable=False
    )
    model_version_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True
    )
    method: Mapped[str] = mapped_column(String(64), nullable=False)
    # gradcam | feature_importance | shap_permutation | autoencoder_error_map
    model_used: Mapped[str] = mapped_column(String(200), nullable=False)
    model_version_str: Mapped[str] = mapped_column(String(50), nullable=False)
    target_label: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    output_summary: Mapped[str] = mapped_column(Text, nullable=False)
    heatmap_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    overlay_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    feature_attributions: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    limitations: Mapped[str] = mapped_column(Text, nullable=False)

    inspection: Mapped["Inspection"] = relationship("Inspection", back_populates="explainability_results")


class InspectionComparison(Base, TimestampMixin):
    __tablename__ = "inspection_comparisons"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    equipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("equipment.id", ondelete="CASCADE"), nullable=False, index=True
    )
    previous_inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False
    )
    current_inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False
    )
    previous_image_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("thermal_images.id", ondelete="CASCADE"), nullable=False
    )
    current_image_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("thermal_images.id", ondelete="CASCADE"), nullable=False
    )
    alignment_status: Mapped[str] = mapped_column(String(64), nullable=False)
    registration_quality: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    diff_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    overlay_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    diff_statistics: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    feature_deltas: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    anomaly_delta: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    comparability_warnings: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    created_by_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class AssistantConversation(Base, TimestampMixin):
    __tablename__ = "assistant_conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), default="Inspection Assistant", nullable=False)
    inspection_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("inspections.id", ondelete="SET NULL"), nullable=True
    )
    equipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("equipment.id", ondelete="SET NULL"), nullable=True
    )

    user: Mapped["User"] = relationship("User", back_populates="conversations")
    messages: Mapped[List["AssistantMessage"]] = relationship(
        "AssistantMessage", back_populates="conversation", cascade="all, delete-orphan"
    )


class AssistantMessage(Base, TimestampMixin):
    __tablename__ = "assistant_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assistant_conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    provider_used: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    source_references: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)

    conversation: Mapped["AssistantConversation"] = relationship("AssistantConversation", back_populates="messages")


class InspectionReport(Base, TimestampMixin):
    __tablename__ = "inspection_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    report_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    model_version_summary: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    generated_by_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    include_comparison_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    inspection: Mapped["Inspection"] = relationship("Inspection", back_populates="reports")


class EngineerReview(Base, TimestampMixin):
    __tablename__ = "engineer_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    # pending_review | reviewed | escalated | closed
    notes: Mapped[str] = mapped_column(Text, nullable=False)

    inspection: Mapped["Inspection"] = relationship("Inspection", back_populates="reviews")
    reviewer: Mapped[Optional["User"]] = relationship("User", back_populates="reviews")
