import { ChangeEvent, useMemo, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  ListChecks,
  Plus,
  ShieldCheck,
  Trash2,
  UploadCloud,
} from "lucide-react";
import {
  downloadRedactedFile,
  KeywordRule,
  FileTaskSummary,
  PreviewResponse,
  RedactResponse,
  RedactionMethod,
  RiskLevel,
  ParsedTextItem,
  uploadFile,
  listFileTasks,
  parseFile,
  previewFile,
  redactFile,
  FileUploadResponse,
} from "./api/files";

interface SensitiveRuleTemplate {
  label: string;
  risk_level: RiskLevel;
  default_method_docx: RedactionMethod;
  default_method_pdf: RedactionMethod;
  placeholder_hint: string;
}

interface SensitiveRuleTemplateGroup {
  title: string;
  description: string;
  templates: SensitiveRuleTemplate[];
}

interface SavedRulePlan {
  id: string;
  name: string;
  rules: KeywordRule[];
  created_at: string;
  updated_at?: string;
}

interface ExternalIntegrationContext {
  sourceName: string;
  externalTaskId?: string;
  returnUrl?: string;
}

interface ProcessingRecord {
  task_id: string;
  original_filename: string;
  file_ext: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  status: string;
  created_at?: string;
  updated_at: string;
  parsed_item_count?: number;
  preview_match_count?: number;
  redaction_count?: number;
  total_match_count?: number;
  excluded_match_count?: number;
  fallback_redaction_count?: number;
  verification_passed?: boolean;
  verification_remaining_match_count?: number;
}

interface DetectedTemplateCandidate {
  value: string;
  count: number;
}

const RULE_PRESETS_STORAGE_KEY = "field-hiding-tool.rule-presets";
const TASK_RECORDS_STORAGE_KEY = "field-hiding-tool.task-records";

