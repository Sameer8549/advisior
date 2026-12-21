/* Auto-generated from backend /openapi.json via scripts/gen_openapi_types.py. Do not edit manually. */

export interface ActivityAdvice {
  action: "sowing" | "irrigation" | "spraying" | "harvest";
  status: "good" | "wait" | "avoid";
  reason_key: string;
  reason: string;
}

export interface AdvisorDay {
  date: string;
  precipitation_sum_mm?: number | null;
  temp_max_c?: number | null;
  wind_speed_max_kmh?: number | null;
  soil_moisture_mean?: number | null;
  et0_sum_mm?: number | null;
  activities?: ActivityAdvice[];
  alerts?: DayAlert[];
}

export interface AdvisorDaysResponse {
  status: "ok" | "unavailable";
  latitude: number;
  longitude: number;
  crop?: string | null;
  locale?: "en" | "kn" | "hi" | "te" | "ta";
  days?: AdvisorDay[];
  thresholds_verification?: string;
  thresholds_source?: string;
  fetched_at: string;
  cached?: boolean;
  cache_age_seconds?: number;
  retry_after_seconds?: number | null;
  source?: string;
  detail?: string;
}

export interface AskCropContext {
  crop_id?: string | null;
  crop_name?: string | null;
  soil?: SoilType | null;
  season?: Season | null;
  rain?: RainLevel | null;
  water?: WaterSource | null;
}

export interface AskDiagnosticsResponse {
  debug_enabled?: boolean;
  kb_chunks: number;
  last_request_id?: string | null;
  groq_configured: boolean;
  sarvam_configured: boolean;
  trends_tool_enabled: boolean;
  stages?: Record<string, string>;
  stage_timings_ms?: Record<string, number>;
}

export interface AskRequest {
  question: string;
  lang?: "en" | "kn" | "hi" | "te" | "ta" | null;
  ui_lang?: "en" | "kn" | "hi" | "te" | "ta";
  lat?: number;
  lon?: number;
  state?: string;
  district?: string;
  season?: Season;
  tts?: boolean;
  context?: AskCropContext | null;
}

export interface Body_soil_card_parse_v1_soil_card_parse_post {
  file: string;
  lang?: "en" | "kn" | "hi" | "te" | "ta" | null;
}

export interface Body_voice_transcribe_v1_voice_transcribe_post {
  audio: string;
  lang?: "en" | "kn" | "hi" | "te" | "ta" | null;
  duration_s?: number | null;
}

export interface CropFact {
  icon: "calendar" | "clock" | "water";
  label: string;
  value: string;
}

export interface CropFactorBreakdown {
  factor: "soil" | "season" | "rain" | "water" | "soil_test";
  weight_pct: number;
  match: "best" | "ok" | "mismatch";
  score_points: number;
  max_points: number;
}

export interface CropRainfallNeed {
  min_mm: number;
  max_mm: number;
  verification?: string;
  source?: string;
}

export interface CropResult {
  name: string;
  local: Record<string, string>;
  tone: string;
  score: number;
  fit: string;
  reason: string;
  facts: CropFact[];
  why: string[];
  warning: string;
  sowing: unknown[];
  water: string;
  duration: string;
  risk: string;
  breakdown?: CropScoreBreakdown | null;
}

export interface CropRootDepth {
  min: number;
  max: number;
  typical: number;
  verification?: string;
  source?: string;
}

export interface CropScoreBreakdown {
  rule_score: number;
  ml_delta?: number;
  final_score: number;
  factors: CropFactorBreakdown[];
}

export interface DailyWeatherSummary {
  date: string;
  temp_max_c?: number | null;
  temp_min_c?: number | null;
  precipitation_sum_mm?: number | null;
  precipitation_prob_pct?: number | null;
  wind_speed_max_kmh?: number | null;
  et0_sum_mm?: number | null;
  soil_moisture_mean?: number | null;
}

export interface DayAlert {
  code: "heavy_rain" | "heat" | "strong_wind";
  severity: "warning" | "watch";
  reason_key: string;
  message: string;
}

