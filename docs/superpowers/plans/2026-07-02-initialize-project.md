# Initialize Project Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Initialize a runnable procurement file redaction project with a FastAPI backend, React frontend, tests, and developer documentation.

**Architecture:** Use a simple monorepo with `backend/` and `frontend/`. The backend exposes a health endpoint and typed task/redaction models that future file processing work can build on. The frontend provides the first procurement redaction workbench shell with upload/rules/preview/export stages represented in UI.

**Tech Stack:** Python FastAPI, Pydantic, pytest, React, TypeScript, Vite, Vitest, Testing Library.

---

## File Structure

- Create `.gitignore`: ignore Python, Node, build, environment, and temporary file artifacts.
- Create `.env.example`: document default local environment variables.
- Create `README.md`: describe the project, stack, and local setup commands.
- Create `backend/requirements.txt`: backend runtime and test dependencies.
- Create `backend/app/__init__.py`: package marker.
- Create `backend/app/main.py`: FastAPI application factory and route registration.
- Create `backend/app/api/__init__.py`: API package marker.
- Create `backend/app/api/routes/__init__.py`: route package marker.
- Create `backend/app/api/routes/health.py`: health endpoint.
- Create `backend/app/schemas/__init__.py`: schema exports.
- Create `backend/app/schemas/redaction.py`: shared task, rule, match, and enum schemas.
- Create `backend/tests/test_health.py`: health endpoint test.
- Create `backend/tests/test_redaction_schemas.py`: schema behavior tests.
- Create `frontend/package.json`: frontend scripts and dependencies.
- Create `frontend/index.html`: Vite HTML entry.
- Create `frontend/tsconfig.json`: TypeScript config.
- Create `frontend/tsconfig.node.json`: TypeScript config for Vite config.
- Create `frontend/vite.config.ts`: Vite and Vitest config.
- Create `frontend/src/main.tsx`: React entry point.
- Create `frontend/src/App.tsx`: first workbench shell.
- Create `frontend/src/App.test.tsx`: UI smoke test.
- Create `frontend/src/styles.css`: workbench visual system.
- Create `frontend/src/vite-env.d.ts`: Vite type reference.

## Task 1: Repository Baseline

**Files:**
- Create: `.gitignore`
- Create: `.env.example`
- Create: `README.md`

- [ ] **Step 1: Create baseline project metadata**

Create `.gitignore` with Python, Node, environment, and generated artifact ignores.

Create `.env.example` with:

```text
APP_NAME=Field Hiding Tool
API_HOST=127.0.0.1
API_PORT=8000
FRONTEND_PORT=5173
FILE_RETENTION_HOURS=24
```

Create `README.md` with local setup commands:

```markdown
# Field Hiding Tool

Internal procurement document redaction workbench for preparing DOCX and PDF files before AI-assisted review.

## Structure

- `backend/`: FastAPI API and redaction domain models.
- `frontend/`: React + Vite workbench.
- `docs/superpowers/specs/`: product and technical design specs.

## Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
uvicorn app.main:app --reload
```

## Frontend

```bash
cd frontend
npm install
npm test
npm run dev
```
```

- [ ] **Step 2: Verify repository metadata**

Run:

```bash
git status --short
```

Expected: the three baseline files are listed as untracked or modified.

## Task 2: Backend Health API

**Files:**
- Create: `backend/requirements.txt`
- Create: `backend/app/__init__.py`
- Create: `backend/app/main.py`
- Create: `backend/app/api/__init__.py`
- Create: `backend/app/api/routes/__init__.py`
- Create: `backend/app/api/routes/health.py`
- Create: `backend/tests/test_health.py`

- [ ] **Step 1: Write the failing health endpoint test**

Create `backend/tests/test_health.py`:

```python
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint_reports_service_status():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "field-hiding-tool",
    }
```

- [ ] **Step 2: Run the health test to verify it fails**

Run:

```bash
cd backend
PYTHONPATH=. pytest tests/test_health.py -v
```

Expected: FAIL because `fastapi` or `app.main` is not available yet.

- [ ] **Step 3: Implement the minimal health API**

Create `backend/requirements.txt`:

```text
fastapi==0.115.6
uvicorn[standard]==0.34.0
pydantic==2.10.4
python-multipart==0.0.20
pytest==8.3.4
httpx==0.28.1
```

Create package marker files with empty content:

```text
backend/app/__init__.py
backend/app/api/__init__.py
backend/app/api/routes/__init__.py
```

Create `backend/app/api/routes/health.py`:

```python
from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "field-hiding-tool",
    }
```

Create `backend/app/main.py`:

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.health import router as health_router

app = FastAPI(
    title="Field Hiding Tool API",
    version="0.1.0",
    description="Internal API for procurement document redaction workflows.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
```

- [ ] **Step 4: Install backend dependencies and verify health test passes**

Run:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. pytest tests/test_health.py -v
```

Expected: PASS.

## Task 3: Backend Redaction Schemas

**Files:**
- Create: `backend/app/schemas/__init__.py`
- Create: `backend/app/schemas/redaction.py`
- Create: `backend/tests/test_redaction_schemas.py`

- [ ] **Step 1: Write failing schema tests**

Create `backend/tests/test_redaction_schemas.py`:

```python
from app.schemas.redaction import (
    MatchLocation,
    RedactionMatch,
    RedactionMethod,
    RedactionRule,
    RiskLevel,
    RuleType,
)


def test_redaction_rule_defaults_to_enabled_keyword_placeholder():
    rule = RedactionRule(pattern="供应商A")

    assert rule.type == RuleType.KEYWORD
    assert rule.redaction_method == RedactionMethod.PLACEHOLDER
    assert rule.enabled is True


