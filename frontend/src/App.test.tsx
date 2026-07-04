import "@testing-library/jest-dom/vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";

const docxType = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
const pdfType = "application/pdf";

function mockJsonResponse(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

const uploadPayload = {
  task_id: "task-confirm",
  original_filename: "采购文件.docx",
  file_ext: ".docx",
  content_type: docxType,
  size_bytes: 12,
  sha256: "hash-confirm",
  status: "uploaded",
  created_at: "2026-07-02T12:00:00+08:00",
};

const parsePayload = {
  task_id: "task-confirm",
  file_ext: ".docx",
  status: "parsed",
  item_count: 2,
  items: [
    {
      item_id: "p-0",
      location_type: "paragraph",
      index_path: "paragraphs[0]",
      text: "采购人名称：某某单位，项目名称：测试项目",
    },
    {
      item_id: "p-1",
      location_type: "paragraph",
      index_path: "paragraphs[1]",
      text: "联系人：张三",
    },
  ],
};

const parseWithoutDetectedFieldsPayload = {
  task_id: "task-confirm",
  file_ext: ".docx",
  status: "parsed",
  item_count: 1,
  items: [
    {
      item_id: "p-0",
      location_type: "paragraph",
      index_path: "paragraphs[0]",
      text: "项目名称：测试项目",
    },
  ],
};

const parseWithMultiplePhoneCandidatesPayload = {
  task_id: "task-confirm",
  file_ext: ".docx",
  status: "parsed",
  item_count: 3,
  items: [
    {
      item_id: "p-0",
      location_type: "paragraph",
      index_path: "paragraphs[0]",
      text: "联系电话：4001600900",
    },
    {
      item_id: "p-1",
      location_type: "paragraph",
      index_path: "paragraphs[1]",
      text: "联系电话：13900001111",
    },
    {
      item_id: "p-2",
      location_type: "paragraph",
      index_path: "paragraphs[2]",
      text: "电话：4001600900",
    },
  ],
};

const pdfParsePayload = {
  task_id: "task-pdf",
  file_ext: ".pdf",
  status: "parsed",
  item_count: 1,
  items: [
    {
      item_id: "pdf-p0-b0-l0",
      location_type: "pdf_text_line",
      index_path: "pages[0].blocks[0].lines[0]",
      text: "供应商名称：Alpha",
      page_number: 1,
      bbox: [72, 88, 180, 106],
    },
  ],
};

const taskListPayload = {
  total: 1,
  items: [
    {
      task_id: "task-center-1",
      original_filename: "平台同步文件.pdf",
      file_ext: ".pdf",
      content_type: pdfType,
      size_bytes: 2048,
      sha256: "task-center-hash",
      status: "redacted",
      created_at: "2026-07-04T09:00:00+08:00",
      updated_at: "2026-07-04T09:30:00+08:00",
      preview_match_count: 5,
      redaction_count: 4,
      verification_passed: false,
    },
  ],
};

const previewPayload = {
  task_id: "task-confirm",
  file_ext: ".docx",
  status: "previewed",
  match_count: 2,
  matches: [
    {
      match_id: "m-000001",
      rule_id: "rule-1",
      label: "采购人名称",
      risk_level: "high",
      redaction_method: "placeholder",
      location_type: "paragraph",
      item_id: "p-0",
      index_path: "paragraphs[0]",
      start: 6,
      end: 10,
      matched_text_preview: "某某单位",
      context_before: "采购人名称：",
      context_after: "，项目名称：",
      confirmed: true,
    },
    {
      match_id: "m-000002",
      rule_id: "rule-1",
      label: "采购人名称",
      risk_level: "high",
      redaction_method: "placeholder",
      location_type: "table_cell",
      item_id: "t-0-1-2",
      index_path: "tables[0].rows[1].cells[2]",
      start: 3,
      end: 7,
      matched_text_preview: "某某单位",
      context_before: "供应商：",
      context_after: "",
      confirmed: true,
    },
  ],
};

const redactPayload = {
  task_id: "task-confirm",
  file_ext: ".docx",
  status: "redacted",
  redacted_file: {
    export_id: "export-confirm",
    filename: "export_redacted.docx",
    file_ext: ".docx",
    size_bytes: 321,
    sha256: "redacted-hash",
    created_at: "2026-07-02T12:01:00+08:00",
  },
  redaction_count: 1,
  total_match_count: 2,
  excluded_match_count: 1,
  skipped_unknown_match_ids: [],
  fallback_redaction_count: 0,
};

const verifiedRedactPayload = {
  ...redactPayload,
  verification: {
    checked: true,
    passed: true,
    remaining_match_count: 0,
    remaining_matches: [],
    possible_allowed_remaining_count: 0,
    warning: null,
  },
};

const failedVerificationRedactPayload = {
  ...redactPayload,
  verification: {
    checked: true,
    passed: false,
    remaining_match_count: 1,
    remaining_matches: [
      {
        rule_id: "rule-1",
        label: "采购人名称",
        location_type: "paragraph",
        item_id: "p-0",
        index_path: "paragraphs[0]",
        page_number: null,
        context_before: "采购人名称：",
        matched_text_preview: "某某单位",
        context_after: "",
      },
    ],
    possible_allowed_remaining_count: 0,
    warning: "Redacted file still contains configured sensitive keywords.",
  },
};

const pdfUploadPayload = {
  task_id: "task-pdf",
  original_filename: "采购文件.pdf",
  file_ext: ".pdf",
  content_type: pdfType,
  size_bytes: 24,
  sha256: "hash-pdf",
  status: "uploaded",
  created_at: "2026-07-02T12:00:00+08:00",
};

const pdfPreviewPayload = {
  task_id: "task-pdf",
  file_ext: ".pdf",
  status: "previewed",
  match_count: 2,
  matches: [
    {
      match_id: "m-000001",
      rule_id: "rule-1",
      label: "供应商名称",
      risk_level: "high",
      redaction_method: "black_box",
      location_type: "pdf_text_line",
      item_id: "pdf-p0-b0-l0",
      index_path: "pages[0].blocks[0].lines[0]",
      start: 4,
      end: 9,
      matched_text_preview: "Alpha",
      context_before: "供应商：",
      context_after: "",
      confirmed: true,
      page_number: 1,
      bbox: [120.5, 88.2, 168.3, 105.7],
      bbox_source: "search_for",
      line_bbox: [72.1, 88.2, 320.5, 105.7],
    },
    {
      match_id: "m-000002",
      rule_id: "rule-1",
      label: "供应商名称",
      risk_level: "high",
      redaction_method: "black_box",
      location_type: "pdf_text_line",
      item_id: "pdf-p0-b1-l0",
      index_path: "pages[0].blocks[1].lines[0]",
      start: 4,
      end: 9,
      matched_text_preview: "Alpha",
      context_before: "备用：",
      context_after: "",
      confirmed: true,
      page_number: 1,
      bbox: [72.1, 120.2, 320.5, 137.7],
      bbox_source: "line_fallback",
      line_bbox: [72.1, 120.2, 320.5, 137.7],
    },
  ],
};

const pdfRedactPayload = {
  task_id: "task-pdf",
  file_ext: ".pdf",
  status: "redacted",
  redacted_file: {
    export_id: "export-pdf",
    filename: "export_redacted.pdf",
    file_ext: ".pdf",
    size_bytes: 456,
    sha256: "redacted-pdf-hash",
    created_at: "2026-07-02T12:01:00+08:00",
  },
  redaction_count: 1,
  total_match_count: 2,
  excluded_match_count: 1,
  skipped_unknown_match_ids: [],
  fallback_redaction_count: 1,
};

const pdfFailedVerificationRedactPayload = {
  ...pdfRedactPayload,
  verification: {
    checked: true,
    passed: false,
    remaining_match_count: 1,
    remaining_matches: [
      {
        rule_id: "rule-1",
        label: "供应商名称",
        location_type: "pdf_text_line",
        item_id: "pdf-p0-b1-l0",
        index_path: "pages[0].blocks[1].lines[0]",
        page_number: 1,
        context_before: "备用：",
        matched_text_preview: "Alpha",
        context_after: "",
      },
    ],
    possible_allowed_remaining_count: 1,
    warning: "Some remaining keywords may come from matches intentionally excluded by the user.",
  },
};

async function uploadFileAndAddRule(user: ReturnType<typeof userEvent.setup>) {
  render(<App />);
  await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
  await user.click(screen.getByRole("button", { name: "开始上传" }));
  await user.type(await screen.findByLabelText("字段名称"), "采购人名称");
  await user.type(screen.getByLabelText("关键词"), "某某单位");
  await user.click(screen.getByRole("button", { name: "添加规则" }));
}

async function uploadRuleAndPreview(user: ReturnType<typeof userEvent.setup>) {
  await uploadFileAndAddRule(user);
  await user.click(screen.getByRole("button", { name: "生成预览" }));
  await screen.findByText("命中数量：2");
}

describe("App", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    window.history.replaceState(null, "", "/");
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
    localStorage.clear();
    window.history.replaceState(null, "", "/");
  });

  it("renders the standalone sensitive field redaction platform stages", () => {
    render(<App />);

    expect(screen.getByRole("heading", { name: "敏感字段隐藏平台" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "文件脱敏处理工作台" })).toBeInTheDocument();
    expect(screen.queryByText("DeepSeek 审查前置脱敏")).not.toBeInTheDocument();
    expect(screen.queryByText("采购文件字段隐藏工具")).not.toBeInTheDocument();
    const workflow = screen.getByRole("list", { name: "脱敏流程" });
    expect(within(workflow).getByText("上传文件")).toBeInTheDocument();
    expect(within(workflow).getByText("隐藏规则")).toBeInTheDocument();
    expect(within(workflow).getByText("命中预览")).toBeInTheDocument();
    expect(within(workflow).getByText("导出结果")).toBeInTheDocument();
    expect(within(workflow).queryByRole("button")).not.toBeInTheDocument();
  });

  it("highlights the next workflow node after a file is uploaded", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockImplementationOnce(() => mockJsonResponse(uploadPayload));
    render(<App />);

    const workflow = screen.getByRole("list", { name: "脱敏流程" });
    expect(within(workflow).getByText("上传文件").closest("li")).toHaveAttribute("aria-current", "step");

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));

    await screen.findAllByText("task-confirm");
    expect(within(workflow).getByText("上传文件").closest("li")).not.toHaveAttribute("aria-current");
    expect(within(workflow).getByText("隐藏规则").closest("li")).toHaveAttribute("aria-current", "step");
  });

  it("shows categorized sensitive field templates for multiple document scenarios", () => {
    render(<App />);

    expect(screen.getByRole("heading", { name: "敏感字段模板库" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "通用信息" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "采购文件" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "合同文件" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "财务文件" })).toBeInTheDocument();
    expect(screen.getByText("上传文件后点击模板，将按字段名称自动识别并填入上方规则表单；确认后再添加规则。")).toBeInTheDocument();
  });

  it("shows external integration context from URL query parameters", () => {
    window.history.replaceState(
      null,
      "",
      "/?source=%E5%AE%A1%E6%9F%A5%E7%B3%BB%E7%BB%9F&external_task_id=review-42&return_url=https%3A%2F%2Freview.example.com%2Ftasks%2F42",
    );

    render(<App />);

    expect(screen.getByText("来自外部系统：审查系统")).toBeInTheDocument();
    expect(screen.getByText("外部任务：review-42")).toBeInTheDocument();
    expect(screen.getByText("完成脱敏后可带处理结果返回来源系统。")).toBeInTheDocument();
  });

  it("creates a return link with redaction result after exporting from an external system", async () => {
    const user = userEvent.setup();
    window.history.replaceState(
      null,
      "",
      "/?source=ReviewHub&external_task_id=review-42&return_url=https%3A%2F%2Freview.example.com%2Ftasks%2F42%3Ftab%3Dredaction",
    );
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(verifiedRedactPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "采购人名称");
    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));

    const returnLink = await screen.findByRole("link", { name: "返回 ReviewHub" });
    expect(returnLink).toHaveAttribute(
      "href",
      expect.stringContaining("https://review.example.com/tasks/42?tab=redaction"),
    );
    expect(returnLink).toHaveAttribute("href", expect.stringContaining("field_hiding_status=redacted"));
    expect(returnLink).toHaveAttribute("href", expect.stringContaining("field_hiding_task_id=task-confirm"));
    expect(returnLink).toHaveAttribute("href", expect.stringContaining("external_task_id=review-42"));
    expect(returnLink).toHaveAttribute("href", expect.stringContaining("verification_passed=true"));
  });

  it("ignores unsafe external return URLs", async () => {
    window.history.replaceState(
      null,
      "",
      "/?source=ReviewHub&external_task_id=review-42&return_url=javascript%3Aalert%281%29",
    );

    render(<App />);

    expect(screen.getByText("来自外部系统：ReviewHub")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "返回 ReviewHub" })).not.toBeInTheDocument();
  });

  it("blocks external return URLs that are not in the configured allowlist", async () => {
    const user = userEvent.setup();
    vi.stubEnv("VITE_ALLOWED_RETURN_ORIGINS", "https://trusted.example.com");
    window.history.replaceState(
      null,
      "",
      "/?source=ReviewHub&external_task_id=review-42&return_url=https%3A%2F%2Freview.example.com%2Ftasks%2F42",
    );
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(verifiedRedactPayload));

    render(<App />);

    expect(screen.getByText("来自外部系统：ReviewHub")).toBeInTheDocument();
    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "采购人名称");
    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));
    await screen.findByText("复检通过：导出文件中未发现本次确认隐藏的关键词残留。");

    expect(screen.queryByRole("link", { name: "返回 ReviewHub" })).not.toBeInTheDocument();
  });

  it("allows external return URLs that are in the configured allowlist", async () => {
    const user = userEvent.setup();
    vi.stubEnv("VITE_ALLOWED_RETURN_ORIGINS", "https://review.example.com");
    window.history.replaceState(
      null,
      "",
      "/?source=ReviewHub&external_task_id=review-42&return_url=https%3A%2F%2Freview.example.com%2Ftasks%2F42",
    );
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(verifiedRedactPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "采购人名称");
    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));

    expect(await screen.findByRole("link", { name: "返回 ReviewHub" })).toHaveAttribute(
      "href",
      expect.stringContaining("https://review.example.com/tasks/42"),
    );
  });

  it("uploads a selected DOCX file and displays task details", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          task_id: "task-1",
          original_filename: "采购文件.docx",
          file_ext: ".docx",
          content_type: docxType,
          size_bytes: 12,
          sha256: "abc123",
          status: "uploaded",
          created_at: "2026-07-02T12:00:00+08:00",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    render(<App />);

    const file = new File(["fake content"], "采购文件.docx", { type: docxType });
    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), file);
    await user.click(screen.getByRole("button", { name: "开始上传" }));

    expect((await screen.findAllByText("task-1")).length).toBeGreaterThan(0);
    expect(screen.getAllByText("采购文件.docx").length).toBeGreaterThan(0);
    expect(screen.getByText("abc123")).toBeInTheDocument();
  });

  it("creates a local processing record after upload without storing rules", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockImplementationOnce(() => mockJsonResponse(uploadPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));

    expect(await screen.findByText("最近处理记录")).toBeInTheDocument();
    expect(screen.getAllByText("采购文件.docx").length).toBeGreaterThan(0);
    expect(screen.getAllByText("已上传").length).toBeGreaterThan(0);

    const storedRecords = localStorage.getItem("field-hiding-tool.task-records") ?? "";
    expect(storedRecords).toContain("task-confirm");
    expect(storedRecords).toContain("采购文件.docx");
    expect(storedRecords).not.toContain("rules");
    expect(storedRecords).not.toContain("某某单位");
  });

  it("updates the local processing record after redaction verification", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(verifiedRedactPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "采购人名称");
    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));

    expect((await screen.findAllByText(/复检通过/)).length).toBeGreaterThan(0);
    expect(screen.getByText("脱敏 1 处")).toBeInTheDocument();

    const storedRecords = localStorage.getItem("field-hiding-tool.task-records") ?? "";
    expect(storedRecords).toContain("\"status\":\"redacted\"");
    expect(storedRecords).toContain("\"redaction_count\":1");
    expect(storedRecords).toContain("\"verification_passed\":true");
    expect(storedRecords).not.toContain("某某单位");
  });

  it("restores and deletes a local processing record", async () => {
    const user = userEvent.setup();
    localStorage.setItem(
      "field-hiding-tool.task-records",
      JSON.stringify([
        {
          task_id: "task-history",
          original_filename: "历史合同.pdf",
          file_ext: ".pdf",
          content_type: "application/pdf",
          size_bytes: 128,
          sha256: "history-hash",
          status: "previewed",
          created_at: "2026-07-04T10:00:00+08:00",
          updated_at: "2026-07-04T10:10:00+08:00",
          preview_match_count: 3,
        },
      ]),
    );
    render(<App />);

    expect(screen.getByText("历史合同.pdf")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "恢复 task-history" }));

    expect(screen.getByText("已恢复处理记录：历史合同.pdf。")).toBeInTheDocument();
    expect(screen.getAllByText("task-history").length).toBeGreaterThan(0);
    expect(screen.getAllByText("PDF").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("button", { name: "删除记录 task-history" }));

    expect(screen.queryByRole("button", { name: "恢复 task-history" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "删除记录 task-history" })).not.toBeInTheDocument();
    expect(localStorage.getItem("field-hiding-tool.task-records")).not.toContain("task-history");
  });

  it("syncs processing records from the backend task center", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockImplementationOnce(() => mockJsonResponse(taskListPayload));
    render(<App />);

    await user.click(screen.getByRole("button", { name: "同步任务中心" }));

    expect(await screen.findByText("平台同步文件.pdf")).toBeInTheDocument();
    expect(screen.getByText("task-center-1")).toBeInTheDocument();
    expect(screen.getByText("预览 5 处")).toBeInTheDocument();
    expect(screen.getByText("脱敏 4 处")).toBeInTheDocument();
    expect(screen.getByText("复检未通过")).toBeInTheDocument();
    expect(localStorage.getItem("field-hiding-tool.task-records")).toContain("task-center-1");
  });

  it("opens the task center and filters processing records", async () => {
    const user = userEvent.setup();
    localStorage.setItem(
      "field-hiding-tool.task-records",
      JSON.stringify([
        {
          task_id: "task-docx-redacted",
          original_filename: "合同脱敏.docx",
          file_ext: ".docx",
          content_type: docxType,
          size_bytes: 1024,
          sha256: "docx-hash",
          status: "redacted",
          created_at: "2026-07-04T10:00:00+08:00",
          updated_at: "2026-07-04T10:20:00+08:00",
          preview_match_count: 8,
          redaction_count: 8,
          verification_passed: true,
        },
        {
          task_id: "task-pdf-uploaded",
          original_filename: "报价文件.pdf",
          file_ext: ".pdf",
          content_type: pdfType,
          size_bytes: 2048,
          sha256: "pdf-hash",
          status: "uploaded",
          created_at: "2026-07-04T09:00:00+08:00",
          updated_at: "2026-07-04T09:10:00+08:00",
        },
      ]),
    );
    render(<App />);

    await user.click(screen.getByRole("button", { name: "打开任务中心" }));
    const taskCenter = screen.getByRole("region", { name: "任务中心" });

    expect(within(taskCenter).getByText("合同脱敏.docx")).toBeInTheDocument();
    expect(within(taskCenter).getByText("报价文件.pdf")).toBeInTheDocument();

    await user.selectOptions(within(taskCenter).getByLabelText("按文件类型筛选"), "pdf");
    expect(within(taskCenter).queryByText("合同脱敏.docx")).not.toBeInTheDocument();
    expect(within(taskCenter).getByText("报价文件.pdf")).toBeInTheDocument();

    await user.selectOptions(within(taskCenter).getByLabelText("按状态筛选"), "redacted");
    expect(within(taskCenter).getByText("暂无符合条件的任务记录。")).toBeInTheDocument();

    await user.selectOptions(within(taskCenter).getByLabelText("按文件类型筛选"), "all");
    expect(within(taskCenter).getByText("合同脱敏.docx")).toBeInTheDocument();

    await user.selectOptions(within(taskCenter).getByLabelText("按状态筛选"), "all");
    await user.clear(within(taskCenter).getByLabelText("搜索任务"));
    await user.type(within(taskCenter).getByLabelText("搜索任务"), "报价");
    expect(within(taskCenter).queryByText("合同脱敏.docx")).not.toBeInTheDocument();
    expect(within(taskCenter).getByText("报价文件.pdf")).toBeInTheDocument();
  });

  it("restores a processing record from the task center", async () => {
    const user = userEvent.setup();
    localStorage.setItem(
      "field-hiding-tool.task-records",
      JSON.stringify([
        {
          task_id: "task-center-restore",
          original_filename: "中心恢复.docx",
          file_ext: ".docx",
          content_type: docxType,
          size_bytes: 512,
          sha256: "restore-hash",
          status: "previewed",
          created_at: "2026-07-04T10:00:00+08:00",
          updated_at: "2026-07-04T10:15:00+08:00",
          preview_match_count: 2,
        },
      ]),
    );
    render(<App />);

    await user.click(screen.getByRole("button", { name: "打开任务中心" }));
    await user.click(screen.getByRole("button", { name: "从任务中心恢复 task-center-restore" }));

    expect(screen.getByText("已恢复处理记录：中心恢复.docx。")).toBeInTheDocument();
    expect(screen.getAllByText("task-center-restore").length).toBeGreaterThan(0);
    expect(screen.queryByRole("region", { name: "任务中心" })).not.toBeInTheDocument();
  });

  it("shows task lifecycle details from the task center", async () => {
    const user = userEvent.setup();
    localStorage.setItem(
      "field-hiding-tool.task-records",
      JSON.stringify([
        {
          task_id: "task-detail-1",
          original_filename: "详情合同.docx",
          file_ext: ".docx",
          content_type: docxType,
          size_bytes: 4096,
          sha256: "detail-hash",
          status: "redacted",
          created_at: "2026-07-04T10:00:00+08:00",
          updated_at: "2026-07-04T10:30:00+08:00",
          parsed_item_count: 12,
          preview_match_count: 8,
          redaction_count: 7,
          total_match_count: 8,
          excluded_match_count: 1,
          fallback_redaction_count: 0,
          verification_passed: true,
          verification_remaining_match_count: 0,
        },
      ]),
    );
    render(<App />);

    await user.click(screen.getByRole("button", { name: "打开任务中心" }));
    await user.click(screen.getByRole("button", { name: "查看详情 task-detail-1" }));
    const detail = screen.getByRole("region", { name: "任务详情" });

    expect(within(detail).getByText("详情合同.docx")).toBeInTheDocument();
    expect(within(detail).getByText("task-detail-1")).toBeInTheDocument();
    expect(within(detail).getByText("上传完成")).toBeInTheDocument();
    expect(within(detail).getByText("文本解析 12 项")).toBeInTheDocument();
    expect(within(detail).getByText("命中预览 8 处")).toBeInTheDocument();
    expect(within(detail).getByText("脱敏导出 7 处")).toBeInTheDocument();
    expect(within(detail).getByText("保留 1 处")).toBeInTheDocument();
    expect(within(detail).getByText("复检通过")).toBeInTheDocument();
    expect(within(detail).getByText("可下载脱敏文件")).toBeInTheDocument();
  });

  it("adds keyword rules and blocks preview when pattern is empty", async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.type(screen.getByLabelText("字段名称"), "采购人名称");
    await user.click(screen.getByRole("button", { name: "添加规则" }));

    expect(await screen.findByText("请输入要隐藏的关键词。")).toBeInTheDocument();

    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));

    expect(screen.getByLabelText("规则 采购人名称")).toBeInTheDocument();
    expect(screen.getByLabelText("规则 采购人名称")).toHaveTextContent("某某单位");
  });

  it("shows preview matches after a successful preview request", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() =>
        mockJsonResponse({
          task_id: "task-2",
          original_filename: "采购文件.docx",
          file_ext: ".docx",
          content_type: docxType,
          size_bytes: 12,
          sha256: "hash-preview",
          status: "uploaded",
          created_at: "2026-07-02T12:00:00+08:00",
        }),
      )
      .mockImplementationOnce(() =>
        mockJsonResponse({
          task_id: "task-2",
          file_ext: ".docx",
          status: "previewed",
          match_count: 1,
          matches: [
            {
              match_id: "m-000001",
              rule_id: "rule-1",
              label: "采购人名称",
              risk_level: "high",
              redaction_method: "placeholder",
              location_type: "paragraph",
              item_id: "p-0",
              index_path: "paragraphs[0]",
              start: 6,
              end: 10,
              matched_text_preview: "某某单位",
              context_before: "采购人名称：",
              context_after: "，项目名称：",
              confirmed: true,
            },
          ],
        }),
      );
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "采购人名称");
    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成预览" }));

    expect(await screen.findByText("命中数量：1")).toBeInTheDocument();
    expect(screen.getByText("paragraphs[0]")).toBeInTheDocument();
    expect(screen.getAllByText("某某单位").length).toBeGreaterThan(0);
  });

  it("shows redact result and reveals the download button", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() =>
        mockJsonResponse({
          task_id: "task-3",
          original_filename: "采购文件.docx",
          file_ext: ".docx",
          content_type: docxType,
          size_bytes: 12,
          sha256: "hash-redact",
          status: "uploaded",
          created_at: "2026-07-02T12:00:00+08:00",
        }),
      )
      .mockImplementationOnce(() =>
        mockJsonResponse({
          task_id: "task-3",
          file_ext: ".docx",
          status: "redacted",
          redacted_file: {
            export_id: "export-1",
            filename: "export_redacted.docx",
            file_ext: ".docx",
            size_bytes: 321,
            sha256: "redacted-hash",
            created_at: "2026-07-02T12:01:00+08:00",
          },
          redaction_count: 2,
          total_match_count: 2,
          excluded_match_count: 0,
          skipped_unknown_match_ids: [],
        }),
      );
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "采购人名称");
    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));

    expect(await screen.findByText("脱敏数量：2")).toBeInTheDocument();
    expect(screen.getByText("采购文件_已脱敏.docx")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "下载脱敏文件" })).toBeInTheDocument();
  });

  it("downloads the redacted DOCX as a blob", async () => {
    const user = userEvent.setup();
    const createObjectURL = vi.fn(() => "blob:test");
    const revokeObjectURL = vi.fn();
    Object.defineProperty(URL, "createObjectURL", { configurable: true, value: createObjectURL });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revokeObjectURL });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() =>
        mockJsonResponse({
          task_id: "task-4",
          original_filename: "采购文件.docx",
          file_ext: ".docx",
          content_type: docxType,
          size_bytes: 12,
          sha256: "hash-download",
          status: "uploaded",
          created_at: "2026-07-02T12:00:00+08:00",
        }),
      )
      .mockImplementationOnce(() =>
        mockJsonResponse({
          task_id: "task-4",
          file_ext: ".docx",
          status: "redacted",
          redacted_file: {
            export_id: "export-2",
            filename: "export_redacted.docx",
            file_ext: ".docx",
            size_bytes: 321,
            sha256: "redacted-hash",
            created_at: "2026-07-02T12:01:00+08:00",
          },
          redaction_count: 1,
          total_match_count: 1,
          excluded_match_count: 0,
          skipped_unknown_match_ids: [],
        }),
      )
      .mockResolvedValueOnce(
        new Response(new Blob(["docx"]), {
          status: 200,
          headers: {
            "Content-Disposition": 'attachment; filename="downloaded_redacted.docx"',
          },
        }),
      );
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "采购人名称");
    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));
    await user.click(await screen.findByRole("button", { name: "下载脱敏文件" }));

    expect(createObjectURL).toHaveBeenCalled();
    expect(click).toHaveBeenCalled();
  });

  it("shows API errors clearly", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Unsupported file type" }), {
        status: 400,
        headers: { "Content-Type": "application/json" },
      }),
    );
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));

    expect(await screen.findByText("Unsupported file type")).toBeInTheDocument();
  });

  it("uploads a PDF file and configures black_box rules", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockImplementationOnce(() => mockJsonResponse(pdfUploadPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["pdf"], "采购文件.pdf", { type: pdfType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));

    expect((await screen.findAllByText("PDF")).length).toBeGreaterThan(0);
    expect(screen.getByText("当前仅支持可复制文本型 PDF；扫描版 PDF 暂不支持 OCR。")).toBeInTheDocument();
    expect(screen.getByLabelText("隐藏方式")).toHaveValue("black_box");
    expect(screen.queryByRole("option", { name: "占位符替换" })).not.toBeInTheDocument();

    await user.type(screen.getByLabelText("字段名称"), "供应商名称");
    await user.type(screen.getByLabelText("关键词"), "Alpha");
    await user.click(screen.getByRole("button", { name: "添加规则" }));

    expect(screen.getAllByText("黑块遮盖").length).toBeGreaterThan(1);
  });

  it("shows PDF preview coordinates and fallback warning", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(pdfUploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(pdfPreviewPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["pdf"], "采购文件.pdf", { type: pdfType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "供应商名称");
    await user.type(screen.getByLabelText("关键词"), "Alpha");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成预览" }));

    expect(await screen.findAllByText("页码：1")).toHaveLength(2);
    expect(screen.getByText("关键词坐标")).toBeInTheDocument();
    expect(screen.getByText("行级兜底坐标")).toBeInTheDocument();
    expect(screen.getByText("坐标：[120.5, 88.2, 168.3, 105.7]")).toBeInTheDocument();
    expect(screen.getByText("该命中使用行级坐标兜底，可能遮盖整行附近内容。")).toBeInTheDocument();
  });

  it("sends PDF black_box rules and unchecked PDF matches to redact", async () => {
    const user = userEvent.setup();
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(pdfUploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(pdfPreviewPayload))
      .mockImplementationOnce(() => mockJsonResponse(pdfRedactPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["pdf"], "采购文件.pdf", { type: pdfType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "供应商名称");
    await user.type(screen.getByLabelText("关键词"), "Alpha");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成预览" }));
    await user.click(await screen.findByRole("checkbox", { name: /确认隐藏 m-000002/ }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));

    expect(await screen.findByText("已保留数量：1")).toBeInTheDocument();
    expect(screen.getByText("兜底遮盖数量：1")).toBeInTheDocument();
    expect(screen.getByText("部分 PDF 命中使用行级兜底坐标遮盖，请下载后复核。")).toBeInTheDocument();
    const redactRequest = fetchMock.mock.calls[2][1] as RequestInit;
    expect(JSON.parse(redactRequest.body as string)).toMatchObject({
      exclude_match_ids: ["m-000002"],
      rules: [expect.objectContaining({ redaction_method: "black_box" })],
    });
  });

  it("downloads the redacted PDF as a blob", async () => {
    const user = userEvent.setup();
    const createObjectURL = vi.fn(() => "blob:test-pdf");
    Object.defineProperty(URL, "createObjectURL", { configurable: true, value: createObjectURL });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(pdfUploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(pdfRedactPayload))
      .mockResolvedValueOnce(
        new Response(new Blob(["pdf"]), {
          status: 200,
          headers: {
            "Content-Disposition": 'attachment; filename="downloaded_redacted.pdf"',
          },
        }),
      );
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["pdf"], "采购文件.pdf", { type: pdfType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "供应商名称");
    await user.type(screen.getByLabelText("关键词"), "Alpha");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));
    await user.click(await screen.findByRole("button", { name: "下载脱敏 PDF" }));

    expect(createObjectURL).toHaveBeenCalled();
    expect(click).toHaveBeenCalled();
  });

  it("checks all preview matches by default and allows toggling one match", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(previewPayload));

    await uploadRuleAndPreview(user);

    const firstMatch = screen.getByRole("checkbox", { name: /确认隐藏 m-000001/ });
    const secondMatch = screen.getByRole("checkbox", { name: /确认隐藏 m-000002/ });
    expect(firstMatch).toBeChecked();
    expect(secondMatch).toBeChecked();
    expect(screen.getByText("共命中 2 项，已确认隐藏 2 项，保留原文 0 项")).toBeInTheDocument();

    await user.click(firstMatch);

    expect(firstMatch).not.toBeChecked();
    expect(secondMatch).toBeChecked();
    expect(screen.getByText("共命中 2 项，已确认隐藏 1 项，保留原文 1 项")).toBeInTheDocument();
    expect(screen.getByText("将保留原文")).toBeInTheDocument();
  });

  it("supports select all and select none batch actions", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(previewPayload));

    await uploadRuleAndPreview(user);
    await user.click(screen.getByRole("button", { name: "全不选" }));

    expect(screen.getByRole("checkbox", { name: /确认隐藏 m-000001/ })).not.toBeChecked();
    expect(screen.getByRole("checkbox", { name: /确认隐藏 m-000002/ })).not.toBeChecked();
    expect(screen.getByText("共命中 2 项，已确认隐藏 0 项，保留原文 2 项")).toBeInTheDocument();
    expect(screen.getByText("当前没有确认隐藏的命中项，生成后文件可能与原文件一致。")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "全选" }));

    expect(screen.getByRole("checkbox", { name: /确认隐藏 m-000001/ })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: /确认隐藏 m-000002/ })).toBeChecked();
  });

  it("sends unchecked match ids as exclude_match_ids when redacting", async () => {
    const user = userEvent.setup();
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(previewPayload))
      .mockImplementationOnce(() => mockJsonResponse(redactPayload));

    await uploadRuleAndPreview(user);
    await user.click(screen.getByRole("checkbox", { name: /确认隐藏 m-000002/ }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));

    await screen.findByText("已保留数量：1");
    const redactRequest = fetchMock.mock.calls[2][1] as RequestInit;
    expect(JSON.parse(redactRequest.body as string)).toMatchObject({
      exclude_match_ids: ["m-000002"],
    });
  });

  it("clears old preview confirmations when rules change", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(previewPayload));

    await uploadRuleAndPreview(user);
    expect(screen.getByText("命中数量：2")).toBeInTheDocument();

    await user.type(screen.getByLabelText("关键词"), "张三");
    await user.click(screen.getByRole("button", { name: "添加规则" }));

    expect(screen.queryByText("命中数量：2")).not.toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: /确认隐藏 m-000001/ })).not.toBeInTheDocument();
  });

  it("shows redaction match statistics after export", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(previewPayload))
      .mockImplementationOnce(() =>
        mockJsonResponse({
          ...redactPayload,
          skipped_unknown_match_ids: ["m-999999"],
        }),
      );

    await uploadRuleAndPreview(user);
    await user.click(screen.getByRole("checkbox", { name: /确认隐藏 m-000002/ }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));

    expect(await screen.findByText("总命中数：2")).toBeInTheDocument();
    expect(screen.getByText("已脱敏数量：1")).toBeInTheDocument();
    expect(screen.getByText("已保留数量：1")).toBeInTheDocument();
    expect(screen.getByText("部分已取消命中项在本次重新匹配中未找到。")).toBeInTheDocument();
  });

  it("prefills the DOCX rule form from a template without adding it automatically", async () => {
    const user = userEvent.setup();
    render(<App />);

    expect(screen.getByRole("heading", { name: "敏感字段模板库" })).toBeInTheDocument();
    expect(screen.getByText("上传文件后点击模板，将按字段名称自动识别并填入上方规则表单；确认后再添加规则。")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /使用模板 采购人名称/ }));

    expect(screen.queryByLabelText("规则 采购人名称")).not.toBeInTheDocument();
    expect(screen.getByLabelText("字段名称")).toHaveValue("采购人名称");
    expect(screen.getByLabelText("关键词")).toHaveValue("");
    expect(screen.getByLabelText("关键词")).toHaveAttribute("placeholder", "请输入需要隐藏的采购人名称");
    expect(screen.getByLabelText("隐藏方式")).toHaveValue("placeholder");
    expect(screen.getByText("已选择模板“采购人名称”，请填写关键词后点击“添加规则”。")).toBeInTheDocument();
  });

  it("auto detects a template keyword from the uploaded file", async () => {
    const user = userEvent.setup();
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(parsePayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.click(await screen.findByRole("button", { name: /使用模板 采购人名称/ }));

    expect(await screen.findByText("已自动识别“采购人名称”：某某单位。请确认后点击“添加规则”。")).toBeInTheDocument();
    expect(screen.queryByLabelText("规则 采购人名称")).not.toBeInTheDocument();
    expect(screen.getByLabelText("字段名称")).toHaveValue("采购人名称");
    expect(screen.getByLabelText("关键词")).toHaveValue("某某单位");
    expect(String(fetchMock.mock.calls[1][0])).toContain("/api/files/task-confirm/parse");
  });

  it("lists multiple detected template candidates without adding rules automatically", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(parseWithMultiplePhoneCandidatesPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.click(await screen.findByRole("button", { name: /使用模板 联系电话/ }));

    expect(await screen.findByText("已自动识别“联系电话”的 2 个候选值，请选择后点击“添加规则”。")).toBeInTheDocument();
    expect(screen.getByText("识别到多个候选关键词")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /4001600900/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /13900001111/ })).toBeInTheDocument();
    expect(screen.queryByLabelText("规则 联系电话")).not.toBeInTheDocument();
    expect(screen.getByLabelText("关键词")).toHaveValue("4001600900");

    await user.click(screen.getByRole("button", { name: /13900001111/ }));

    expect(screen.getByLabelText("关键词")).toHaveValue("13900001111");
    expect(screen.queryByLabelText("规则 联系电话")).not.toBeInTheDocument();
  });

  it("adds all high risk templates without duplicating an empty rule with the same label", async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole("button", { name: "添加全部高风险模板" }));
    await user.click(screen.getByRole("button", { name: "添加全部高风险模板" }));

    expect(screen.getAllByLabelText("规则 采购人名称")).toHaveLength(1);
    expect(screen.getByLabelText("规则 联系电话")).toBeInTheDocument();
    expect(screen.getByLabelText("规则 投标报价")).toBeInTheDocument();
    expect(screen.getByText("已跳过重复的空关键词模板规则。")).toBeInTheDocument();
  });

  it("requires a keyword when template detection misses and previews after adding the rule", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(parseWithoutDetectedFieldsPayload))
      .mockImplementationOnce(() => mockJsonResponse(previewPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.click(await screen.findByRole("button", { name: /使用模板 采购人名称/ }));

    expect(await screen.findByText("未在文件中自动识别到“采购人名称”，请手动填写关键词后点击“添加规则”。")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "添加规则" }));

    expect(await screen.findByText("请输入要隐藏的关键词。")).toBeInTheDocument();

    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成预览" }));

    expect(await screen.findByText("命中数量：2")).toBeInTheDocument();
  });

  it("creates PDF template rules with black_box and submits black_box rules to preview", async () => {
    const user = userEvent.setup();
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(pdfUploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(pdfParsePayload))
      .mockImplementationOnce(() => mockJsonResponse(pdfPreviewPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["pdf"], "采购文件.pdf", { type: pdfType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.click(await screen.findByRole("button", { name: /使用模板 供应商名称/ }));

    expect(screen.queryByLabelText("规则 供应商名称")).not.toBeInTheDocument();
    expect(screen.getByLabelText("关键词")).toHaveValue("Alpha");
    expect(screen.getByLabelText("隐藏方式")).toHaveValue("black_box");
    await user.click(screen.getByRole("button", { name: "添加规则" }));

    expect(screen.getByLabelText("规则 供应商名称")).toHaveTextContent("黑块遮盖");
    expect(screen.getByLabelText("填写关键词 供应商名称")).toHaveValue("Alpha");
    await user.click(screen.getByRole("button", { name: "生成预览" }));

    await screen.findByText("命中数量：2");
    const previewRequest = fetchMock.mock.calls[2][1] as RequestInit;
    expect(JSON.parse(previewRequest.body as string)).toMatchObject({
      rules: [expect.objectContaining({ redaction_method: "black_box", pattern: "Alpha" })],
    });
  });

  it("saves a named local rule plan and reuses it after reopening the app", async () => {
    const user = userEvent.setup();
    const { unmount } = render(<App />);

    await user.type(screen.getByLabelText("字段名称"), "供应商名称");
    await user.type(screen.getByLabelText("关键词"), "Alpha");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.type(screen.getByLabelText("规则方案名称"), "供应商脱敏方案");
    await user.click(screen.getByRole("button", { name: "保存当前规则方案" }));

    expect(screen.getByText("供应商脱敏方案")).toBeInTheDocument();
    expect(screen.getByText("已保存规则方案：供应商脱敏方案。")).toBeInTheDocument();

    unmount();
    render(<App />);

    expect(screen.getByText("供应商脱敏方案")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "应用 供应商脱敏方案" }));

    expect(screen.getByLabelText("规则 供应商名称")).toBeInTheDocument();
    expect(screen.getByLabelText("规则 供应商名称")).toHaveTextContent("Alpha");
    expect(screen.getByText("已应用规则方案：供应商脱敏方案。")).toBeInTheDocument();
  });

  it("adapts reused DOCX rule plans to PDF black_box after uploading PDF", async () => {
    const user = userEvent.setup();
    localStorage.setItem(
      "field-hiding-tool.rule-presets",
      JSON.stringify([
        {
          id: "preset-contract",
          name: "合同复用方案",
          rules: [
            {
              rule_id: "rule-1",
              label: "合同编号",
              match_type: "keyword",
              pattern: "HT-001",
              risk_level: "high",
              redaction_method: "placeholder",
            },
          ],
          created_at: "2026-07-04T10:00:00+08:00",
        },
      ]),
    );
    vi.spyOn(globalThis, "fetch").mockImplementationOnce(() => mockJsonResponse(pdfUploadPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["pdf"], "合同.pdf", { type: pdfType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.click(await screen.findByRole("button", { name: "应用 合同复用方案" }));

    expect(screen.getByLabelText("规则 合同编号")).toHaveTextContent("HT-001");
    expect(screen.getByLabelText("规则 合同编号")).toHaveTextContent("黑块遮盖");
  });

  it("deletes a saved local rule plan", async () => {
    const user = userEvent.setup();
    localStorage.setItem(
      "field-hiding-tool.rule-presets",
      JSON.stringify([
        {
          id: "preset-delete",
          name: "待删除方案",
          rules: [
            {
              rule_id: "rule-1",
              label: "联系电话",
              match_type: "keyword",
              pattern: "13800000000",
              risk_level: "high",
              redaction_method: "mask",
            },
          ],
          created_at: "2026-07-04T10:00:00+08:00",
        },
      ]),
    );
    render(<App />);

    expect(screen.getByText("待删除方案")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "删除 待删除方案" }));

    expect(screen.queryByText("待删除方案")).not.toBeInTheDocument();
    expect(localStorage.getItem("field-hiding-tool.rule-presets")).not.toContain("待删除方案");
  });

  it("converts existing template rule methods when switching between PDF and DOCX uploads", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(pdfUploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload));
    render(<App />);

    await user.click(screen.getByRole("button", { name: /使用模板 供应商名称/ }));
    await user.type(screen.getByLabelText("关键词"), "Alpha");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    expect(screen.getByLabelText("规则 供应商名称")).toHaveTextContent("占位符替换");

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["pdf"], "采购文件.pdf", { type: pdfType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    expect(await screen.findByLabelText("规则 供应商名称")).toHaveTextContent("黑块遮盖");

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    expect(await screen.findByLabelText("规则 供应商名称")).toHaveTextContent("占位符替换");
  });

  it("shows a successful redaction verification result after export", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(verifiedRedactPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "采购人名称");
    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));

    expect(await screen.findByText("复检通过：导出文件中未发现本次确认隐藏的关键词残留。")).toBeInTheDocument();
  });

  it("shows failed verification remaining matches and keeps download available", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(failedVerificationRedactPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "采购人名称");
    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));

    expect(await screen.findByText("复检未通过：导出文件中仍发现 1 处关键词残留，请复核后再下载或送审。")).toBeInTheDocument();
    expect(screen.getByText("残留数量：1")).toBeInTheDocument();
    expect(screen.getAllByText("采购人名称").length).toBeGreaterThan(0);
    expect(screen.getAllByText("某某单位").length).toBeGreaterThan(0);
    expect(screen.getByText("仅用于本地复核，请勿外传。")).toBeInTheDocument();
    expect(screen.getByText("复检未通过，建议修正规则或重新脱敏后再下载。")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "仍要下载脱敏文件" })).toBeInTheDocument();
  });

  it("shows PDF verification page number and user-kept warning", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(pdfUploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(pdfFailedVerificationRedactPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["pdf"], "采购文件.pdf", { type: pdfType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "供应商名称");
    await user.type(screen.getByLabelText("关键词"), "Alpha");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));

    expect(await screen.findByText("复检未通过：导出文件中仍发现 1 处关键词残留，请复核后再下载或送审。")).toBeInTheDocument();
    expect(screen.getByText("页码：1")).toBeInTheDocument();
    expect(screen.getByText("部分残留可能来自你在预览中主动选择“保留原文”的命中项，请结合确认列表复核。")).toBeInTheDocument();
    expect(screen.getByText("部分残留可能来自你主动选择保留原文的命中项。")).toBeInTheDocument();
  });

  it("does not crash when old redact responses do not include verification", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(() => mockJsonResponse(uploadPayload))
      .mockImplementationOnce(() => mockJsonResponse(redactPayload));
    render(<App />);

    await user.upload(screen.getByLabelText("选择 DOCX 或 PDF 文件"), new File(["fake"], "采购文件.docx", { type: docxType }));
    await user.click(screen.getByRole("button", { name: "开始上传" }));
    await user.type(await screen.findByLabelText("字段名称"), "采购人名称");
    await user.type(screen.getByLabelText("关键词"), "某某单位");
    await user.click(screen.getByRole("button", { name: "添加规则" }));
    await user.click(screen.getByRole("button", { name: "生成脱敏文件" }));

    expect(await screen.findByText("本次导出未返回复检结果。")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "下载脱敏文件" })).toBeInTheDocument();
  });
});