export interface DrySpellsBlock {
  status: "ok" | "empty" | "partial" | "unavailable" | "rate_limited";
  detail?: string;
  threshold_mm?: number;
  tolerance_days?: number | null;
  tolerance_verification?: string;
  tolerance_source?: string;
  exceeded_seasons?: number;
  total_seasons?: number;
  retry_after_seconds?: number | null;
  distribution_days?: Record<string, number>;
  seasons?: SeasonalDrySpellPoint[];
}

export interface ExcludedCrop {
  crop: string;
  name: string;
  reason_code: string;
  reason: string;
}

export interface FeedbackRequest {
  anonymous_id: string;
  rating: number;
  helpful: boolean;
  crop_id?: string | null;
  lang?: "en" | "kn" | "hi" | "te" | "ta";
  category?: "recommendation" | "voice" | "weather" | "mandi" | "soil_card" | "ask" | "general";
}

export interface FeedbackResponse {
  ok?: boolean;
  stored?: boolean;
  id: string;
  created_at: string;
  note?: string | null;
}

export interface FieldActionStateOut {
  field_id: string;
  action_key: string;
  status: "done" | "snoozed" | "dismissed";
  snooze_until?: string | null;
  updated_at: string;
}

export interface FieldActionStateRequest {
  action_key: string;
  status: "done" | "snoozed" | "dismissed";
  snooze_until?: string | null;
}

export interface FieldGrowthStageSpan {
  id: "germination" | "vegetative" | "flowering" | "fill" | "maturity";
  start_day: number;
  end_day: number;
}

export interface FieldSeasonHistoryCreate {
  anonymous_id: string;
  crop_id: string;
  season: Season;
  sowing_date?: string | null;
  harvest_date?: string | null;
  outcome_rating: "good" | "average" | "poor";
  notes_short?: string;
}

export interface FieldSeasonHistoryOut {
  id: string;
  field_id: string;
  anonymous_id: string;
  crop_id: string;
  season: Season;
  sowing_date?: string | null;
  harvest_date?: string | null;
  outcome_rating: "good" | "average" | "poor";
  notes_short?: string;
  created_at: string;
}

export interface FieldStageUpdate {
  stage_override?: "germination" | "vegetative" | "flowering" | "fill" | "maturity" | null;
  sowing_date?: string | null;
}

export interface FieldTodayAction {
  key: string;
  category: "alert" | "irrigation" | "spraying" | "harvest" | "field_work";
  priority: number;
  severity: "alert" | "action" | "info";
  title: string;
  reason: string;
  data_points?: Record<string, number | string | null>;
  source?: string;
  fetched_at?: string;
  cached?: boolean;
  cache_age_seconds?: number;
  retry_after_seconds?: number | null;
  verification?: string;
  threshold_source?: string;
}

export interface FieldTodayResponse {
  field_id: string;
  field_label: string;
  crop_id: string;
  season: Season;
  lang?: "en" | "kn" | "hi" | "te" | "ta";
  sowing_date?: string | null;
  days_since_sowing?: number | null;
  stage?: "germination" | "vegetative" | "flowering" | "fill" | "maturity" | null;
  stage_source: "computed_from_sowing_date" | "farmer_override" | "missing_sowing_date";
  stage_override?: "germination" | "vegetative" | "flowering" | "fill" | "maturity" | null;
  stages?: FieldGrowthStageSpan[];
  stage_verification?: string;
  harvest_checkin_due?: boolean;
  forecast_status: "ok" | "unavailable";
  forecast_fetched_at?: string;
  forecast_cached?: boolean;
  forecast_cache_age_seconds?: number;
  actions?: FieldTodayAction[];
  past_seasons?: FieldSeasonHistoryOut[];
  push_digest_enabled?: boolean;
}

export interface HTTPValidationError {
  detail?: ValidationError[];
}

export interface HourlyWeatherPoint {
  time: string;
  precipitation_mm?: number | null;
  temperature_c?: number | null;
  wind_speed_kmh?: number | null;
  soil_moisture_0_1cm?: number | null;
  soil_moisture_1_3cm?: number | null;
  et0_mm?: number | null;
}

export interface IncomeBand {
  min_inr: number;
  median_inr: number;
  max_inr: number;
  raw_min_inr: number;
  raw_median_inr: number;
  raw_max_inr: number;
}

