import {
  ArrowRight,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  ListChecks,
  ShieldCheck,
  UploadCloud,
} from "lucide-react";

const stages = [
  { label: "上传文件", icon: UploadCloud, status: "当前" },
  { label: "隐藏规则", icon: ListChecks, status: "待配置" },
  { label: "命中预览", icon: Eye, status: "待生成" },
  { label: "导出结果", icon: Download, status: "待处理" },
];

const ruleTypes = ["供应商名称", "联系人", "手机号", "统一社会信用代码", "银行账号", "报价金额"];

function App() {
  return (
    <main className="app-shell">
      <aside className="sidebar" aria-label="流程导航">
        <div className="brand-block">
          <span className="brand-mark">FH</span>
          <div>
            <p className="eyebrow">Internal Review</p>
            <h1>采购文件字段隐藏工具</h1>
          </div>
        </div>

        <nav className="stage-list" aria-label="脱敏步骤">
          {stages.map((stage, index) => {
            const Icon = stage.icon;
            return (
              <button className={index === 0 ? "stage-item active" : "stage-item"} key={stage.label} type="button">
                <Icon aria-hidden="true" size={18} />
                <span>{stage.label}</span>
                <small>{stage.status}</small>
              </button>
            );
          })}
        </nav>

        <a className="deerflow-signature" href="https://deerflow.tech" target="_blank" rel="noreferrer">
          Created By Deerflow
        </a>
      </aside>

      <section className="workspace">
        <header className="workspace-header">
          <div>
            <p className="eyebrow">DeepSeek 审查前置脱敏</p>
            <h2>内网文件处理工作台</h2>
          </div>
          <div className="security-pill">
            <ShieldCheck aria-hidden="true" size={18} />
            原文件仅在内网处理
          </div>
        </header>

        <div className="content-grid">
          <section className="upload-panel" aria-labelledby="upload-title">
            <div className="panel-heading">
              <FileText aria-hidden="true" size={22} />
              <div>
                <h3 id="upload-title">上传采购文件</h3>
                <p>支持 DOCX 与可复制文本型 PDF，扫描件将在后续版本接入 OCR。</p>
              </div>
            </div>

            <label className="drop-zone">
              <input accept=".docx,.pdf" aria-label="上传采购文件" type="file" />
              <UploadCloud aria-hidden="true" size={34} />
              <span>拖拽文件到此处，或点击选择文件</span>
              <small>单文件最大 100MB，默认 24 小时后清理临时文件</small>
            </label>

            <div className="next-action">
              <button type="button">
                开始解析
                <ArrowRight aria-hidden="true" size={18} />
              </button>
            </div>
          </section>

          <aside className="side-panel" aria-label="规则与风险摘要">
            <section className="summary-section">
              <h3>默认敏感字段</h3>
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
                  给模型审查：占位符替换
                </li>
                <li>
                  <CheckCircle2 aria-hidden="true" size={16} />
                  给人工留档：PDF 黑块遮盖
                </li>
                <li>
                  <CheckCircle2 aria-hidden="true" size={16} />
                  高风险编号：固定掩码
                </li>
              </ul>
            </section>
          </aside>
        </div>
      </section>
    </main>
  );
}

export default App;