const templateGroups: SensitiveRuleTemplateGroup[] = [
  {
    title: "通用信息",
    description: "适用于多数业务文件中的个人、联系方式和地址类字段。",
    templates: [
      { label: "联系人", risk_level: "medium", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的联系人" },
      { label: "联系电话", risk_level: "high", default_method_docx: "mask", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的联系电话" },
      { label: "身份证号", risk_level: "high", default_method_docx: "mask", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的身份证号" },
      { label: "地址", risk_level: "medium", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的地址" },
      { label: "电子邮箱", risk_level: "medium", default_method_docx: "mask", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的电子邮箱" },
    ],
  },
  {
    title: "采购文件",
    description: "面向招采、比选、投标资料中的单位、项目和报价信息。",
    templates: [
      { label: "采购人名称", risk_level: "high", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的采购人名称" },
      { label: "采购代理机构", risk_level: "high", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的采购代理机构" },
      { label: "供应商名称", risk_level: "high", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的供应商名称" },
      { label: "统一社会信用代码", risk_level: "high", default_method_docx: "mask", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的统一社会信用代码" },
      { label: "预算金额", risk_level: "high", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的预算金额" },
      { label: "投标报价", risk_level: "high", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的投标报价" },
      { label: "项目编号", risk_level: "high", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的项目编号" },
    ],
  },
  {
    title: "合同文件",
    description: "适用于合同、协议、补充条款中的主体和履约信息。",
    templates: [
      { label: "合同编号", risk_level: "high", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的合同编号" },
      { label: "甲方名称", risk_level: "high", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的甲方名称" },
      { label: "乙方名称", risk_level: "high", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的乙方名称" },
      { label: "签约金额", risk_level: "high", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的签约金额" },
      { label: "履约联系人", risk_level: "medium", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的履约联系人" },
    ],
  },
  {
    title: "财务文件",
    description: "适用于付款、发票、对账等资料中的收付款信息。",
    templates: [
      { label: "银行账号", risk_level: "high", default_method_docx: "mask", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的银行账号" },
      { label: "开户行", risk_level: "medium", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的开户行" },
      { label: "发票抬头", risk_level: "medium", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的发票抬头" },
      { label: "纳税人识别号", risk_level: "high", default_method_docx: "mask", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的纳税人识别号" },
      { label: "收款单位", risk_level: "high", default_method_docx: "placeholder", default_method_pdf: "black_box", placeholder_hint: "请输入需要隐藏的收款单位" },
    ],
  },
];

const sensitiveRuleTemplates: SensitiveRuleTemplate[] = templateGroups.flatMap((group) => group.templates);

const ruleTypes = ["联系人", "联系电话", "身份证号", "统一社会信用代码", "银行账号", "合同编号"];

const formatBytes = (size: number) => {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / 1024 / 1024).toFixed(1)} MB`;
};

const formatFingerprint = (value: string) => (value.length > 20 ? `${value.slice(0, 12)}...${value.slice(-8)}` : value);

const fallbackDownloadName = (filename?: string, fileExt = ".docx") => {
  const safe = filename || `脱敏文件${fileExt}`;
  return `${safe.replace(/\.[^.]+$/, "")}_已脱敏${fileExt}`;
};

const getFileTypeLabel = (fileExt?: string) => {
  if (fileExt === ".pdf") return "PDF";
  if (fileExt === ".docx") return "DOCX";
  return "未上传";
};

const getTaskVerificationLabel = (record: ProcessingRecord) => {
  if (typeof record.verification_passed !== "boolean") return "未复检";
  return record.verification_passed ? "复检通过" : "复检未通过";
};

const getTaskDownloadLabel = (record: ProcessingRecord) =>
  record.status === "redacted" ? "可下载脱敏文件" : "待生成脱敏文件";

const getStatusLabel = (statusValue?: string) => {
  const labels: Record<string, string> = {
    uploaded: "已上传",
    parsed: "已解析",
    previewed: "已生成预览",
    redacted: "已生成脱敏文件",
    failed: "处理失败",
  };
  return statusValue ? labels[statusValue] ?? statusValue : "未知状态";
};

const getRiskLevelLabel = (riskLevelValue: RiskLevel | string) => {
  const labels: Record<string, string> = {
    low: "低风险",
    medium: "中风险",
    high: "高风险",
  };
  return labels[riskLevelValue] ?? riskLevelValue;
};

const getRedactionMethodLabel = (method: RedactionMethod | string) => {
  const labels: Record<string, string> = {
    placeholder: "占位符替换",
    mask: "固定掩码",
    black_box: "黑块遮盖",
  };
  return labels[method] ?? method;
};

const getLocationTypeLabel = (locationType: string) => {
  const labels: Record<string, string> = {
    paragraph: "正文段落",
    table_cell: "表格单元格",
    header: "页眉",
    footer: "页脚",
    pdf_text_line: "PDF 文本行",
  };
  return labels[locationType] ?? locationType;
};

const getRedactedFileDisplayName = (filename: string, originalFilename?: string, fileExt = ".docx") => {
  if (originalFilename) return fallbackDownloadName(originalFilename, fileExt);
  return filename.replace("_redacted", "_已脱敏");
};

const getDefaultRedactionMethod = (fileExt?: string): RedactionMethod => (fileExt === ".pdf" ? "black_box" : "placeholder");

const adaptRuleMethod = (rule: KeywordRule, fileExt?: string): KeywordRule => {
  if (fileExt === ".pdf") return { ...rule, redaction_method: "black_box" };
  if (rule.redaction_method === "black_box") return { ...rule, redaction_method: "placeholder" };
  return rule;
};

const normalizeRuleIds = (rules: KeywordRule[], fileExt?: string) =>
  rules.map((rule, index) => adaptRuleMethod({ ...rule, rule_id: `rule-${index + 1}` }, fileExt));

const readSavedRulePlans = (): SavedRulePlan[] => {
  try {
    const rawValue = localStorage.getItem(RULE_PRESETS_STORAGE_KEY);
    if (!rawValue) return [];
    const parsed = JSON.parse(rawValue);
    if (!Array.isArray(parsed)) return [];

    return parsed
      .filter((plan): plan is SavedRulePlan => {
        return (
          typeof plan?.id === "string" &&
          typeof plan?.name === "string" &&
          Array.isArray(plan?.rules) &&
          typeof plan?.created_at === "string"
        );
      })
      .map((plan) => ({ ...plan, rules: normalizeRuleIds(plan.rules) }));
  } catch {
    return [];
  }
};

const writeSavedRulePlans = (plans: SavedRulePlan[]) => {
  localStorage.setItem(RULE_PRESETS_STORAGE_KEY, JSON.stringify(plans));
};

const readProcessingRecords = (): ProcessingRecord[] => {
  try {
    const rawValue = localStorage.getItem(TASK_RECORDS_STORAGE_KEY);
    if (!rawValue) return [];
    const parsed = JSON.parse(rawValue);
    if (!Array.isArray(parsed)) return [];

    return parsed.filter((record): record is ProcessingRecord => {
      return (
        typeof record?.task_id === "string" &&
        typeof record?.original_filename === "string" &&
        typeof record?.file_ext === "string" &&
        typeof record?.content_type === "string" &&
        typeof record?.size_bytes === "number" &&
        typeof record?.sha256 === "string" &&
        typeof record?.status === "string" &&
        typeof record?.updated_at === "string"
      );
    });
  } catch {
    return [];
  }
};

const writeProcessingRecords = (records: ProcessingRecord[]) => {
  localStorage.setItem(TASK_RECORDS_STORAGE_KEY, JSON.stringify(records));
};

const buildProcessingRecord = (
  task: FileUploadResponse | FileTaskSummary,
  overrides: Partial<ProcessingRecord> = {},
): ProcessingRecord => {
  const summary = "updated_at" in task ? task : undefined;
  return {
    task_id: task.task_id,
    original_filename: task.original_filename,
    file_ext: task.file_ext,
    content_type: task.content_type,
    size_bytes: task.size_bytes,
    sha256: task.sha256,
    status: overrides.status ?? task.status,
    created_at: task.created_at,
    updated_at: summary?.updated_at ?? new Date().toISOString(),
    parsed_item_count: summary?.parsed_item_count ?? undefined,
    preview_match_count: summary?.preview_match_count ?? undefined,
    redaction_count: summary?.redaction_count ?? undefined,
    total_match_count: summary?.total_match_count ?? undefined,
    excluded_match_count: summary?.excluded_match_count ?? undefined,
    fallback_redaction_count: summary?.fallback_redaction_count ?? undefined,
    verification_passed: summary?.verification_passed ?? undefined,
    verification_remaining_match_count: summary?.verification_remaining_match_count ?? undefined,
    ...overrides,
  };
};

const sanitizeExternalText = (value: string | null | undefined, fallback = "") => {
  const normalized = value?.trim() ?? "";
  return (normalized || fallback).slice(0, 80);
};

const getAllowedReturnOrigins = () =>
  String(import.meta.env.VITE_ALLOWED_RETURN_ORIGINS ?? "")
    .split(",")
    .map((origin) => origin.trim())
    .filter(Boolean);

const getSafeReturnUrl = (value: string | null) => {
  if (!value) return undefined;
  try {
    const url = new URL(value, window.location.origin);
    if (url.protocol !== "http:" && url.protocol !== "https:") return undefined;
    const allowedOrigins = getAllowedReturnOrigins();
    if (allowedOrigins.length > 0 && !allowedOrigins.includes(url.origin)) return undefined;
    return url.toString();
  } catch {
    return undefined;
  }
};

const readExternalIntegrationContext = (): ExternalIntegrationContext | null => {
  const params = new URLSearchParams(window.location.search);
  const sourceName = sanitizeExternalText(params.get("source") ?? params.get("source_name"), "外部系统");
  const externalTaskId = sanitizeExternalText(params.get("external_task_id") ?? params.get("externalTaskId"));
  const returnUrl = getSafeReturnUrl(params.get("return_url"));

  if (!params.has("source") && !params.has("source_name") && !externalTaskId && !returnUrl) {
    return null;
  }

  return {
    sourceName,
    externalTaskId: externalTaskId || undefined,
    returnUrl,
  };
};

const buildExternalReturnUrl = (
  context: ExternalIntegrationContext | null,
  redactResult: RedactResponse | null,
) => {
  if (!context?.returnUrl || !redactResult) return "";

  const url = new URL(context.returnUrl);
  url.searchParams.set("field_hiding_status", redactResult.status);
  url.searchParams.set("field_hiding_task_id", redactResult.task_id);
  url.searchParams.set("file_ext", redactResult.file_ext);
  url.searchParams.set("redaction_count", String(redactResult.redaction_count));
  if (context.externalTaskId) {
    url.searchParams.set("external_task_id", context.externalTaskId);
  }
  if (redactResult.verification?.checked) {
    url.searchParams.set("verification_passed", String(redactResult.verification.passed));
  }

  return url.toString();
};

const getTemplateMethod = (template: SensitiveRuleTemplate, fileExt?: string) =>
  fileExt === ".pdf" ? template.default_method_pdf : template.default_method_docx;

const getPatternPlaceholder = (label: string) => {
  const template = sensitiveRuleTemplates.find((item) => item.label === label.trim());
  return template?.placeholder_hint ?? `请输入需要隐藏的${label.trim() || "关键词"}`;
};

const getBboxSourceLabel = (source?: string) => {
  if (source === "search_for") return "关键词坐标";
  if (source === "span_estimated") return "估算坐标";
  if (source === "line_fallback") return "行级兜底坐标";
  return source || "坐标来源未知";
};

const getVerificationWarningLabel = (warning?: string | null) => {
  if (!warning) return "";
  if (warning.includes("intentionally excluded")) {
    return "部分残留可能来自你主动选择保留原文的命中项。";
  }
  if (warning.includes("still contains configured sensitive keywords")) {
    return "脱敏文件中仍检测到本次配置的关键词，请复核规则和导出文件。";
  }
  return warning;
};

const formatBbox = (bbox?: number[]) => (bbox?.length ? `[${bbox.map((value) => Number(value.toFixed(2))).join(", ")}]` : "暂无坐标");

const fieldAliases: Record<string, string[]> = {
  联系电话: ["联系电话", "电话", "手机号", "手机号码", "联系方式"],
  采购人名称: ["采购人名称", "采购人", "采购单位", "采购单位名称"],
  采购代理机构: ["采购代理机构", "代理机构", "采购代理"],
  供应商名称: ["供应商名称", "供应商", "投标人名称", "投标人"],
  统一社会信用代码: ["统一社会信用代码", "社会信用代码", "信用代码"],
  预算金额: ["预算金额", "预算价", "预算"],
  投标报价: ["投标报价", "报价", "投标金额"],
  项目编号: ["项目编号", "项目编码", "采购编号"],
  合同编号: ["合同编号", "合同号"],
  甲方名称: ["甲方名称", "甲方"],
  乙方名称: ["乙方名称", "乙方"],
  签约金额: ["签约金额", "合同金额", "签订金额"],
  履约联系人: ["履约联系人", "履约联系人姓名"],
  银行账号: ["银行账号", "账号", "账户"],
  开户行: ["开户行", "开户银行"],
  发票抬头: ["发票抬头", "抬头"],
  纳税人识别号: ["纳税人识别号", "纳税识别号", "税号"],
  收款单位: ["收款单位", "收款人"],
};

const getFieldAliases = (label: string) => Array.from(new Set([label, ...(fieldAliases[label] ?? [])]));

const escapeRegExp = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

const cleanDetectedValue = (value: string) =>
  value
    .replace(/^[\s:：\-—_、，,；;。|]+/, "")
    .replace(/[\s，,；;。|]+$/, "")
    .trim();

const isUsableDetectedValue = (value: string, aliases: string[]) => {
  if (!value || value.length < 2 || value.length > 80) return false;
  return !aliases.some((alias) => value === alias || value.includes(`${alias}：`) || value.includes(`${alias}:`));
};

const detectFieldValuesFromText = (text: string, aliases: string[]) => {
  const normalized = text.replace(/\s+/g, " ").trim();
  if (!normalized) return [];
  const detectedValues: string[] = [];
  const pushDetectedValue = (value: string) => {
    const detected = cleanDetectedValue(value);
    if (isUsableDetectedValue(detected, aliases)) {
      detectedValues.push(detected);
    }
  };

  for (const alias of aliases) {
    const pattern = new RegExp(`${escapeRegExp(alias)}\\s*[：:]\\s*([^，,；;。\\n\\r]+)`, "g");
    for (const match of normalized.matchAll(pattern)) {
      pushDetectedValue(match[1] ?? "");
    }
  }

  for (const alias of aliases) {
    const pattern = new RegExp(`${escapeRegExp(alias)}\\s+([^，,；;。\\n\\r]+)`, "g");
    for (const match of normalized.matchAll(pattern)) {
      pushDetectedValue(match[1] ?? "");
    }
  }

  return detectedValues;
};

const detectTemplateCandidates = (template: SensitiveRuleTemplate, items: ParsedTextItem[]) => {
  const aliases = getFieldAliases(template.label);
  const candidateMap = new Map<string, number>();
  const addCandidate = (value: string) => {
    const detected = cleanDetectedValue(value);
    if (!isUsableDetectedValue(detected, aliases)) return;
    candidateMap.set(detected, (candidateMap.get(detected) ?? 0) + 1);
  };

  for (const item of items) {
    detectFieldValuesFromText(item.text, aliases).forEach(addCandidate);
  }

  for (let index = 0; index < items.length - 1; index += 1) {
    const current = items[index].text.trim();
    const next = cleanDetectedValue(items[index + 1].text);
    if (aliases.some((alias) => current === alias || current === `${alias}：` || current === `${alias}:`)) {
      addCandidate(next);
    }
  }

  return Array.from(candidateMap.entries()).map(([value, count]) => ({ value, count }));
};

const detectTemplatePattern = (template: SensitiveRuleTemplate, items: ParsedTextItem[]) => {
  const [firstCandidate] = detectTemplateCandidates(template, items);
  return firstCandidate?.value ?? "";
};

const normalizeErrorMessage = (err: unknown, fallback: string) => {
  const message = err instanceof Error ? err.message : fallback;
  return message.includes("No extractable text found") || message.includes("OCR is not supported")
    ? "扫描版 PDF 暂不支持。请上传可复制文本型 PDF。"
    : message;
};

function App() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadedTask, setUploadedTask] = useState<FileUploadResponse | null>(null);
  const [rules, setRules] = useState<KeywordRule[]>([]);
  const [label, setLabel] = useState("");
  const [pattern, setPattern] = useState("");
  const [riskLevel, setRiskLevel] = useState<RiskLevel>("high");
  const [redactionMethod, setRedactionMethod] = useState<RedactionMethod>("placeholder");
  const [previewResult, setPreviewResult] = useState<PreviewResponse | null>(null);
  const [confirmedMatchIds, setConfirmedMatchIds] = useState<string[]>([]);
  const [redactResult, setRedactResult] = useState<RedactResponse | null>(null);
  const [parsedTextCache, setParsedTextCache] = useState<{ taskId: string; items: ParsedTextItem[] } | null>(null);
  const [detectedTemplateCandidates, setDetectedTemplateCandidates] = useState<DetectedTemplateCandidate[]>([]);
  const [loading, setLoading] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [rulePlanName, setRulePlanName] = useState("");
  const [savedRulePlans, setSavedRulePlans] = useState<SavedRulePlan[]>(() => readSavedRulePlans());
  const [processingRecords, setProcessingRecords] = useState<ProcessingRecord[]>(() => readProcessingRecords());
  const [taskCenterOpen, setTaskCenterOpen] = useState(false);
  const [taskSearch, setTaskSearch] = useState("");
  const [taskFileTypeFilter, setTaskFileTypeFilter] = useState("all");
  const [taskStatusFilter, setTaskStatusFilter] = useState("all");
  const [selectedTaskDetailId, setSelectedTaskDetailId] = useState<string | null>(null);
  const [integrationContext] = useState<ExternalIntegrationContext | null>(() => readExternalIntegrationContext());
  const isPdfTask = uploadedTask?.file_ext === ".pdf";
  const fileTypeLabel = getFileTypeLabel(uploadedTask?.file_ext);
  const selectedMethod = isPdfTask ? "black_box" : redactionMethod;
  const verificationFailed = redactResult?.verification?.checked === true && redactResult.verification.passed === false;
  const downloadButtonLabel = verificationFailed ? "仍要下载脱敏文件" : isPdfTask ? "下载脱敏 PDF" : "下载脱敏文件";
  const externalReturnUrl = useMemo(
    () => buildExternalReturnUrl(integrationContext, redactResult),
    [integrationContext, redactResult],
  );

  const confirmedMatchCount = previewResult
    ? previewResult.matches.filter((match) => confirmedMatchIds.includes(match.match_id)).length
    : 0;
  const excludedMatchCount = previewResult ? previewResult.matches.length - confirmedMatchCount : 0;
  const filteredProcessingRecords = useMemo(() => {
    const search = taskSearch.trim().toLowerCase();
    return processingRecords.filter((record) => {
      const matchesType =
        taskFileTypeFilter === "all" ||
        (taskFileTypeFilter === "docx" && record.file_ext === ".docx") ||
        (taskFileTypeFilter === "pdf" && record.file_ext === ".pdf");
      const matchesStatus = taskStatusFilter === "all" || record.status === taskStatusFilter;
      const matchesSearch =
        !search ||
        record.original_filename.toLowerCase().includes(search) ||
        record.task_id.toLowerCase().includes(search) ||
        record.sha256.toLowerCase().includes(search);
      return matchesType && matchesStatus && matchesSearch;
    });
  }, [processingRecords, taskFileTypeFilter, taskSearch, taskStatusFilter]);
  const selectedTaskDetail = selectedTaskDetailId
    ? processingRecords.find((record) => record.task_id === selectedTaskDetailId) ?? null
    : null;
  const activeStageIndex = redactResult ? 3 : previewResult ? 2 : uploadedTask ? 1 : 0;

  const stages = useMemo(
    () => [
      { label: "上传文件", icon: UploadCloud, status: uploadedTask ? "完成" : "当前" },
      { label: "隐藏规则", icon: ListChecks, status: rules.length ? `${rules.length} 条` : "待配置" },
      { label: "命中预览", icon: Eye, status: previewResult ? `${previewResult.match_count} 处` : "待生成" },
      { label: "导出结果", icon: Download, status: redactResult ? "已生成" : "待处理" },
    ],
    [previewResult, redactResult, rules.length, uploadedTask],
  );

  const clearError = () => setError("");
  const clearMessages = () => {
    setError("");
    setNotice("");
  };

  const clearPreviewState = () => {
    setPreviewResult(null);
    setConfirmedMatchIds([]);
    setRedactResult(null);
  };

  const clearDocumentState = () => {
    clearPreviewState();
    setParsedTextCache(null);
    setDetectedTemplateCandidates([]);
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    clearMessages();
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
    setUploadedTask(null);
    clearDocumentState();
  };

  const handleUpload = async () => {
    clearMessages();
    if (!selectedFile) {
      setError("请先选择 DOCX 或 PDF 文件。");
      return;
    }
    const lowerName = selectedFile.name.toLowerCase();
    if (!lowerName.endsWith(".docx") && !lowerName.endsWith(".pdf")) {
      setError("当前前端支持上传 DOCX 或 PDF 文件。");
      return;
    }

    setLoading("uploading");
    try {
      const result = await uploadFile(selectedFile);
      setUploadedTask(result);
      clearDocumentState();
      const nextMethod = getDefaultRedactionMethod(result.file_ext);
      setRedactionMethod(nextMethod);
      setRules((current) => current.map((rule) => adaptRuleMethod(rule, result.file_ext)));
      upsertProcessingRecord(buildProcessingRecord(result));
    } catch (err) {
      setError(normalizeErrorMessage(err, "上传失败"));
    } finally {
      setLoading("");
    }
  };

  const handleAddRule = () => {
    clearMessages();
    if (!pattern.trim()) {
      setError("请输入要隐藏的关键词。");
      return;
    }

    const rule: KeywordRule = {
      rule_id: `rule-${rules.length + 1}`,
      label: label.trim() || "敏感字段",
      match_type: "keyword",
      pattern: pattern.trim(),
      risk_level: riskLevel,
      redaction_method: selectedMethod,
    };
    setRules((current) => [...current, rule]);
    setLabel("");
    setPattern("");
    setDetectedTemplateCandidates([]);
    clearPreviewState();
  };

  const handleDeleteRule = (ruleId: string) => {
    setRules((current) => current.filter((item) => item.rule_id !== ruleId));
    setDetectedTemplateCandidates([]);
    clearPreviewState();
  };

  const buildTemplateRule = (template: SensitiveRuleTemplate, index: number, detectedPattern = ""): KeywordRule => ({
    rule_id: `rule-${index}`,
    label: template.label,
    match_type: "keyword",
    pattern: detectedPattern,
    risk_level: template.risk_level,
    redaction_method: getTemplateMethod(template, uploadedTask?.file_ext),
  });

  const getParsedTextItems = async () => {
    if (!uploadedTask) return [];
    if (parsedTextCache?.taskId === uploadedTask.task_id) return parsedTextCache.items;

    const result = await parseFile(uploadedTask.task_id);
    setParsedTextCache({ taskId: uploadedTask.task_id, items: result.items });
    upsertProcessingRecord(
      buildProcessingRecord(uploadedTask, {
        status: result.status,
        parsed_item_count: result.item_count,
      }),
    );
    return result.items;
  };

  const handleAddTemplateRule = async (template: SensitiveRuleTemplate) => {
    clearMessages();
    let candidates: DetectedTemplateCandidate[] = [];
    if (uploadedTask) {
      setLoading("detecting");
      try {
        const items = await getParsedTextItems();
        candidates = detectTemplateCandidates(template, items);
      } catch (err) {
        setError(normalizeErrorMessage(err, "自动识别失败"));
        setLoading("");
        return;
      } finally {
        setLoading("");
      }
    }

    const detectedPattern = candidates[0]?.value ?? "";
    setLabel(template.label);
    setPattern(detectedPattern);
    setRiskLevel(template.risk_level);
    setRedactionMethod(getTemplateMethod(template, uploadedTask?.file_ext));
    setDetectedTemplateCandidates(candidates);
    setNotice(
      uploadedTask
        ? detectedPattern
          ? candidates.length > 1
            ? `已自动识别“${template.label}”的 ${candidates.length} 个候选值，请选择后点击“添加规则”。`
            : `已自动识别“${template.label}”：${detectedPattern}。请确认后点击“添加规则”。`
          : `未在文件中自动识别到“${template.label}”，请手动填写关键词后点击“添加规则”。`
        : `已选择模板“${template.label}”，请填写关键词后点击“添加规则”。`,
    );
  };

  const handleAddHighRiskTemplates = async () => {
    clearMessages();
    const highRiskTemplates = sensitiveRuleTemplates.filter((template) => template.risk_level === "high");
    let parsedItems: ParsedTextItem[] = [];
    if (uploadedTask) {
      setLoading("detecting");
      try {
        parsedItems = await getParsedTextItems();
      } catch (err) {
        setError(normalizeErrorMessage(err, "自动识别失败"));
        setLoading("");
        return;
      } finally {
        setLoading("");
      }
    }

    const nextRules = [...rules];
    let skipped = false;
    let detectedCount = 0;
    highRiskTemplates.forEach((template) => {
      const hasEmptyDuplicate = nextRules.some((rule) => rule.label === template.label && !rule.pattern.trim());
      if (hasEmptyDuplicate) {
        skipped = true;
        return;
      }
      const detectedPattern = uploadedTask ? detectTemplatePattern(template, parsedItems) : "";
      if (detectedPattern) detectedCount += 1;
      nextRules.push(buildTemplateRule(template, nextRules.length + 1, detectedPattern));
    });
    setRules(nextRules);
    const messages = [];
    if (skipped) {
      messages.push("已跳过重复的空关键词模板规则。");
    }
    if (uploadedTask) {
      messages.push(`已自动识别并填充 ${detectedCount} 条高风险模板。`);
    }
    if (messages.length) {
      setNotice(messages.join(""));
    }
    clearPreviewState();
  };

  const handleRulePatternChange = (ruleId: string, nextPattern: string) => {
    clearMessages();
    setRules((current) => current.map((rule) => (rule.rule_id === ruleId ? { ...rule, pattern: nextPattern } : rule)));
    clearPreviewState();
  };

  const persistRulePlans = (nextPlans: SavedRulePlan[]) => {
    setSavedRulePlans(nextPlans);
    writeSavedRulePlans(nextPlans);
  };

  const persistProcessingRecords = (nextRecords: ProcessingRecord[]) => {
    setProcessingRecords(nextRecords);
    writeProcessingRecords(nextRecords);
  };

  const upsertProcessingRecord = (record: ProcessingRecord) => {
    setProcessingRecords((current) => {
      const existing = current.find((item) => item.task_id === record.task_id);
      const merged = {
        ...existing,
        ...record,
        updated_at: record.updated_at || new Date().toISOString(),
      };
      const nextRecords = [merged, ...current.filter((item) => item.task_id !== record.task_id)].slice(0, 10);
      writeProcessingRecords(nextRecords);
      return nextRecords;
    });
  };

  const mergeProcessingRecords = (records: ProcessingRecord[]) => {
    const byTaskId = new Map<string, ProcessingRecord>();
    processingRecords.forEach((record) => byTaskId.set(record.task_id, record));
    records.forEach((record) => {
      byTaskId.set(record.task_id, { ...byTaskId.get(record.task_id), ...record });
    });
    const nextRecords = Array.from(byTaskId.values())
      .sort((left, right) => right.updated_at.localeCompare(left.updated_at))
      .slice(0, 10);
    persistProcessingRecords(nextRecords);
  };

  const handleSyncProcessingRecords = async () => {
    clearMessages();
    setLoading("syncing");
    try {
      const result = await listFileTasks();
      const syncedRecords = result.items.map((task) =>
        buildProcessingRecord(task, {
          updated_at: task.updated_at,
          parsed_item_count: task.parsed_item_count ?? undefined,
          preview_match_count: task.preview_match_count ?? undefined,
          redaction_count: task.redaction_count ?? undefined,
          total_match_count: task.total_match_count ?? undefined,
          excluded_match_count: task.excluded_match_count ?? undefined,
          fallback_redaction_count: task.fallback_redaction_count ?? undefined,
          verification_passed: task.verification_passed ?? undefined,
          verification_remaining_match_count: task.verification_remaining_match_count ?? undefined,
        }),
      );
      mergeProcessingRecords(syncedRecords);
      setNotice(`已同步 ${result.total} 条任务记录。`);
    } catch (err) {
      setError(normalizeErrorMessage(err, "同步任务中心失败"));
    } finally {
      setLoading("");
    }
  };

  const handleSaveRulePlan = () => {
    clearMessages();
    const name = rulePlanName.trim();
    if (!rules.length) {
      setError("请先添加至少一条规则后再保存方案。");
      return;
    }
    if (!name) {
      setError("请输入规则方案名称。");
      return;
    }

    const existingPlan = savedRulePlans.find((plan) => plan.name === name);
    const now = new Date().toISOString();
    const nextPlan: SavedRulePlan = {
      id: existingPlan?.id ?? `plan-${Date.now()}`,
      name,
      rules: normalizeRuleIds(rules),
      created_at: existingPlan?.created_at ?? now,
      updated_at: now,
    };
    const nextPlans = existingPlan
      ? savedRulePlans.map((plan) => (plan.id === existingPlan.id ? nextPlan : plan))
      : [nextPlan, ...savedRulePlans];

    persistRulePlans(nextPlans);
    setRulePlanName("");
    setNotice(`已保存规则方案：${name}。`);
  };

  const handleApplyRulePlan = (plan: SavedRulePlan) => {
    clearMessages();
    setRules(normalizeRuleIds(plan.rules, uploadedTask?.file_ext));
    clearPreviewState();
    setNotice(`已应用规则方案：${plan.name}。`);
  };

  const handleDeleteRulePlan = (planId: string) => {
    clearMessages();
    const plan = savedRulePlans.find((item) => item.id === planId);
    persistRulePlans(savedRulePlans.filter((item) => item.id !== planId));
    if (plan) {
      setNotice(`已删除规则方案：${plan.name}。`);
    }
  };

  const handleRestoreProcessingRecord = (record: ProcessingRecord) => {
    clearMessages();
    setSelectedFile(null);
    setUploadedTask({
      task_id: record.task_id,
      original_filename: record.original_filename,
      file_ext: record.file_ext,
      content_type: record.content_type,
      size_bytes: record.size_bytes,
      sha256: record.sha256,
      status: record.status,
      created_at: record.created_at ?? record.updated_at,
    });
    clearPreviewState();
    setTaskCenterOpen(false);
    setNotice(`已恢复处理记录：${record.original_filename}。`);
  };

  const handleDeleteProcessingRecord = (taskId: string) => {
    clearMessages();
    persistProcessingRecords(processingRecords.filter((record) => record.task_id !== taskId));
    if (selectedTaskDetailId === taskId) {
      setSelectedTaskDetailId(null);
    }
    setNotice("已删除处理记录。");
  };

  const getEmptyPatternLabels = () => rules.filter((rule) => !rule.pattern.trim()).map((rule) => rule.label);

  const handlePreview = async () => {
    clearMessages();
    if (!uploadedTask) {
      setError("请先上传 DOCX 或 PDF 文件。");
      return;
    }
    if (!rules.length) {
      setError("请至少添加一条规则。");
      return;
    }
    const emptyPatternLabels = getEmptyPatternLabels();
    if (emptyPatternLabels.length) {
      setError(`请先填写以下规则的关键词：${emptyPatternLabels.join("、")}。`);
      return;
    }

    setLoading("previewing");
    try {
      const result = await previewFile(uploadedTask.task_id, rules);
      setPreviewResult(result);
      setConfirmedMatchIds(result.matches.map((match) => match.match_id));
      setRedactResult(null);
      upsertProcessingRecord(
        buildProcessingRecord(uploadedTask, {
          status: result.status,
          preview_match_count: result.match_count,
        }),
      );
    } catch (err) {
      setError(normalizeErrorMessage(err, "生成预览失败"));
    } finally {
      setLoading("");
    }
  };

  const handleRedact = async () => {
    clearMessages();
    if (!uploadedTask) {
      setError("请先上传 DOCX 或 PDF 文件。");
      return;
    }
    if (!rules.length) {
      setError("请至少添加一条规则。");
      return;
    }
    const emptyPatternLabels = getEmptyPatternLabels();
    if (emptyPatternLabels.length) {
      setError(`请先填写以下规则的关键词：${emptyPatternLabels.join("、")}。`);
      return;
    }

    setLoading("redacting");
    try {
      const excludeMatchIds =
        previewResult?.matches
          .filter((match) => !confirmedMatchIds.includes(match.match_id))
          .map((match) => match.match_id) ?? [];
      const preparedRules = rules.map((rule) => adaptRuleMethod(rule, uploadedTask.file_ext));
      const result = await redactFile(uploadedTask.task_id, preparedRules, excludeMatchIds);
      setRedactResult(result);
      upsertProcessingRecord(
        buildProcessingRecord(uploadedTask, {
          status: result.status,
          redaction_count: result.redaction_count,
          total_match_count: result.total_match_count,
          excluded_match_count: result.excluded_match_count,
          fallback_redaction_count: result.fallback_redaction_count,
          verification_passed: result.verification?.checked ? result.verification.passed : undefined,
          verification_remaining_match_count: result.verification?.checked
            ? result.verification.remaining_match_count
            : undefined,
        }),
      );
    } catch (err) {
      setError(normalizeErrorMessage(err, "生成脱敏文件失败"));
    } finally {
      setLoading("");
    }
  };

  const toggleMatchConfirmation = (matchId: string) => {
    setConfirmedMatchIds((current) =>
      current.includes(matchId) ? current.filter((id) => id !== matchId) : [...current, matchId],
    );
    setRedactResult(null);
  };

  const selectAllMatches = () => {
    setConfirmedMatchIds(previewResult?.matches.map((match) => match.match_id) ?? []);
    setRedactResult(null);
  };

  const deselectAllMatches = () => {
    setConfirmedMatchIds([]);
    setRedactResult(null);
  };

  const handleDownload = async () => {
    clearMessages();
    if (!uploadedTask || !redactResult) return;

    setLoading("downloading");
    try {
      const { blob, filename } = await downloadRedactedFile(uploadedTask.task_id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename || fallbackDownloadName(uploadedTask.original_filename, uploadedTask.file_ext);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(normalizeErrorMessage(err, "下载失败"));
    } finally {
      setLoading("");
    }
  };

  return (
    <main className="app-shell">
      <aside className="sidebar" aria-label="流程导航">
        <div className="brand-block">
          <span className="brand-mark" aria-hidden="true">
            <ShieldCheck className="brand-shield" size={30} />
            <FileText className="brand-file" size={17} />
          </span>
          <div>
            <p className="eyebrow">字段隐藏平台</p>
            <h1>敏感字段隐藏平台</h1>
          </div>
        </div>

        <ol className="stage-list" aria-label="脱敏流程">
          {stages.map((stage, index) => {
            const Icon = stage.icon;
            const stageState = index < activeStageIndex ? "completed" : index === activeStageIndex ? "active" : "pending";
            return (
              <li
                aria-current={index === activeStageIndex ? "step" : undefined}
                className={`stage-item ${stageState}`}
                key={stage.label}
              >
                <span className="stage-index">{index + 1}</span>
                <Icon aria-hidden="true" className="stage-icon" size={17} />
                <span>{stage.label}</span>
                <small>{stage.status}</small>
              </li>
            );
          })}
        </ol>

        <a className="deerflow-signature" href="https://deerflow.tech" target="_blank" rel="noreferrer">
          技术支持：Deerflow
        </a>
      </aside>

      <section className="workspace">
        <header className="workspace-header">
          <div>
            <p className="eyebrow">本地文件脱敏处理</p>
            <h2>文件脱敏处理工作台</h2>
          </div>
          <div className="workspace-actions">
            <button type="button" onClick={() => setTaskCenterOpen((open) => !open)}>
              {taskCenterOpen ? "关闭任务中心" : "打开任务中心"}
            </button>
            <div className="security-pill">
              <ShieldCheck aria-hidden="true" size={18} />
              文件仅在本地/内网处理
            </div>
          </div>
        </header>

        {integrationContext && (
          <section className="integration-card" aria-label="外部系统集成信息">
            <div>
              <strong>来自外部系统：{integrationContext.sourceName}</strong>
              {integrationContext.externalTaskId && <span>外部任务：{integrationContext.externalTaskId}</span>}
              <p>完成脱敏后可带处理结果返回来源系统。</p>
            </div>
            {externalReturnUrl && (
              <a className="integration-return-link" href={externalReturnUrl}>
                返回 {integrationContext.sourceName}
              </a>
            )}
          </section>
        )}

        {error && <div className="error-banner">{error}</div>}
        {notice && <div className="notice-banner">{notice}</div>}

        {taskCenterOpen && (
          <section className="task-center-panel" aria-label="任务中心">
            <div className="task-center-heading">
              <div>
                <p className="eyebrow">任务中心</p>
                <h3>任务中心</h3>
                <p>集中查看本机与后端同步过的处理任务，快速筛选并恢复继续处理。</p>
              </div>
              <button disabled={loading === "syncing"} onClick={handleSyncProcessingRecords} type="button">
                {loading === "syncing" ? "同步中..." : "同步任务中心"}
              </button>
            </div>

            <div className="task-center-filters">
              <label>
                搜索任务
                <input
                  aria-label="搜索任务"
                  placeholder="文件名 / 任务编号 / 文件指纹"
                  value={taskSearch}
                  onChange={(event) => setTaskSearch(event.target.value)}
                />
              </label>
              <label>
                文件类型
                <select
                  aria-label="按文件类型筛选"
                  value={taskFileTypeFilter}
                  onChange={(event) => setTaskFileTypeFilter(event.target.value)}
                >
                  <option value="all">全部类型</option>
                  <option value="docx">DOCX</option>
                  <option value="pdf">PDF</option>
                </select>
              </label>
              <label>
                任务状态
                <select
                  aria-label="按状态筛选"
                  value={taskStatusFilter}
                  onChange={(event) => setTaskStatusFilter(event.target.value)}
                >
                  <option value="all">全部状态</option>
                  <option value="uploaded">已上传</option>
                  <option value="parsed">已解析</option>
                  <option value="previewed">已生成预览</option>
                  <option value="redacted">已生成脱敏文件</option>
                  <option value="failed">处理失败</option>
                </select>
              </label>
            </div>

            <div className="task-center-summary">
              <span>全部 {processingRecords.length} 项</span>
              <span>当前显示 {filteredProcessingRecords.length} 项</span>
            </div>

            {filteredProcessingRecords.length > 0 ? (
              <div className="task-table">
                {filteredProcessingRecords.map((record) => (
                  <article className="task-row" key={record.task_id}>
                    <div>
                      <strong>{record.original_filename}</strong>
                      <code>{record.task_id}</code>
                    </div>
                    <span>{getFileTypeLabel(record.file_ext)}</span>
                    <span>{getStatusLabel(record.status)}</span>
                    <span>{formatBytes(record.size_bytes)}</span>
                    <span>{record.preview_match_count ?? "-"} / {record.redaction_count ?? "-"}</span>
                    <span>{getTaskVerificationLabel(record)}</span>
                    <div className="task-row-actions">
                      <button
                        aria-label={`查看详情 ${record.task_id}`}
                        type="button"
                        onClick={() => setSelectedTaskDetailId(record.task_id)}
                      >
                        详情
                      </button>
                      <button
                        aria-label={`从任务中心恢复 ${record.task_id}`}
                        type="button"
                        onClick={() => handleRestoreProcessingRecord(record)}
                      >
                        恢复
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            ) : (
              <p className="muted">暂无符合条件的任务记录。</p>
            )}

            {selectedTaskDetail && (
              <section className="task-detail-panel" aria-label="任务详情">
                <div className="task-detail-heading">
                  <div>
                    <p className="eyebrow">任务详情</p>
                    <h3>任务详情</h3>
                    <strong>{selectedTaskDetail.original_filename}</strong>
                    <code>{selectedTaskDetail.task_id}</code>
                  </div>
                  <button type="button" onClick={() => setSelectedTaskDetailId(null)}>
                    关闭详情
                  </button>
                </div>

                <dl className="task-detail-grid">
                  <div>
                    <dt>文件类型</dt>
                    <dd>{getFileTypeLabel(selectedTaskDetail.file_ext)}</dd>
                  </div>
                  <div>
                    <dt>文件大小</dt>
                    <dd>{formatBytes(selectedTaskDetail.size_bytes)}</dd>
                  </div>
                  <div>
                    <dt>当前状态</dt>
                    <dd>{getStatusLabel(selectedTaskDetail.status)}</dd>
                  </div>
                  <div>
                    <dt>文件指纹</dt>
                    <dd title={selectedTaskDetail.sha256}>{formatFingerprint(selectedTaskDetail.sha256)}</dd>
                  </div>
                </dl>

                <div className="task-lifecycle">
                  <h4>生命周期追踪</h4>
                  <div className="task-lifecycle-steps">
                    <span>上传完成</span>
                    <span>
                      {typeof selectedTaskDetail.parsed_item_count === "number"
                        ? `文本解析 ${selectedTaskDetail.parsed_item_count} 项`
                        : "待文本解析"}
                    </span>
                    <span>
                      {typeof selectedTaskDetail.preview_match_count === "number"
                        ? `命中预览 ${selectedTaskDetail.preview_match_count} 处`
                        : "待命中预览"}
                    </span>
                    <span>
                      {typeof selectedTaskDetail.redaction_count === "number"
                        ? `脱敏导出 ${selectedTaskDetail.redaction_count} 处`
                        : "待脱敏导出"}
                    </span>
                    {typeof selectedTaskDetail.excluded_match_count === "number" && (
                      <span>保留 {selectedTaskDetail.excluded_match_count} 处</span>
                    )}
                    {typeof selectedTaskDetail.fallback_redaction_count === "number" && selectedTaskDetail.fallback_redaction_count > 0 && (
                      <span>PDF 兜底遮盖 {selectedTaskDetail.fallback_redaction_count} 处</span>
                    )}
                    <span>{getTaskVerificationLabel(selectedTaskDetail)}</span>
                    {typeof selectedTaskDetail.verification_remaining_match_count === "number" && (
                      <span>复检残留 {selectedTaskDetail.verification_remaining_match_count} 处</span>
                    )}
                    <span>{getTaskDownloadLabel(selectedTaskDetail)}</span>
                  </div>
                </div>
              </section>
            )}
          </section>
        )}

        <div className="content-grid">
          <section className="upload-panel" aria-labelledby="upload-title">
            <div className="panel-heading">
              <FileText aria-hidden="true" size={22} />
              <div>
                <h3 id="upload-title">上传业务文件</h3>
                <p>支持 DOCX 与可复制文本型 PDF：上传、规则、预览、脱敏、复检、下载。</p>
              </div>
            </div>

            <label className="drop-zone">
              <input accept=".docx,.pdf" aria-label="选择 DOCX 或 PDF 文件" type="file" onChange={handleFileChange} />
              <UploadCloud aria-hidden="true" size={34} />
              <span>{selectedFile ? selectedFile.name : "拖拽文件到此处，或点击选择 DOCX/PDF 文件"}</span>
              <small>单文件最大 50MB；PDF 仅支持可复制文本型文件</small>
            </label>

            <div className="next-action">
              <button disabled={!selectedFile || loading === "uploading"} onClick={handleUpload} type="button">
                {loading === "uploading" ? "上传中..." : "开始上传"}
                <ArrowRight aria-hidden="true" size={18} />
              </button>
            </div>

            {uploadedTask && (
              <dl className="result-grid">
                <div>
                  <dt>文件类型</dt>
                  <dd>
                    <span className="file-type-pill">{fileTypeLabel}</span>
                  </dd>
                </div>
                <div>
                  <dt>文件名</dt>
                  <dd>{uploadedTask.original_filename}</dd>
                </div>
                <div>
                  <dt>大小</dt>
                  <dd>{formatBytes(uploadedTask.size_bytes)}</dd>
                </div>
                <div>
                  <dt>文件指纹</dt>
                  <dd title={uploadedTask.sha256}>{formatFingerprint(uploadedTask.sha256)}</dd>
                </div>
                <div>
                  <dt>状态</dt>
                  <dd>{getStatusLabel(uploadedTask.status)}</dd>
                </div>
                <div>
                  <dt>任务编号</dt>
                  <dd>{uploadedTask.task_id}</dd>
                </div>
              </dl>
            )}

            {isPdfTask && (
              <p className="info-note">当前仅支持可复制文本型 PDF；扫描版 PDF 暂不支持 OCR。</p>
            )}

            <section className="workflow-section">
              <h3>隐藏规则</h3>
              {isPdfTask && (
                <p className="info-note">PDF 将使用黑块遮盖并移除底层文本，避免遮住后仍可复制。</p>
              )}
              <div className="template-section">
                <div className="template-heading">
                  <div>
                    <h3>敏感字段模板库</h3>
                    <p>上传文件后点击模板，将按字段名称自动识别并填入上方规则表单；确认后再添加规则。</p>
                  </div>
                  <button disabled={loading === "detecting"} type="button" onClick={handleAddHighRiskTemplates}>
                    {loading === "detecting" ? "自动识别中..." : "添加全部高风险模板"}
                  </button>
                </div>
                <p className="template-method-hint">
                  当前推荐隐藏方式：{isPdfTask ? "PDF：黑块遮盖" : "DOCX：占位符 / 掩码"}
                </p>
                <div className="template-group-list">
                  {templateGroups.map((group) => (
                    <section className="template-group" key={group.title}>
                      <div className="template-group-heading">
                        <h4>{group.title}</h4>
                        <p>{group.description}</p>
                      </div>
                      <div className="template-grid">
                        {group.templates.map((template) => (
                          <button
                            aria-label={`使用模板 ${template.label}`}
                            className="template-button"
                            disabled={loading === "detecting"}
                            key={template.label}
                            type="button"
                            onClick={() => handleAddTemplateRule(template)}
                          >
                            <span>{template.label}</span>
                            <small>{getRiskLevelLabel(template.risk_level)}</small>
                          </button>
                        ))}
                      </div>
                    </section>
                  ))}
                </div>
              </div>
              <div className="rule-form">
                <label>
                  字段名称
                  <input
                    value={label}
                    onChange={(event) => {
                      setLabel(event.target.value);
                      setDetectedTemplateCandidates([]);
                    }}
                  />
                </label>
                <label>
                  关键词
                  <input
                    placeholder={getPatternPlaceholder(label)}
                    value={pattern}
                    onChange={(event) => {
                      setPattern(event.target.value);
                      setDetectedTemplateCandidates([]);
                    }}
                  />
                </label>
                <label>
                  风险等级
                  <select value={riskLevel} onChange={(event) => setRiskLevel(event.target.value as RiskLevel)}>
                    <option value="low">低风险</option>
                    <option value="medium">中风险</option>
                    <option value="high">高风险</option>
                  </select>
                </label>
                <label>
                  隐藏方式
                  <select
                    aria-label="隐藏方式"
                    disabled={isPdfTask}
                    value={selectedMethod}
                    onChange={(event) => setRedactionMethod(event.target.value as RedactionMethod)}
                  >
                    {isPdfTask ? (
                      <option value="black_box">黑块遮盖</option>
                    ) : (
                      <>
                        <option value="placeholder">占位符替换</option>
                        <option value="mask">固定掩码</option>
                      </>
                    )}
                  </select>
                </label>
                <button type="button" onClick={handleAddRule}>
                  <Plus aria-hidden="true" size={16} />
                  添加规则
                </button>
              </div>
              {detectedTemplateCandidates.length > 1 && (
                <div className="detected-candidate-panel">
                  <div>
                    <strong>识别到多个候选关键词</strong>
                    <p>请选择一个填入上方关键词框；如果都不准确，也可以直接手动修改。</p>
                  </div>
                  <div className="detected-candidate-list">
                    {detectedTemplateCandidates.map((candidate) => (
                      <button
                        className={candidate.value === pattern ? "detected-candidate active" : "detected-candidate"}
                        key={candidate.value}
                        type="button"
                        onClick={() => setPattern(candidate.value)}
                      >
                        <span>{candidate.value}</span>
                        <small>出现 {candidate.count} 次</small>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {rules.length > 0 && (
                <div className="rule-table">
                  {rules.map((rule) => (
                    <div aria-label={`规则 ${rule.label}`} className="rule-row" key={rule.rule_id}>
                      <strong>{rule.label}</strong>
                      <label className="rule-pattern-field">
                        <span className={rule.pattern.trim() ? "rule-pattern-value" : "rule-pattern-empty"}>
                          {rule.pattern.trim() || "待填写关键词"}
                        </span>
                        <input
                          aria-label={`填写关键词 ${rule.label}`}
                          placeholder={getPatternPlaceholder(rule.label)}
                          value={rule.pattern}
                          onChange={(event) => handleRulePatternChange(rule.rule_id, event.target.value)}
                        />
                      </label>
                      <span>{getRiskLevelLabel(rule.risk_level)}</span>
                      <span>{getRedactionMethodLabel(rule.redaction_method)}</span>
                      <button
                        aria-label={`删除 ${rule.label}`}
                        type="button"
                        onClick={() => handleDeleteRule(rule.rule_id)}
                      >
                        <Trash2 aria-hidden="true" size={15} />
                      </button>
                    </div>
                  ))}
                </div>
              )}

              <div className="rule-plan-section">
                <div className="rule-plan-heading">
                  <div>
                    <h4>我的规则方案</h4>
                    <p>可将当前规则保存为本地方案，后续处理同类文件时一键复用。</p>
                  </div>
                  <span>仅保存在当前浏览器</span>
                </div>
                <p className="rule-plan-note">规则方案可能包含你填写的关键词，请勿在共享设备上保存敏感方案。</p>
                <div className="rule-plan-save">
                  <label>
                    规则方案名称
                    <input
                      placeholder="例如：合同主体信息脱敏"
                      value={rulePlanName}
                      onChange={(event) => setRulePlanName(event.target.value)}
                    />
                  </label>
                  <button disabled={!rules.length} type="button" onClick={handleSaveRulePlan}>
                    保存当前规则方案
                  </button>
                </div>

                {savedRulePlans.length > 0 ? (
                  <div className="rule-plan-list">
                    {savedRulePlans.map((plan) => (
                      <article className="rule-plan-item" key={plan.id}>
                        <div>
                          <strong>{plan.name}</strong>
                          <span>{plan.rules.length} 条规则</span>
                        </div>
                        <div className="rule-plan-actions">
                          <button aria-label={`应用 ${plan.name}`} type="button" onClick={() => handleApplyRulePlan(plan)}>
                            应用
                          </button>
                          <button aria-label={`删除 ${plan.name}`} type="button" onClick={() => handleDeleteRulePlan(plan.id)}>
                            <Trash2 aria-hidden="true" size={15} />
                          </button>
                        </div>
                      </article>
                    ))}
                  </div>
                ) : (
                  <p className="muted">暂无保存的规则方案。</p>
                )}
              </div>

              <div className="action-row">
                <button disabled={!uploadedTask || !rules.length || loading === "previewing"} onClick={handlePreview} type="button">
                  {loading === "previewing" ? "生成中..." : "生成预览"}
                </button>
                <button disabled={!uploadedTask || !rules.length || loading === "redacting"} onClick={handleRedact} type="button">
                  {loading === "redacting" ? "处理中..." : "生成脱敏文件"}
                </button>
              </div>
            </section>

            {previewResult && (
              <section className="workflow-section">
                <h3>命中预览</h3>
                <p className="metric">命中数量：{previewResult.match_count}</p>
                {previewResult.matches.length === 0 ? (
                  <p className="muted">未发现匹配内容</p>
                ) : (
                  <>
                    <div className="match-toolbar">
                      <p>共命中 {previewResult.match_count} 项，已确认隐藏 {confirmedMatchCount} 项，保留原文 {excludedMatchCount} 项</p>
                      <div>
                        <button type="button" onClick={selectAllMatches}>
                          全选
                        </button>
                        <button type="button" onClick={deselectAllMatches}>
                          全不选
                        </button>
                      </div>
                    </div>
                    {confirmedMatchCount === 0 && (
                      <p className="warning-note">当前没有确认隐藏的命中项，生成后文件可能与原文件一致。</p>
                    )}
                    <div className="match-list">
                      {previewResult.matches.map((match) => {
                        const isConfirmed = confirmedMatchIds.includes(match.match_id);
                        return (
                          <article className={isConfirmed ? "match-item" : "match-item match-item-muted"} key={match.match_id}>
                            <label className="match-confirm">
                              <input
                                aria-label={`确认隐藏 ${match.match_id}`}
                                checked={isConfirmed}
                                onChange={() => toggleMatchConfirmation(match.match_id)}
                                type="checkbox"
                              />
                              <span>{isConfirmed ? "将隐藏" : "将保留原文"}</span>
                            </label>
                            <strong>{match.label}</strong>
                            <span>{getRiskLevelLabel(match.risk_level)}</span>
                            <span>{getRedactionMethodLabel(match.redaction_method)}</span>
                            <span>{getLocationTypeLabel(match.location_type)}</span>
                            <code>{match.index_path}</code>
                            {(match.page_number || match.bbox || match.bbox_source) && (
                              <div className="pdf-match-details">
                                {match.page_number && <span>页码：{match.page_number}</span>}
                                {match.bbox_source && (
                                  <span className={match.bbox_source === "line_fallback" ? "source-tag warning" : "source-tag"}>
                                    {getBboxSourceLabel(match.bbox_source)}
                                  </span>
                                )}
                                {match.bbox && <span>坐标：{formatBbox(match.bbox)}</span>}
                                {match.bbox_source === "line_fallback" && (
                                  <p className="warning-note">该命中使用行级坐标兜底，可能遮盖整行附近内容。</p>
                                )}
                              </div>
                            )}
                            <p>
                              {match.context_before}
                              <mark>{match.matched_text_preview}</mark>
                              {match.context_after}
                            </p>
                          </article>
                        );
                      })}
                    </div>
                  </>
                )}
              </section>
            )}

            {redactResult && (
              <section className="workflow-section">
                <h3>导出结果</h3>
                <p className="metric">脱敏数量：{redactResult.redaction_count}</p>
                <div className="export-stats">
                  <span>总命中数：{redactResult.total_match_count}</span>
                  <span>已脱敏数量：{redactResult.redaction_count}</span>
                  <span>已保留数量：{redactResult.excluded_match_count}</span>
                  {isPdfTask && <span>兜底遮盖数量：{redactResult.fallback_redaction_count ?? 0}</span>}
                </div>
                {redactResult.skipped_unknown_match_ids.length > 0 && (
                  <p className="warning-note">部分已取消命中项在本次重新匹配中未找到。</p>
                )}
                {isPdfTask && (redactResult.fallback_redaction_count ?? 0) > 0 && (
                  <p className="warning-note">部分 PDF 命中使用行级兜底坐标遮盖，请下载后复核。</p>
                )}
                {redactResult.verification ? (
                  redactResult.verification.checked && redactResult.verification.passed ? (
                    <div className="verification-card verification-card-success">
                      <strong>复检通过：导出文件中未发现本次确认隐藏的关键词残留。</strong>
                    </div>
                  ) : (
                    <div className="verification-card verification-card-warning">
                      <strong>
                        复检未通过：导出文件中仍发现 {redactResult.verification.remaining_match_count} 处关键词残留，请复核后再下载或送审。
                      </strong>
                      <div className="verification-stats">
                        <span>残留数量：{redactResult.verification.remaining_match_count}</span>
                        {redactResult.verification.possible_allowed_remaining_count > 0 && (
                          <span>可能来自主动保留：{redactResult.verification.possible_allowed_remaining_count}</span>
                        )}
                      </div>
                      {redactResult.verification.possible_allowed_remaining_count > 0 && (
                        <p>部分残留可能来自你在预览中主动选择“保留原文”的命中项，请结合确认列表复核。</p>
                      )}
                      {redactResult.verification.warning && <p>{getVerificationWarningLabel(redactResult.verification.warning)}</p>}
                      {redactResult.verification.remaining_matches.length > 0 && (
                        <div className="verification-matches">
                          <p className="sensitive-note">仅用于本地复核，请勿外传。</p>
                          {redactResult.verification.remaining_matches.map((match, index) => (
                            <article className="verification-match" key={`${match.rule_id}-${match.item_id}-${index}`}>
                              <strong>{match.label || match.rule_id}</strong>
                              <span>{getLocationTypeLabel(match.location_type)}</span>
                              {match.page_number && <span>页码：{match.page_number}</span>}
                              <code>{match.index_path}</code>
                              <p>
                                {match.context_before}
                                <mark>{match.matched_text_preview}</mark>
                                {match.context_after}
                              </p>
                            </article>
                          ))}
                        </div>
                      )}
                    </div>
                  )
                ) : (
                  <p className="info-note">本次导出未返回复检结果。</p>
                )}
                <dl className="result-grid">
                  <div>
                    <dt>导出文件</dt>
                    <dd>{getRedactedFileDisplayName(redactResult.redacted_file.filename, uploadedTask?.original_filename, redactResult.file_ext)}</dd>
                  </div>
                  <div>
                    <dt>大小</dt>
                    <dd>{formatBytes(redactResult.redacted_file.size_bytes)}</dd>
                  </div>
                  <div>
                    <dt>文件指纹</dt>
                    <dd title={redactResult.redacted_file.sha256}>{formatFingerprint(redactResult.redacted_file.sha256)}</dd>
                  </div>
                  <div>
                    <dt>状态</dt>
                    <dd>{getStatusLabel(redactResult.status)}</dd>
                  </div>
                </dl>
                <div className="action-row">
                  {verificationFailed && <p className="warning-note">复检未通过，建议修正规则或重新脱敏后再下载。</p>}
                  <button disabled={loading === "downloading"} onClick={handleDownload} type="button">
                    {loading === "downloading" ? "下载中..." : downloadButtonLabel}
                  </button>
                </div>
              </section>
            )}
          </section>

          <aside className="side-panel" aria-label="规则与风险摘要">
            <section className="summary-section">
              <h3>通用敏感字段</h3>
              <div className="rule-chips">
                {ruleTypes.map((rule) => (
                  <span key={rule}>{rule}</span>
                ))}
              </div>
            </section>

            <section className="summary-section">
              <h3>推荐隐藏方式</h3>
              <ul className="method-list">
                <li>
                  <CheckCircle2 aria-hidden="true" size={16} />
                  DOCX：占位符替换 / 固定掩码
                </li>
                <li>
                  <CheckCircle2 aria-hidden="true" size={16} />
                  PDF：黑块遮盖并移除底层文本
                </li>
                <li>
                  <CheckCircle2 aria-hidden="true" size={16} />
                  复检：下载前提示关键词残留
                </li>
              </ul>
            </section>

            <section className="summary-section">
              <div className="history-header">
                <h3>最近处理记录</h3>
                <button disabled={loading === "syncing"} onClick={handleSyncProcessingRecords} type="button">
                  {loading === "syncing" ? "同步中..." : "同步任务中心"}
                </button>
              </div>
              <p className="history-note">仅保存任务状态和统计，不保存关键词、命中正文或文件内容。</p>
              {processingRecords.length > 0 ? (
                <div className="history-list">
                  {processingRecords.map((record) => (
                    <article className="history-item" key={record.task_id}>
                      <div className="history-item-main">
                        <strong>{record.original_filename}</strong>
                        <code>{record.task_id}</code>
                      </div>
                      <div className="history-tags">
                        <span>{getFileTypeLabel(record.file_ext)}</span>
                        <span>{getStatusLabel(record.status)}</span>
                        {typeof record.preview_match_count === "number" && <span>预览 {record.preview_match_count} 处</span>}
                        {typeof record.redaction_count === "number" && <span>脱敏 {record.redaction_count} 处</span>}
                        {typeof record.verification_passed === "boolean" && (
                          <span>{record.verification_passed ? "复检通过" : "复检未通过"}</span>
                        )}
                      </div>
                      <div className="history-actions">
                        <button
                          aria-label={`恢复 ${record.task_id}`}
                          type="button"
                          onClick={() => handleRestoreProcessingRecord(record)}
                        >
                          恢复
                        </button>
                        <button
                          aria-label={`删除记录 ${record.task_id}`}
                          type="button"
                          onClick={() => handleDeleteProcessingRecord(record.task_id)}
                        >
                          <Trash2 aria-hidden="true" size={15} />
                        </button>
                      </div>
                    </article>
                  ))}
                </div>
              ) : (
                <p className="muted">暂无处理记录。</p>
              )}
            </section>
          </aside>
        </div>
      </section>
    </main>
  );
}

export default App;