export interface IncomeHistoryBlock {
  status: "ok" | "empty" | "unavailable";
  reason?: string;
  detail?: string;
  scope?: "district" | "state" | "none";
  price_series_used?: "msp_history" | "fhp" | "none";
  price_type?: string;
  price_basis_note?: string;
  season_alignment_note?: string;
  year_range?: string;
  latest_year?: number | null;
  latest_official_yield_year_label?: string;
  base_year_label?: string;
  deflator_name?: string;
  deflator_url?: string;
  seasons_used?: number;
  window_size?: number;
  band_available?: boolean;
  gross_band_per_acre?: IncomeBand | null;
  gross_band_per_ha?: IncomeBand | null;
  costs_included?: boolean;
  cost_concept?: string;
  cost_year?: number | null;
  cost_note?: string;
  net_band_per_acre?: IncomeBand | null;
  net_band_per_ha?: IncomeBand | null;
  latest_reference_msp_year?: string;
  latest_reference_msp_price?: number | null;
  latest_reference_msp_type?: string;
  series?: IncomeHistoryYearPoint[];
  verification?: string;
  source_url?: string;
}

export interface IncomeHistoryYearPoint {
  year: number;
  season_label: string;
  yield_kg_ha: number;
  price_inr_per_q: number;
  price_type: string;
  nominal_gross_inr_per_ha: number;
  nominal_gross_inr_per_acre: number;
  wpi_index?: number | null;
  real_gross_inr_per_ha?: number | null;
  real_gross_inr_per_acre?: number | null;
  cost_inr_per_ha?: number | null;
  cost_inr_per_acre?: number | null;
  net_inr_per_ha?: number | null;
  net_inr_per_acre?: number | null;
}

export interface InsightProvenance {
  id: string;
  label_key: string;
  url: string;
  period: string;
  fetched_at: string;
  licence: string;
  status: "live" | "cached" | "static" | "expert_review_pending";
}

export interface InsightTakeaway {
  key: string;
  params?: Record<string, string | number>;
  severity?: "positive" | "info" | "warning" | "caution";
  text?: string;
}

export interface InsightsRequest {
  crop_id: string;
  lat?: number;
  lon?: number;
  state?: string;
  district?: string;
  season?: Season;
  soil?: SoilType;
  soil_test?: SoilTest | null;
  locale?: "en" | "kn" | "hi" | "te" | "ta";
}

export interface InsightsResponse {
  crop_id: string;
  crop_name: string;
  state: string;
  district: string;
  season: Season;
  soil: SoilType;
  locale?: "en" | "kn" | "hi" | "te" | "ta";
  rain_history: RainHistoryBlock;
  dry_spells: DrySpellsBlock;
  yield: YieldInsightsBlock;
  price: PriceInsightsBlock;
  soil_profile: SoilProfileBlock;
  season_risk?: SeasonRiskBlock | null;
  income_history?: IncomeHistoryBlock | null;
  takeaways?: InsightTakeaway[];
  provenance?: InsightProvenance[];
  latency_ms?: number;
  fetched_at: string;
}

export interface KvkDirectoryResponse {
  status?: "directory_only";
  open_dataset_available?: boolean;
  directory_url?: string;
  portal_name?: string;
  language: "en" | "kn" | "hi" | "te" | "ta";
  message: string;
  source?: string;
}

export interface LatestMandiSnapshot {
  status: "ok" | "empty" | "unavailable";
  market?: string;
  district?: string;
  commodity?: string;
  arrival_date?: string;
  modal_price?: number | null;
  min_price?: number | null;
  max_price?: number | null;
  unit?: string;
  source?: string;
  fetched_at?: string;
  detail?: string;
}

export interface MandiMarketsResponse {
  status: "ok" | "empty" | "unavailable";
  state: string;
  district?: string;
  markets?: string[];
  count?: number;
  fetched_at: string;
  cached?: boolean;
  cache_age_seconds?: number;
  retry_after_seconds?: number | null;
  source?: string;
  detail?: string;
}

export interface MandiPriceRecord {
  state: string;
  district: string;
  market: string;
  commodity: string;
  variety?: string;
  grade?: string;
  arrival_date: string;
  min_price?: number | null;
  max_price?: number | null;
  modal_price?: number | null;
  unit?: string;
  distance_km?: number | null;
  price_label?: string;
}

