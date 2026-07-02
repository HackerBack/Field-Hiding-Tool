import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "./App";

describe("App", () => {
  it("renders the procurement redaction workbench stages", () => {
    render(<App />);

    expect(screen.getByRole("heading", { name: "采购文件字段隐藏工具" })).toBeInTheDocument();
    expect(screen.getByText("上传文件")).toBeInTheDocument();
    expect(screen.getByText("隐藏规则")).toBeInTheDocument();
    expect(screen.getByText("命中预览")).toBeInTheDocument();
    expect(screen.getByText("导出结果")).toBeInTheDocument();
  });
});
