export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'administrator' | 'engineer' | 'researcher';
  department?: string | null;
  is_active: boolean;
  last_login_at?: string | null;
  created_at: string;
}

export interface Equipment {
  id: string;
  asset_tag: string;
  name: string;
  category: string;
  manufacturer?: string | null;
  model_number?: string | null;
  location: string;
  installation_date?: string | null;
  inspection_frequency?: string | null;
  description?: string | null;
  notes?: string | null;
  assigned_engineer_id?: string | null;
  assigned_engineer_name?: string | null;
  inspection_count: number;
  latest_anomaly_status?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ThermalImage {
  id: string;
  inspection_id: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  width: number;
  height: number;
  channels: number;
  image_format: string;
  data_kind: 'color_rendered' | 'radiometric' | 'synthetic_demo' | string;
  has_radiometric_data: boolean;
  exif_metadata?: Record<string, unknown> | null;
  thermal_metadata?: Record<string, unknown> | null;
  validation_status: string;
  created_at: string;
}

export interface Inspection {
  id: string;
  inspection_code: string;
  equipment_id: string;
  equipment_name?: string | null;
  equipment_asset_tag?: string | null;
  engineer_id?: string | null;
  engineer_name?: string | null;
  inspection_date: string;
  processing_status: string;
  anomaly_status: string;
  review_status: string;
  camera_device?: string | null;
  environmental_conditions?: string | null;
  operating_state?: string | null;
  notes?: string | null;
  primary_image_id?: string | null;
  images: ThermalImage[];
  created_at: string;
  updated_at: string;
}

export interface ProcessingJob {
  id: string;
  image_id: string;
  operation: string;
  parameters: Record<string, unknown>;
  status: string;
  has_output: boolean;
  has_overlay: boolean;
  result_summary?: Record<string, any> | null;
  error_message?: string | null;
  duration_ms?: number | null;
  created_at: string;
}

export interface ExtractedFeature {
  id: string;
  inspection_id: string;
  image_id: string;
  statistical_features: Record<string, number>;
  texture_features: Record<string, number>;
  spatial_features: Record<string, number>;
  flat_vector: Record<string, number>;
  histogram_bins?: number[] | null;
  notes?: string | null;
  created_at: string;
}

export interface Dataset {
  id: string;
  name: string;
  version: string;
  description?: string | null;
  source: string;
  license_info: string;
  intended_purpose?: string | null;
  is_synthetic: boolean;
  has_radiometric_temp: boolean;
  num_images: number;
  class_distribution: Record<string, number>;
  dimension_summary?: Record<string, any> | null;
  quality_report?: Record<string, any> | null;
  split_strategy: string;
  limitations?: string | null;
  created_at: string;
}

export interface EvaluationResult {
  id: string;
  model_version_id: string;
  split_name: string;
  num_samples: number;
  has_ground_truth: boolean;
  accuracy?: number | null;
  precision?: number | null;
  recall?: number | null;
  f1_score?: number | null;
  roc_auc?: number | null;
  confusion_matrix?: number[][] | null;
  roc_curve?: { fpr: number[]; tpr: number[] } | null;
  pr_curve?: { precision: number[]; recall: number[] } | null;
  class_labels?: string[] | null;
  notes?: string | null;
  inference_time_ms?: number | null;
  created_at: string;
}

export interface ModelVersion {
  id: string;
  model_id: string;
  model_name?: string | null;
  model_type?: string | null;
  task_type?: string | null;
  version: string;
  artifact_size_bytes?: number | null;
  feature_names?: string[] | null;
  class_labels?: string[] | null;
  hyperparameters: Record<string, unknown>;
  dataset_id?: string | null;
  dataset_name?: string | null;
  is_trained: boolean;
  avg_inference_ms?: number | null;
  hardware_info?: string | null;
  latest_evaluation?: EvaluationResult | null;
  created_at: string;
}

export interface TrainingExperiment {
  id: string;
  name: string;
  dataset_id?: string | null;
  dataset_name?: string | null;
  model_version_id?: string | null;
  model_type: string;
  hyperparameters: Record<string, unknown>;
  status: string;
  progress_pct: number;
  current_epoch: number;
  total_epochs: number;
  history?: Array<Record<string, number>> | null;
  logs?: string | null;
  error_message?: string | null;
  duration_seconds?: number | null;
  created_at: string;
}

export interface AnomalyResult {
  id: string;
  inspection_id: string;
  image_id: string;
  model_version_id?: string | null;
  model_name: string;
  model_version_str: string;
  method: string;
  anomaly_score: number;
  threshold: number;
  is_flagged: boolean;
  predicted_label?: string | null;
  class_probabilities?: Record<string, number> | null;
  candidate_regions?: Array<Record<string, any>> | null;
  score_interpretation: string;
  inference_time_ms?: number | null;
  has_overlay: boolean;
  created_at: string;
}

export interface ExplainabilityResult {
  id: string;
  inspection_id: string;
  image_id: string;
  model_version_id?: string | null;
  method: string;
  model_used: string;
  model_version_str: string;
  target_label?: string | null;
  output_summary: string;
  has_heatmap: boolean;
  has_overlay: boolean;
  feature_attributions?: Array<{
    feature: string;
    value: number;
    z_score: number;
    importance: number;
    contribution: number;
  }> | null;
  limitations: string;
  created_at: string;
}

export interface Comparison {
  id: string;
  equipment_id: string;
  previous_inspection_id: string;
  current_inspection_id: string;
  previous_image_id: string;
  current_image_id: string;
  alignment_status: string;
  registration_quality?: number | null;
  diff_statistics: Record<string, any>;
  feature_deltas: Record<string, { previous: number; current: number; delta: number }>;
  anomaly_delta?: Record<string, any> | null;
  comparability_warnings: string[];
  has_diff: boolean;
  has_overlay: boolean;
  created_at: string;
}

export interface AssistantMessage {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant';
  content: string;
  provider_used?: string | null;
  source_references?: Array<{ type: string; id: string; label: string }> | null;
  created_at: string;
}

export interface AssistantConversation {
  id: string;
  title: string;
  inspection_id?: string | null;
  equipment_id?: string | null;
  messages: AssistantMessage[];
  created_at: string;
  updated_at: string;
}

export interface InspectionReport {
  id: string;
  report_code: string;
  inspection_id: string;
  inspection_code?: string | null;
  equipment_name?: string | null;
  file_size_bytes: number;
  model_version_summary?: string | null;
  created_at: string;
}