export interface MandiPricesResponse {
  status: "ok" | "empty" | "unavailable";
  state: string;
  district?: string;
  query_commodity?: string;
  mapped_commodities?: string[];
  records?: MandiPriceRecord[];
  msp?: MspInfo | null;
  historical_supported?: boolean;
  trend_note?: string;
  fetched_at: string;
  cached?: boolean;
  cache_age_seconds?: number;
  retry_after_seconds?: number | null;
  source?: string;
  detail?: string;
}

export interface MonthlyRainSummary {
  month: number;
  mean_mm: number;
  wet_years?: number;
  total_years?: number;
  years?: MonthlyRainYearPoint[];
}

export interface MonthlyRainYearPoint {
  year: number;
  total_mm: number;
}

export interface MspHistoryPoint {
  year: string;
  price: number;
  grade?: string;
  price_type?: string;
  unit?: string;
}

export interface MspInfo {
  crop_id: string;
  commodity_label: string;
  season: string;
  year: string;
  unit?: string;
  msp: number;
  variants?: MspVariant[];
  price_type?: "MSP" | "FRP";
  source_url: string;
  verification?: string;
}

export interface MspVariant {
  variety: string;
  msp: number;
}

export interface NdviObservation {
  date: string;
  interval_end: string;
  ndvi_mean?: number | null;
  ndvi_min?: number | null;
  ndvi_max?: number | null;
  ndvi_stdev?: number | null;
  valid_pixels?: number;
  no_data_pixels?: number;
  valid_pixel_ratio?: number;
  cloud_gap?: boolean;
}

export interface NdviPolygonInput {
  type?: "Polygon";
  coordinates: number[][][];
}

export interface NdviProvenance {
  provider?: string;
  dataset?: string;
  resolution_m?: number;
  cloud_mask?: string;
  label?: string;
  licence?: string;
  url?: string;
  cached?: boolean;
  fetched_at: string;
}

export interface NdviRequest {
  polygon: NdviPolygonInput;
  seasons?: number;
  end_date?: string | null;
}

export interface NdviResponse {
  status?: "ok" | "unavailable";
  area_ha: number;
  area_acres: number;
  from_date: string;
  to_date: string;
  seasons: number;
  total_observations: number;
  cloud_gap_count: number;
  observations: NdviObservation[];
  provenance: NdviProvenance;
  reason?: string | null;
}

export interface OutlookResponse {
  status: "ok" | "unavailable";
  latitude: number;
  longitude: number;
  season: Season;
  rain_level?: RainLevel | null;
  mean_precipitation_mm?: number | null;
  years_sampled?: number;
  year_range?: string;
  thresholds_mm?: Record<string, number>;
  fetched_at: string;
  cached?: boolean;
  cache_age_seconds?: number;
  retry_after_seconds?: number | null;
  source?: string;
  attribution?: string;
  detail?: string;
}

export interface PlannerIcsRequest {
  crop_id: string;
  season?: Season;
  sowing_date?: string | null;
  lat?: number;
  lon?: number;
  lang?: "en" | "kn" | "hi" | "te" | "ta";
  field_label?: string;
}

export interface PlannerResponse {
  crop_id: string;
  crop_name: string;
  season: Season;
  sowing_window_label: string;
  sowing_months?: number[];
  duration_days_min: number;
  duration_days_max: number;
  duration_label: string;
  sowing_date: string;
  expected_harvest_start: string;
  expected_harvest_end: string;
  verification?: string;
  rules_source?: string;
  forecast_status: "ok" | "unavailable";
  forecast_days?: Record<string, unknown>[];
  alerts?: Record<string, unknown>[];
  fetched_at: string;
  source: string;
}

export interface PriceInsightsBlock {
  status: "ok" | "empty" | "partial" | "unavailable" | "rate_limited";
  detail?: string;
  forecast_supported?: boolean;
  msp_verification?: string;
  msp_source_url?: string;
  msp_history?: MspHistoryPoint[];
  latest_mandi?: LatestMandiSnapshot | null;
}

export interface PublicConfigResponse {
  whatsapp?: PublicWhatsAppConfig;
}

export interface PublicWhatsAppConfig {
  enabled?: boolean;
  mode?: "sandbox" | "production";
  number?: string;
  prefill?: string;
}

export interface PushKeys {
  p256dh: string;
  auth: string;
}

