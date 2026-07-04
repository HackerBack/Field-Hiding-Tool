import { apiBlob, apiRequest } from "./client";

export type RiskLevel = "low" | "medium" | "high";
export type RedactionMethod = "placeholder" | "mask" | "black_box";

export interface FileUploadResponse {
  task_id: string;
  original_filename: string;
  file_ext: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  status: string;
  created_at: string;
}

export interface FileTaskSummary extends FileUploadResponse {
  updated_at: string;
  parsed_item_count?: number | null;
  preview_match_count?: number | null;
  redaction_count?: number | null;
  total_match_count?: number | null;
  excluded_match_count?: number | null;
  fallback_redaction_count?: number | null;
  verification_checked?: boolean | null;
  verification_passed?: boolean | null;
  verification_remaining_match_count?: number | null;
}

export interface FileTaskListResponse {
  items: FileTaskSummary[];
  total: number;
}

export interface KeywordRule {
  rule_id: string;
  label: string;
  match_type: "keyword";
  pattern: string;
  risk_level: RiskLevel;
  redaction_method: RedactionMethod;
}

export interface ParsedTextItem {
  item_id: string;
  location_type: string;
  index_path: string;
  text: string;
  page_number?: number | null;
  bbox?: number[] | null;
}

export interface ParseResponse {
  task_id: string;
  file_ext: string;
  status: string;
  items: ParsedTextItem[];
  item_count: number;
  parse_warning?: string | null;
}

export interface PreviewMatch {
  match_id: string;
  rule_id: string;
  label: string;
  risk_level: RiskLevel;
  redaction_method: RedactionMethod;
  location_type: string;
  item_id: string;
  index_path: string;
  start: number;
  end: number;
  matched_text_preview: string;
  context_before: string;
  context_after: string;
  confirmed: boolean;
  page_number?: number;
  bbox?: number[];
  bbox_source?: "search_for" | "span_estimated" | "line_fallback" | string;
  line_bbox?: number[];
}

export interface RedactionVerificationMatch {
  rule_id: string;
  label?: string | null;
  location_type: string;
  item_id: string;
  index_path: string;
  page_number?: number | null;
  context_before: string;
  matched_text_preview: string;
  context_after: string;
}

export interface RedactionVerificationResult {
  checked: boolean;
  passed: boolean;
  remaining_match_count: number;
  remaining_matches: RedactionVerificationMatch[];
  possible_allowed_remaining_count: number;
  warning?: string | null;
}

export interface PreviewResponse {
  task_id: string;
  file_ext: string;
  status: string;
  match_count: number;
  matches: PreviewMatch[];
}

export interface RedactResponse {
  task_id: string;
  file_ext: string;
  status: string;
  redacted_file: {
    export_id: string;
    filename: string;
    file_ext: string;
    size_bytes: number;
    sha256: string;
    created_at: string;
  };
  redaction_count: number;
  total_match_count: number;
  excluded_match_count: number;
  skipped_unknown_match_ids: string[];
  fallback_redaction_count?: number;
  verification?: RedactionVerificationResult | null;
}

export async function uploadFile(file: File): Promise<FileUploadResponse> {
  const formData = new FormData();
  formData.append("file", file);
  return apiRequest<FileUploadResponse>("/api/files", {
    method: "POST",
    body: formData,
  });
}

export async function listFileTasks(): Promise<FileTaskListResponse> {
  return apiRequest<FileTaskListResponse>("/api/files");
}

export async function parseFile(taskId: string): Promise<ParseResponse> {
  return apiRequest<ParseResponse>(`/api/files/${taskId}/parse`, {
    method: "POST",
  });
}

export async function previewFile(taskId: string, rules: KeywordRule[]): Promise<PreviewResponse> {
  return apiRequest<PreviewResponse>(`/api/files/${taskId}/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      rules,
      context_chars: 20,
      case_sensitive: false,
    }),
  });
}

export async function redactFile(
  taskId: string,
  rules: KeywordRule[],
  excludeMatchIds: string[] = [],
): Promise<RedactResponse> {
  return apiRequest<RedactResponse>(`/api/files/${taskId}/redact`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      rules,
      case_sensitive: false,
      exclude_match_ids: excludeMatchIds,
    }),
  });
}

export function downloadRedactedFile(taskId: string) {
  return apiBlob(`/api/files/${taskId}/redacted/download`);
}