def test_match_stores_masked_preview_without_requiring_sensitive_text():
    match = RedactionMatch(
        rule_id="rule_1",
        matched_text_hash="sha256:example",
        location=MatchLocation(section="body", page=2, paragraph=5),
        context_preview_masked="供应商A 与 [已隐藏] 参与投标",
        risk_level=RiskLevel.MEDIUM,
    )

    assert match.location.page == 2
    assert match.confirmed is True
    assert "已隐藏" in match.context_preview_masked
```

- [ ] **Step 2: Run schema tests to verify they fail**

Run:

```bash
cd backend
source .venv/bin/activate
PYTHONPATH=. pytest tests/test_redaction_schemas.py -v
```

Expected: FAIL because `app.schemas.redaction` is not available yet.

- [ ] **Step 3: Implement schema models**

Create `backend/app/schemas/redaction.py`:

```python
from enum import StrEnum

from pydantic import BaseModel, Field


class RuleType(StrEnum):
    KEYWORD = "keyword"
    REGEX = "regex"
    TEMPLATE = "template"


class RedactionMethod(StrEnum):
    PLACEHOLDER = "placeholder"
    MASK = "mask"
    BLACK_BOX = "black_box"
    DELETE = "delete"
    STRUCTURED_ALIAS = "structured_alias"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class MatchLocation(BaseModel):
    section: str = Field(description="Document section, such as body, table, header, or footer.")
    page: int | None = Field(default=None, ge=1)
    paragraph: int | None = Field(default=None, ge=0)
    table: int | None = Field(default=None, ge=0)
    cell: str | None = None


class RedactionRule(BaseModel):
    pattern: str = Field(min_length=1)
    type: RuleType = RuleType.KEYWORD
    redaction_method: RedactionMethod = RedactionMethod.PLACEHOLDER
    enabled: bool = True


class RedactionMatch(BaseModel):
    rule_id: str
    matched_text_hash: str
    location: MatchLocation
    context_preview_masked: str
    risk_level: RiskLevel
    redaction_method: RedactionMethod = RedactionMethod.PLACEHOLDER
    confirmed: bool = True
```

Create `backend/app/schemas/__init__.py`:

```python
from app.schemas.redaction import (
    MatchLocation,
    RedactionMatch,
    RedactionMethod,
    RedactionRule,
    RiskLevel,
    RuleType,
)

__all__ = [
    "MatchLocation",
    "RedactionMatch",
    "RedactionMethod",
    "RedactionRule",
    "RiskLevel",
    "RuleType",
]
```

- [ ] **Step 4: Verify backend tests pass**

Run:

```bash
cd backend
source .venv/bin/activate
PYTHONPATH=. pytest -v
```

Expected: all backend tests pass.

## Task 4: Frontend Workbench Shell

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/index.html`
- Create: `frontend/tsconfig.json`
- Create: `frontend/tsconfig.node.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/App.test.tsx`
- Create: `frontend/src/styles.css`
- Create: `frontend/src/vite-env.d.ts`

- [ ] **Step 1: Create the failing frontend smoke test**

Create `frontend/src/App.test.tsx`:

```tsx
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
```

- [ ] **Step 2: Run frontend test to verify it fails**

Run:

```bash
cd frontend
npm install
npm test -- --run
```

Expected: FAIL because `App` and Vite config are not available yet.

- [ ] **Step 3: Implement minimal frontend project**

Create `frontend/package.json`:

```json
{
  "name": "field-hiding-tool-frontend",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite --host 127.0.0.1",
    "build": "tsc && vite build",
    "preview": "vite preview --host 127.0.0.1",
    "test": "vitest"
  },
  "dependencies": {
    "@vitejs/plugin-react": "^4.3.4",
    "vite": "^6.0.7",
    "typescript": "^5.7.2",
    "react": "^19.0.0",
    "react-dom": "^19.0.0",
    "lucide-react": "^0.468.0"
  },
  "devDependencies": {
    "@testing-library/jest-dom": "^6.6.3",
    "@testing-library/react": "^16.1.0",
    "@testing-library/user-event": "^14.5.2",
    "@types/react": "^19.0.2",
    "@types/react-dom": "^19.0.2",
    "jsdom": "^25.0.1",
    "vitest": "^2.1.8"
  }
}
```

Create the Vite, TypeScript, React, CSS, and HTML files named in this task. `frontend/index.html` must be the frontend entry point. The App should render upload, rules, preview, and export stages with a restrained internal-tool visual style.

- [ ] **Step 4: Verify frontend tests and build pass**

Run:

```bash
cd frontend
npm test -- --run
npm run build
```

Expected: tests and build pass.

## Task 5: Final Verification And Commit

**Files:**
- Modify all files created by Tasks 1-4.

- [ ] **Step 1: Run backend test suite**

Run:

```bash
cd backend
source .venv/bin/activate
PYTHONPATH=. pytest -v
```

Expected: all backend tests pass.

- [ ] **Step 2: Run frontend test suite and production build**

Run:

```bash
cd frontend
npm test -- --run
npm run build
```

Expected: frontend tests and production build pass.

- [ ] **Step 3: Review git diff**

Run:

```bash
git diff --stat
git status --short
```

Expected: only project initialization files are changed.

- [ ] **Step 4: Commit initialization**

Run:

```bash
git add .
git commit -m "Initialize full-stack redaction tool project"
```

Expected: commit succeeds on `codex/initialize-project`.