export interface PushStatusResponse {
  push_enabled: boolean;
  vapid_configured: boolean;
  vapid_public_key: string;
  persistent_store_verified: boolean;
  storage_backend: string;
  data_loss_risk: boolean;
  ios_pwa_note: string;
  disabled_reason: string;
  subscriptions_count?: number;
}

export interface PushSubscribeRequest {
  anonymous_id: string;
  endpoint: string;
  keys: PushKeys;
  lat?: number;
  lon?: number;
  crop_id?: string;
  season?: Season;
  lang?: "en" | "kn" | "hi" | "te" | "ta";
}

export interface PushUnsubscribeRequest {
  endpoint: string;
}

export interface RainAdequacyCounts {
  adequate_seasons?: number;
  short_seasons?: number;
  excess_seasons?: number;
  total_seasons?: number;
}

export interface RainHistoryBlock {
  status: "ok" | "empty" | "partial" | "unavailable" | "rate_limited";
  detail?: string;
  grid_resolution?: string;
  archive_lat?: number | null;
  archive_lon?: number | null;
  season: Season;
  season_months?: number[];
  year_range?: string;
  years_total?: number;
  mean_mm?: number | null;
  percentiles_mm?: Record<string, number>;
  crop_need_mm?: CropRainfallNeed | null;
  adequacy?: RainAdequacyCounts;
  seasons?: SeasonalRainPoint[];
  monthly?: MonthlyRainSummary[];
  cached?: boolean;
  cache_age_seconds?: number;
  retry_after_seconds?: number | null;
}

export type RainLevel = "low" | "medium" | "high";

export interface RecommendRequest {
  soil: SoilType;
  season: Season;
  rain: RainLevel;
  water: WaterSource;
  locale?: "en" | "kn" | "hi" | "te" | "ta";
  soil_card?: SoilCardInput | null;
  soil_test?: SoilTest | null;
}

export interface RecommendResponse {
  recommendations: CropResult[];
  excluded: ExcludedCrop[];
  improve: string[];
  no_strong_match: boolean;
  ml_used: boolean;
  rules_version: string;
  sources: SourceInfo[];
  soil_test_effect?: SoilTestEffect[] | null;
}

export interface ReviewDecisionRequest {
  action: "approved" | "edited" | "rejected";
  reviewer_name: string;
  institution: string;
  notes?: string;
  proposed_value?: Record<string, unknown> | null;
  record_signoff?: boolean;
}

export interface SavedFieldCreate {
  anonymous_id: string;
  field_label?: string;
  soil: SoilType;
  season: Season;
  rain: RainLevel;
  water: WaterSource;
  crop_id: string;
  lat?: number;
  lon?: number;
  sowing_date?: string | null;
  stage_override?: "germination" | "vegetative" | "flowering" | "fill" | "maturity" | null;
  soil_test?: SoilTest | null;
}

export interface SavedFieldOut {
  id: string;
  anonymous_id: string;
  field_label: string;
  soil: SoilType;
  season: Season;
  rain: RainLevel;
  water: WaterSource;
  crop_id: string;
  lat_round: number;
  lon_round: number;
  sowing_date?: string | null;
  stage_override?: "germination" | "vegetative" | "flowering" | "fill" | "maturity" | null;
  soil_test?: SoilTest | null;
  created_at: string;
}

export type Season = "kharif" | "rabi" | "zaid";

export interface SeasonRiskBlock {
  status: "ok" | "abstained" | "unavailable";
  reason?: string;
  probability_below_normal?: number | null;
  predicted_anomaly_pct?: number | null;
  risk_level?: "low" | "moderate" | "high" | null;
  uncertainty_low?: number | null;
  uncertainty_high?: number | null;
  reference_year?: number | null;
  model_name?: string;
  model_version?: string;
  display_only?: boolean;
  beats_baselines_both_validations?: boolean;
  drivers?: SeasonRiskDriver[];
}

export interface SeasonRiskDriver {
  feature: string;
  value?: number | null;
  direction: "increases_risk" | "decreases_risk";
  impact: number;
  label_key: string;
}

export interface SeasonalDrySpellPoint {
  year: number;
  max_consecutive_dry_days: number;
  exceeded_tolerance?: boolean;
}

export interface SeasonalRainPoint {
  year: number;
  total_mm: number;
  adequacy: "short" | "adequate" | "excess";
}

export interface ShareTextResponse {
  crop_id: string;
  crop_name: string;
  language: "en" | "kn" | "hi" | "te" | "ta";
  text: string;
  source?: string;
}

export interface SoilCardInput {
  n: number;
  p: number;
  k: number;
  ph: number;
}

export interface SoilCardParseResponse {
  status: "ok" | "partial" | "unavailable";
  fallback?: "manual" | null;
  fallback_reason?: string | null;
  language?: "en" | "kn" | "hi" | "te" | "ta";
  n?: number | null;
  p?: number | null;
  k?: number | null;
  ph?: number | null;
  ec?: number | null;
  organic_carbon?: number | null;
  soil_type?: SoilType | null;
  card_recommendations?: string[];
  recommendations_label?: string;
  confidence?: number;
  uncertain_fields?: SoilCardUncertainField[];
  source?: string;
  fetched_at: string;
  in_memory_only?: boolean;
}

export interface SoilCardUncertainField {
  field: "n" | "p" | "k" | "ph" | "ec" | "organic_carbon";
  reason: "missing" | "out_of_range" | "low_confidence";
  detail: string;
}

export interface SoilDepthMetric {
  depth_cm: string;
  variable: string;
  current?: number | null;
  mean_7d?: number | null;
  unit: string;
}

export interface SoilEstimateResponse {
  status: "ok" | "unavailable";
  detail?: string;
  notice?: string;
  lat: number;
  lon: number;
  grid_lat?: number | null;
  grid_lon?: number | null;
  distance_km?: number | null;
  grid_resolution_deg?: number | null;
  texture_class?: string;
  topsoil_texture_pct?: Record<string, number>;
  suggested_soil?: SoilType | null;
  confidence?: "low" | "medium" | "high" | null;
  confidence_score?: number | null;
  uncertainty_summary?: string;
  alternatives?: SoilTileCandidate[];
  depths?: SoilGridDepthEstimate[];
  mapping_verification?: string;
  mapping_source?: string;
  source_name?: string;
  licence?: string;
  attribution?: string;
  fetched_at: string;
}

export interface SoilGridDepthEstimate {
  depth_cm: string;
  properties?: Record<string, SoilGridQuantileValue>;
}

export interface SoilGridQuantileValue {
  mean?: number | null;
  q05?: number | null;
  q95?: number | null;
  unit: string;
  measured?: boolean;
}

export interface SoilHorizonItem {
  horizon: string;
  depth_cm: string;
  texture: string;
  colour: string;
  drainage: string;
}

export interface SoilProfileBlock {
  status: "ok" | "empty" | "partial" | "unavailable" | "rate_limited";
  detail?: string;
  soil_type: SoilType;
  typical_label?: string;
  profile_verification?: string;
  profile_source?: string;
  order_label?: string;
  drainage?: string;
  horizons?: SoilHorizonItem[];
  crop_root_depth_cm?: CropRootDepth | null;
  moisture_layers?: SoilDepthMetric[];
  temperature_layers?: SoilDepthMetric[];
  soil_test_summary?: Record<string, unknown> | null;
  soilgrids_depths?: SoilGridDepthEstimate[];
  soilgrids_notice?: string;
}

export interface SoilTest {
  ph?: number | null;
  ec?: number | null;
  oc?: number | null;
  n?: number | null;
  p?: number | null;
  k?: number | null;
  n_rating?: "low" | "medium" | "high" | null;
  p_rating?: "low" | "medium" | "high" | null;
  k_rating?: "low" | "medium" | "high" | null;
  micronutrients?: Record<string, string | number> | null;
}

export interface SoilTestEffect {
  crop_id: string;
  crop_name: string;
  original_rank: number;
  new_rank: number;
  original_score: number;
  new_score: number;
  original_rule_score: number;
  new_rule_score: number;
  score_delta: number;
  reasons?: string[];
  reasons_text?: string[];
}

export interface SoilTileCandidate {
  soil: SoilType;
  score: number;
  confidence: "high" | "medium" | "low";
}

export type SoilType = "black" | "red" | "alluvial" | "sandy" | "laterite" | "clay";

export interface SourceInfo {
  name: string;
  verification: string;
  source: string;
}

export interface SpearmanCorrelation {
  rho?: number | null;
  n?: number;
  label?: string;
  note?: string;
}

export interface StatsResponse {
  persistence_backend: string;
  persistent_store_verified: boolean;
  data_loss_risk: boolean;
  total_feedback: number;
  helpful_count: number;
  average_rating?: number | null;
  saved_fields_count: number;
  push_subscriptions_count: number;
  feedback_by_lang?: Record<string, number>;
  top_crops?: Record<string, unknown>[];
}

export interface ValidationError {
  loc: Array<string | number>;
  msg: string;
  type: string;
  input?: unknown;
  ctx?: Record<string, unknown>;
}

export interface VoiceSpeakRequest {
  text: string;
  lang?: "en" | "kn" | "hi" | "te" | "ta";
  voice?: string | null;
  stream?: boolean;
}

export interface VoiceSpeakResponse {
  provider: string;
  audio_base64?: string | null;
  content_type?: string;
  cached?: boolean;
  cache_age_seconds?: number;
  retry_after_seconds?: number | null;
  latency_ms?: number;
  fallback_used?: boolean;
  fallback?: "browser" | null;
  detail?: string;
}

export interface VoiceTranscribeResponse {
  transcript?: string | null;
  lang?: "en" | "kn" | "hi" | "te" | "ta" | null;
  provider: string;
  latency_ms?: number;
  fallback_used?: boolean;
  low_confidence?: boolean;
  fallback?: "tiles" | null;
  format_rejected?: boolean;
  detail?: string;
}

export interface VoiceUnderstandRequest {
  transcript: string;
  lang?: "en" | "kn" | "hi" | "te" | "ta";
}

export interface VoiceUnderstandResponse {
  soil?: SoilType | null;
  season?: Season | null;
  rain?: RainLevel | null;
  water?: WaterSource | null;
  unknown_fields?: string[];
  confidence: number;
  needs_confirmation: boolean;
  disagreements?: string[];
  synonym_matches?: Record<string, string[]>;
  provider: string;
  fallback_used?: boolean;
  latency_ms?: number;
}

export type WaterSource = "rainfed" | "borewell" | "canal" | "tank" | "drip";

export interface WeatherResponse {
  status: "ok" | "unavailable";
  latitude: number;
  longitude: number;
  timezone?: string;
  daily?: DailyWeatherSummary[];
  hourly?: HourlyWeatherPoint[];
  fetched_at: string;
  cached?: boolean;
  cache_age_seconds?: number;
  retry_after_seconds?: number | null;
  source?: string;
  attribution?: string;
  detail?: string;
}

export interface YieldInsightsBlock {
  status: "ok" | "empty" | "partial" | "unavailable" | "rate_limited";
  detail?: string;
  scope?: "district" | "state" | "none";
  normalized_state?: string;
  normalized_district?: string;
  matched_season?: string;
  fallback_reason?: string;
  unit?: string;
  latest_year?: YieldRecordSummary | null;
  moving_avg_5y_kg_ha?: number | null;
  linear_trend_pct_per_year?: number | null;
  n_years?: number;
  variability_cv_pct?: number | null;
  best_year?: YieldRecordSummary | null;
  worst_year?: YieldRecordSummary | null;
  spearman_vs_rain?: SpearmanCorrelation | null;
  series?: YieldYearPoint[];
}

export interface YieldRecordSummary {
  year: number;
  yield_kg_ha: number;
  area_ha?: number | null;
  production_tonnes?: number | null;
}

export interface YieldYearPoint {
  year: number;
  area_ha: number;
  production_tonnes: number;
  yield_kg_ha: number;
}

export interface ApiOperations {
  "/health": {
    get: { request: unknown; response: Record<string, unknown> };
  };
  "/ready": {
    get: { request: unknown; response: unknown };
  };
  "/v1/advisor/days": {
    get: { request: unknown; response: AdvisorDaysResponse };
  };
  "/v1/ask": {
    post: { request: AskRequest; response: unknown };
  };
  "/v1/ask/diagnostics": {
    get: { request: unknown; response: AskDiagnosticsResponse };
  };
  "/v1/config/public": {
    get: { request: unknown; response: PublicConfigResponse };
  };
  "/v1/crops": {
    get: { request: unknown; response: Record<string, unknown> };
  };
  "/v1/feedback": {
    post: { request: FeedbackRequest; response: FeedbackResponse };
  };
  "/v1/field/ndvi": {
    post: { request: NdviRequest; response: NdviResponse };
  };
  "/v1/field/{field_id}/actions/state": {
    post: { request: FieldActionStateRequest; response: FieldActionStateOut };
  };
  "/v1/field/{field_id}/history": {
    post: { request: FieldSeasonHistoryCreate; response: FieldSeasonHistoryOut };
  };
  "/v1/field/{field_id}/stage": {
    patch: { request: FieldStageUpdate; response: SavedFieldOut };
  };
  "/v1/field/{field_id}/today": {
    get: { request: unknown; response: FieldTodayResponse };
  };
  "/v1/fields": {
    get: { request: unknown; response: SavedFieldOut[] };
    post: { request: SavedFieldCreate; response: SavedFieldOut };
  };
  "/v1/flags": {
    get: { request: unknown; response: Record<string, unknown> };
  };
  "/v1/health": {
    get: { request: unknown; response: Record<string, unknown> };
  };
  "/v1/insights": {
    get: { request: unknown; response: InsightsResponse };
    post: { request: InsightsRequest; response: InsightsResponse };
  };
  "/v1/kvk": {
    get: { request: unknown; response: KvkDirectoryResponse };
  };
  "/v1/languages": {
    get: { request: unknown; response: Record<string, unknown> };
  };
  "/v1/mandi/markets": {
    get: { request: unknown; response: MandiMarketsResponse };
  };
  "/v1/mandi/prices": {
    get: { request: unknown; response: MandiPricesResponse };
  };
  "/v1/outlook": {
    get: { request: unknown; response: OutlookResponse };
  };
  "/v1/planner": {
    get: { request: unknown; response: PlannerResponse };
  };
  "/v1/planner/ics": {
    post: { request: PlannerIcsRequest; response: unknown };
  };
  "/v1/push/status": {
    get: { request: unknown; response: PushStatusResponse };
  };
  "/v1/push/subscribe": {
    post: { request: PushSubscribeRequest; response: Record<string, unknown> };
  };
  "/v1/push/unsubscribe": {
    delete: { request: PushUnsubscribeRequest; response: Record<string, unknown> };
  };
  "/v1/ready": {
    get: { request: unknown; response: unknown };
  };
  "/v1/recommend": {
    post: { request: RecommendRequest; response: RecommendResponse };
  };
  "/v1/review/audit": {
    get: { request: unknown; response: Record<string, unknown> };
  };
  "/v1/review/badge": {
    get: { request: unknown; response: Record<string, unknown> };
  };
  "/v1/review/export": {
    get: { request: unknown; response: Record<string, unknown> };
  };
  "/v1/review/items": {
    get: { request: unknown; response: Record<string, unknown> };
  };
  "/v1/review/items/{item_id}": {
    post: { request: ReviewDecisionRequest; response: Record<string, unknown> };
  };
  "/v1/share/text": {
    get: { request: unknown; response: ShareTextResponse };
  };
  "/v1/soil-card/parse": {
    post: { request: unknown; response: SoilCardParseResponse };
  };
  "/v1/soil/estimate": {
    get: { request: unknown; response: SoilEstimateResponse };
  };
  "/v1/stats": {
    get: { request: unknown; response: StatsResponse };
  };
  "/v1/understand": {
    post: { request: VoiceUnderstandRequest; response: VoiceUnderstandResponse };
  };
  "/v1/version": {
    get: { request: unknown; response: Record<string, unknown> };
  };
  "/v1/voice/speak": {
    post: { request: VoiceSpeakRequest; response: VoiceSpeakResponse };
  };
  "/v1/voice/transcribe": {
    post: { request: unknown; response: VoiceTranscribeResponse };
  };
  "/v1/weather": {
    get: { request: unknown; response: WeatherResponse };
  };
  "/v1/whatsapp/media/{token}.png": {
    get: { request: unknown; response: unknown };
  };
  "/v1/whatsapp/webhook": {
    get: { request: unknown; response: unknown };
    post: { request: unknown; response: Record<string, unknown> };
  };
}
