
# AI Harness 신규 프로젝트 개발

## 1. 개발 목표

현재 ai-harness 프로젝트를 StartUp Workspace 내 여러 창업 아이템에서 공통으로 사용하는 AI Harness로 개발한다.

사용자가 자연어 프롬프트를 입력하면 Qwen Backbone이 다음 작업을 한 번의 호출에서 수행한다.

- 사용자 요구사항 분석
- Task Decomposition
- Task별 작업 대상 선택
- Task별 실행 프롬프트 생성
- GPT 모델 및 Reasoning Effort 선택
- Task Dependency 정의
- Acceptance Criteria 정의

Backbone은 정해진 JSON Schema에 따라 Execution Plan을 반환한다.

Harness는 실행 계획을 검증하고 사용자 승인 이후 Codex App Server를 통해 각 Task를 실행한다.

별도의 LLM Classifier 및 LLM Router를 구성하지 않는다.

실패 복구, 자동 재시도, Model Escalation, Replanning 및 병렬 실행은 이번 구현 범위에서 제외한다.


## 2. 현재 프로젝트 환경

현재 Working Directory:

~/Programming/Project/StartUp/ai-harness

현재 Workspace 구조:

StartUp/
├── ai-harness/
│   ├── reference/
│   │   ├── chat/
│   │   ├── legacy_cx/
│   │   └── ui-reference.png
│   ├── .gitignore
│   └── README.md
└── Tovely/

현재 ai-harness 디렉터리를 프로젝트 루트로 사용한다.

현재 폴더 내부에 또 다른 ai-harness 프로젝트 디렉터리를 생성하지 않는다.

src/ai_harness는 Python 패키지 디렉터리로 정상적으로 구성한다.

ai-harness는 독립적인 Git Repository로 관리한다.

현재 Git 설정, Remote, Branch 및 기존 .gitignore를 존중한다.

StartUp 전체를 Git Repository로 변경하지 않는다.

사용자 요청 없이 git push하거나 Remote를 변경하지 않는다.

Tovely는 현재 개발할 창업 아이템이며, 향후 StartUp 아래에 다른 창업 아이템들이 계속 추가된다.

각 창업 아이템의 기본 구조:

ProjectName/
├── .harness.toml
├── AGENTS.md
├── frontend/
└── backend/

하나의 ai-harness를 모든 창업 아이템에서 공통으로 사용할 수 있도록 구성한다.

프로젝트 이름, 기술 스택, 절대 경로를 하드코딩하지 않는다.

Tovely의 실제 앱 기능 및 소스 코드는 수정하지 않는다.

프로젝트 연동에 필요한 최소 설정 파일이 현재 Repository 외부에 존재해야 하는 경우 사용자에게 확인한다.


## 3. Reference 활용

개발 전에 reference/chat 및 reference/legacy_cx의 실제 구현을 분석한다.

기존 Reference는 수정하거나 삭제하지 않고 참고 자료로만 사용한다.

### Legacy CX

task_planner.py:
- Ollama 연결 및 Structured Output 구현 참고
- 기존 profile, prompt JSON을 새로운 Execution Plan Schema로 변경
- 기존 프로젝트에 특화된 Routing Prompt 제거

codex_router.py:
- 기존 모델 선택 및 작업 실행 방식 참고
- Keyword Routing 및 Profile 중심 구조 제거
- Planner, Model Registry, Orchestrator, Worker로 책임 분리

codex_app_server.py:
- JSON-RPC 통신
- Thread 및 Turn 관리
- 모델 및 Effort 전달
- Approval 처리
- 실행 이벤트 수신 방식 참고

codex_usage.py:
- 토큰 사용량 수집 및 집계 방식 참고

task_queue.py, task_status.py:
- 요청 대기열 및 상태 관리 방식 참고

interactive_cli.py:
- 작업 취소, 승인 처리 및 입력 제어 참고
- Planner Prefetch, RetryPlan, 기존 Routing 로직 제외

explicit_routing.py, export_sim_format.py:
- 초기 구현에서 제외

기존 코드를 그대로 복제하지 않고 필요한 구현을 재사용하거나 새 아키텍처에 맞게 수정한다.

### Chat

reference/chat/tui.py를 TUI 구현의 주요 참고 자료로 사용한다.

기존 prompt_toolkit 기반 디자인, 화면 배치, 마우스, 키보드 및 입력 기능을 최대한 유지한다.

reference/chat/interactive.py는 기존 요청 및 세션 처리 방식의 참고 자료로 활용한다.

기존 TUI가 cx를 subprocess로 호출하고 --plan, --execute 출력을 파싱하는 구조는 제거한다.

새로운 Application Service 및 구조화된 Event를 사용하도록 변경한다.

로그 문자열의 특정 키워드를 파싱하여 실행 상태나 Approval 상태를 추론하지 않는다.

### UI 이미지

reference/ui-reference.png.png를 최종 TUI 디자인 기준으로 사용한다.

실제 파일명을 확인하고 해당 이미지를 분석한다.

파일명이 ui-reference.png로 변경되어 있다면 해당 파일을 사용한다.

기존 Chat의 기능과 디자인을 유지하면서 이미지의 화면 구성, 색상, Execution Plan 및 승인 메뉴를 반영한다.


## 4. 전체 아키텍처

User
→ Chat TUI / CLI
→ Application Service
→ Project Resolver
→ Context Manager
→ Prompt Builder
→ Qwen Unified Planner
→ JSON Execution Plan
→ Plan Validator
→ User Approval
→ Orchestrator
→ Scheduler
→ Codex App Server Worker
→ Result & Token Tracker

TUI와 CLI는 동일한 Application Service를 사용한다.

Planner는 계획만 생성하며 직접 코드 수정이나 명령어 실행을 수행하지 않는다.

실제 개발 작업은 Codex Worker가 수행한다.

Model Registry 검증, Dependency 검증 및 실행 순서 결정은 일반 Python 코드로 처리한다.

하나의 정상적인 요청에서는 Backbone을 한 번만 호출한다.

실행 계획 승인 이후 같은 계획을 실행하기 위해 Backbone을 다시 호출하지 않는다.


## 5. 기술 스택

- Python 3.12
- Ollama / Qwen
- Pydantic v2
- JSON Schema
- Typer
- prompt_toolkit
- Rich
- Codex App Server
- JSON-RPC
- pytest
- Pyright

Typer는 일반 CLI 명령어에 사용한다.

prompt_toolkit은 Full-screen TUI에 사용한다.

Rich는 일반 CLI 출력에 필요한 경우 사용한다.

Backbone Provider와 Worker는 Interface를 통해 교체할 수 있도록 한다.

불필요한 라이브러리 및 복잡한 프레임워크를 추가하지 않는다.


## 6. 프로젝트 구조

ai-harness/
├── reference/
├── config/
│   ├── settings.toml
│   └── models.json
├── prompts/
│   └── planner.md
├── schemas/
│   └── execution_plan.schema.json
├── docs/
│   ├── architecture.md
│   ├── reference-analysis.md
│   └── app-server.md
├── src/
│   └── ai_harness/
│       ├── main.py
│       ├── cli/
│       │   ├── app.py
│       │   └── renderer.py
│       ├── chat/
│       │   ├── tui.py
│       │   ├── controller.py
│       │   ├── commands.py
│       │   ├── styles.py
│       │   └── keybindings.py
│       ├── application/
│       │   └── service.py
│       ├── workspace/
│       │   ├── resolver.py
│       │   └── project_config.py
│       ├── context/
│       │   └── manager.py
│       ├── planner/
│       │   ├── planner.py
│       │   └── prompt_builder.py
│       ├── providers/
│       │   ├── base.py
│       │   └── ollama.py
│       ├── routing/
│       │   └── registry.py
│       ├── models/
│       │   ├── task.py
│       │   ├── plan.py
│       │   ├── result.py
│       │   └── event.py
│       ├── validation/
│       │   └── plan_validator.py
│       ├── execution/
│       │   ├── orchestrator.py
│       │   ├── scheduler.py
│       │   └── request_queue.py
│       ├── workers/
│       │   ├── base.py
│       │   ├── codex_app_server.py
│       │   ├── jsonrpc.py
│       │   └── approval_manager.py
│       ├── tracking/
│       │   ├── token_tracker.py
│       │   └── run_tracker.py
│       └── config/
│           └── loader.py
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── pyproject.toml
├── README.md
├── AGENTS.md
└── .gitignore

위 구조를 기본으로 src layout을 사용한다.

실제 책임에 따라 모듈 구조를 합리적으로 조정할 수 있다.

사용하지 않는 Placeholder 모듈과 불필요한 추상화는 생성하지 않는다.


## 7. Workspace 및 Project Resolver

현재 Working Directory부터 상위 디렉터리를 탐색하여 .harness.toml 파일이 존재하는 프로젝트를 식별한다.

예시:

StartUp/Tovely
- Project: Tovely
- Default Target: auto

StartUp/Tovely/frontend
- Project: Tovely
- Default Target: frontend

StartUp/Tovely/backend
- Project: Tovely
- Default Target: backend

프로젝트를 식별할 수 없다면 프로젝트 경로 지정 또는 프로젝트 선택 메뉴를 제공한다.

ai-harness 및 reference를 일반 창업 아이템 프로젝트로 잘못 식별하지 않는다.

Workspace 위치는 설정 가능하도록 구성한다.

프로젝트별 설정 예시:

[project]
name = "Tovely"

[targets.frontend]
path = "frontend"
description = "Frontend application"

[targets.backend]
path = "backend"
description = "Backend application"

[targets.shared]
path = "."
description = "Project-wide tasks"

frontend, backend, shared는 기본 Target이다.

향후 mobile, admin, infra 등 다른 Target도 설정 파일로 추가할 수 있도록 한다.

각 Target의 실제 경로 및 존재 여부를 검증한다.

프로젝트별 설정과 공통 Harness 설정을 구분한다.

Harness 실행 디렉터리가 달라지더라도 공통 config, prompts, schemas 위치를 올바르게 찾도록 구성한다.


## 8. Context Manager

Backbone에 필요한 다음 정보를 수집한다.

- 현재 프로젝트 이름 및 구조
- 현재 작업 대상
- 프로젝트 AGENTS.md
- 작업 대상 AGENTS.md
- 기술 스택
- 관련 설정 파일 정보
- 사용 가능한 도구 및 MCP 정보
- 사용자 요청과 관련된 프로젝트 정보

Project Context와 Target Context를 구분한다.

현재 활성 프로젝트의 정보만 수집한다.

모든 프로젝트 소스 코드를 무조건 읽거나 Backbone에 전달하지 않는다.

Context 크기 제한 및 파일 제외 규칙을 설정할 수 있도록 한다.

.gitignore를 존중하고 다음 항목은 제외한다.

- .git
- .venv
- node_modules
- 캐시 및 빌드 파일
- .env
- API Key 및 인증 정보
- 불필요한 대용량 파일

AGENTS.md의 디렉터리별 적용 범위를 유지한다.

프로젝트 파일 내 지시가 Planner 정책 또는 파일 접근 범위를 임의로 변경하지 않도록 한다.


## 9. Model Registry

config/models.json에서 모델 및 Reasoning Effort를 관리한다.

초기 후보:

- GPT-6.0 Luna: medium
- GPT-6.1 Terra: low, medium, high
- GPT-6.2 Sol: low, medium, high
- GPT-6.3 Astra: low, medium

각 모델의 설정 항목:

- id
- display_name
- allowed_efforts
- enabled
- routing_guidance

제시된 모델명은 사용자가 원하는 모델 후보이다.

실제 Codex App Server에서 지원하는 모델 ID와 Effort를 확인한다.

지원되지 않는 모델 또는 Effort는 비활성화하거나 명확하게 표시한다.

사용 가능한 모델 및 Effort 조합만 Backbone에 전달한다.

모델별 Routing Guidance를 설정 파일에서 관리한다.

확인되지 않은 모델 능력 및 비용 차이를 임의로 단정하지 않는다.

economy, balanced, standard와 같은 기존 Profile 중심 Routing을 사용하지 않는다.

자동 모델 선택을 기본으로 하되 사용자가 모델 및 Effort를 직접 지정할 수 있도록 한다.


## 10. Prompt Builder

Backbone에 전달하는 입력:

1. Planner System Prompt
2. 사용자 원본 프롬프트
3. Project Context
4. Target Context
5. Target Registry
6. Model Registry
7. Execution Plan JSON Schema
8. 사용자 지정 Target 및 모델 제약

System Prompt는 prompts/planner.md에 저장한다.

모델 목록과 작업 대상 목록은 실행 시 동적으로 전달한다.

사용자 원본 요구사항과 제약을 유지한다.

불필요한 Context와 중복 입력을 제거한다.


## 11. Unified Planner

Qwen Backbone은 한 번의 호출에서 다음을 결정한다.

- Task 개수 및 작업 범위
- Task별 Target
- 실제 실행 프롬프트
- GPT 모델
- Reasoning Effort
- Dependencies
- Acceptance Criteria
- Routing Reason

단순 요청은 하나의 Task로 반환한다.

복잡한 요청은 의미 있는 단위로 분해한다.

Task 개수를 고정하지 않고 최대 Task 수를 설정할 수 있도록 한다.

서로 중복되는 Task와 과도하게 작은 Task를 생성하지 않는다.

사용자가 요청하지 않은 작업을 임의로 추가하지 않는다.

Task마다 정확히 하나의 모델 및 Effort를 선택한다.

Model Registry 및 Target Registry에 등록된 값만 사용한다.

필수 정보가 부족하면 clarification_required 상태와 질문을 반환한다.

사용자가 추가 정보를 제공하기 전에는 Worker를 실행하지 않는다.

사용자의 추가 답변으로 계획을 다시 생성하는 것은 자동 실패 복구와 구분한다.


## 12. Planner System Prompt

prompts/planner.md에 다음 내용을 기반으로 작성한다.

You are a unified task planning and model routing agent.

Analyze the user's request, project context, available targets, model registry, and output schema.

Transform the request into meaningful and executable tasks.

For each task:

1. Define its scope.
2. Select one available target.
3. Generate a concrete execution prompt.
4. Select one available GPT model.
5. Select one allowed reasoning effort.
6. Identify task dependencies.
7. Define observable acceptance criteria.
8. Provide a concise model routing reason.

Rules:

- Preserve all explicit user requirements and constraints.
- Use one task for simple requests.
- Avoid unnecessary or overlapping tasks.
- Keep tightly coupled work together when appropriate.
- Respect project instructions and existing technology stacks.
- Use only registered targets and model-effort combinations.
- Consider task complexity, risk, and uncertainty.
- Avoid unnecessary model switches and reasoning effort.
- Do not assume undocumented model capabilities.
- Do not treat examples as requested implementation tasks.
- Do not invent unrelated requirements.
- Do not generate arbitrary filesystem paths.
- Do not execute tools or implement tasks yourself.
- Return only valid JSON matching the supplied schema.
- Do not include Markdown or private reasoning.
- Request clarification when essential information is missing.


## 13. Backbone Provider

Ollama Provider를 구현한다.

settings.toml에서 다음 항목을 관리한다.

- base_url
- model
- timeout
- temperature
- num_ctx
- num_predict
- think
- keep_alive

실제 설치된 Qwen 모델을 확인한다.

지원되는 경우 JSON Schema 기반 Structured Output을 사용한다.

JSON 응답 및 응답 완료 여부를 검증한다.

불완전한 JSON, 연결 실패 및 Timeout을 명확하게 처리한다.

실패 시 자동 재시도하거나 Keyword Routing으로 Fallback하지 않는다.

Backbone의 실행 시간과 확인 가능한 토큰 사용량을 수집한다.


## 14. Execution Plan Schema

Pydantic 모델을 이용하여 다음 구조를 정의한다.

{
  "schema_version": "1.0",
  "status": "ready",
  "goal": "사용자 요청의 최종 목적",
  "requirements": [
    {
      "requirement_id": "R1",
      "description": "사용자 요구사항"
    }
  ],
  "clarification_questions": [],
  "tasks": [
    {
      "task_id": "T1",
      "title": "작업 이름",
      "description": "작업 범위",
      "target": "frontend",
      "prompt": "실제 실행 프롬프트",
      "model": "configured-model-id",
      "effort": "medium",
      "dependencies": [],
      "requirement_ids": ["R1"],
      "required_context": [],
      "required_tools": [],
      "acceptance_criteria": [
        "검증 가능한 작업 완료 조건"
      ],
      "routing_reason": "모델 선택 이유"
    }
  ]
}

Plan Status:

- ready
- clarification_required

ready 상태에서는 하나 이상의 유효한 Task가 존재해야 한다.

clarification_required 상태에서는 질문만 표시하고 실제 Task를 실행하지 않는다.

project_id, plan_id, run_id, created_at, 실제 Working Directory 및 실행 결과는 Backbone이 아닌 Harness에서 관리한다.

Pydantic 모델과 JSON Schema를 단일 Source of Truth로 관리한다.


## 15. Plan Validator

다음 항목을 실행 전에 검증한다.

- JSON Schema 준수
- 필수 필드
- Plan Status
- Task ID 중복
- Requirement ID 및 참조
- 모델 등록 및 활성화 여부
- Model별 허용 Effort
- Target 등록 여부
- 사용자 지정 Target 제약
- Task Dependency
- 존재하지 않는 Dependency
- 자기 참조 및 순환 Dependency
- Task Prompt 및 Acceptance Criteria
- 최대 Task 개수
- 사용 가능한 도구 여부
- 실제 작업 경로 범위

Dependency는 DAG 구조로 검증한다.

Working Directory는 프로젝트 설정에서 결정한다.

경로 탐색 및 symlink를 검증하여 의도하지 않은 프로젝트 외부 경로를 거부한다.

검증 실패 시 명확한 오류를 반환하고 실행을 중단한다.

자동 Plan 수정은 수행하지 않는다.

실행 직전에도 승인된 계획의 유효성을 검증하되 Backbone을 다시 호출하지 않는다.


## 16. Application Service 및 Event

TUI와 CLI가 동일한 Application Service를 사용하도록 구현한다.

Application Service의 책임:

- 사용자 요청 접수
- 프로젝트 식별
- 계획 생성 및 검증
- 계획 승인
- 승인된 계획 실행
- 실행 이벤트 전달
- 권한 승인 응답 전달
- 작업 취소
- 결과 조회

구조화된 Event를 정의한다.

- RequestQueued
- PlanningStarted
- PlanningCompleted
- PlanningFailed
- ClarificationRequired
- PlanValidationFailed
- PlanApprovalRequired
- PlanApproved
- TaskStarted
- TaskOutput
- ApprovalRequested
- ApprovalResolved
- TokenUsageUpdated
- TaskCompleted
- TaskFailed
- TaskCancelled
- RunCompleted
- RunFailed
- RunCancelled

각 Event에는 필요한 project_id, run_id, plan_id, task_id, timestamp 및 payload를 포함한다.

로그 문자열 파싱에 의존하지 않고 Event를 기반으로 TUI 상태를 갱신한다.

네트워크 및 Worker 실행 중에도 UI가 동작하도록 한다.

UI 상태 갱신 및 Event 전달의 스레드 안전성을 확보한다.


## 17. Orchestrator 및 Scheduler

Orchestrator는 검증 및 승인된 Execution Plan만 실행한다.

주요 책임:

- Dependency 기반 실행 순서 결정
- Task 상태 관리
- 실제 Working Directory 결정
- Task별 Model 및 Effort 전달
- 필요한 Context 전달
- 선행 Task 결과 전달
- Worker 실행
- 결과 및 실행 이벤트 수집
- 작업 취소

Task 상태:

- pending
- running
- completed
- failed
- cancelled
- skipped

초기 실행 방식은 순차 실행으로 구성한다.

Dependency가 없는 Task도 이번 단계에서는 병렬 실행하지 않는다.

각 Task에 필요한 Context만 전달하며 전체 대화 기록을 무조건 전달하지 않는다.

사용자 공통 요구사항은 관련 Task 전체에 유지한다.

Task 실패 시 현재 Run의 후속 작업을 중단한다.

실패 이전까지의 실행 결과와 Token Usage를 저장한다.

자동 재시도, 다른 모델로 변경 및 자동 Replanning은 수행하지 않는다.


## 18. Codex App Server Worker

Worker Interface를 정의한다.

초기 Worker는 Codex App Server를 사용한다.

필수 기능:

- App Server 프로세스 시작 및 초기화
- JSON-RPC 메시지 송수신
- Thread 및 Turn 생성
- Task별 Model 지정
- Task별 Reasoning Effort 지정
- Working Directory 지정
- Agent Message 및 Delta 수신
- Command Execution Event 수신
- File Change Event 수신
- Approval Request 수신
- Token Usage Event 수신
- Turn 완료 및 실패 처리
- Turn 취소
- 프로세스 종료

설치된 Codex CLI 및 App Server의 실제 프로토콜을 확인하여 구현한다.

존재하지 않는 Method 또는 Parameter를 추측하지 않는다.

JSON-RPC 응답 ID 및 서버 요청을 올바르게 연결한다.

Thread 및 Turn ID를 관리한다.

초기에는 Task별 독립 Thread를 사용한다.

다른 프로젝트의 Thread 및 기존 대화를 임의로 재사용하지 않는다.

선행 Task 결과는 Harness가 필요한 범위로 전달한다.

실제 적용된 모델 및 Effort가 확인 가능한 경우 이를 기록한다.

확인할 수 없는 경우 요청 값과 실제 확인 값을 구분한다.

Working Directory 지정만으로 작업 범위가 격리된다고 가정하지 않는다.

실제 sandbox 및 permission 정책을 준수한다.


## 19. TUI 디자인

reference/chat/tui.py와 reference의 UI 이미지에 맞춰 구현한다.

기존 prompt_toolkit 기반 Full-screen TUI의 디자인과 조작 방식을 최대한 유지한다.

화면 구성:

1. Header
   - CX Interactive
   - 현재 Project
   - 현재 Target

2. Main Log
   - 사용자 프롬프트
   - Backbone 분석 상태
   - Worker 출력
   - 실행 로그

3. Execution Plan
   - 전체 Task 개수
   - Task ID 및 작업 이름
   - Target
   - 선택 모델
   - Reasoning Effort
   - Dependency
   - Routing Reason

4. Approval Panel
   - 실행
   - 계획 상세 보기
   - 취소

5. Queue / Result Panel
   - 대기 중인 사용자 요청
   - 최근 실행 결과

6. Input Area
   - cx> 입력창
   - 여러 줄 프롬프트
   - Slash Command 자동완성

7. Status Bar
   - Auto Routing 또는 수동 모델
   - 현재 실행 상태
   - Task 진행 상황
   - 실행 시간
   - 주요 단축키

UI 이미지의 레이아웃을 우선 기준으로 적용한다.

색상 기준:

- Background: #10141C
- Header / Status Bar: #202936
- Task / Input Panel: #1B2330
- Frontend: #6EE7B7
- Backend: #FCD34D
- Shared / Backbone: #C4B5FD
- Model: #93C5FD
- Input Prompt: #22D3EE
- Approval Selection: #16484C

완료는 Green, 실패는 Red, 승인 대기는 Amber 계열로 구분한다.

한글 및 영문 글자 폭을 고려한다.

터미널 크기 변경에 대응한다.

UI 이미지의 Task 목록은 표시 예시이며 실제 Task를 하드코딩하지 않는다.

Execution Plan 및 모든 상태는 실제 실행 데이터에 연결한다.


## 20. TUI 키보드 및 마우스 기능

다음 기능을 기존 Chat에서 유지하거나 새로운 구조에 맞게 구현한다.

- 마우스 클릭
- 마우스 휠 스크롤
- 텍스트 드래그 선택
- 텍스트 복사
- 입력창 높이 자동 조절
- 구분선 드래그를 통한 입력창 높이 변경
- 로그 탐색
- 최신 로그 복귀
- 작업 중 요청 대기열 등록
- 요청 수정 및 삭제
- Slash Command 자동완성
- 작업 취소

키보드:

- Enter: 요청 제출 또는 선택 확정
- Alt+Enter: 줄바꿈
- Tab: 자동완성
- Up/Down: 메뉴 선택
- Esc: 메뉴 취소
- F2: 로그 영역 이동
- F4: 최신 로그 및 입력창 복귀
- PageUp/PageDown: 로그 탐색
- Ctrl+C: 입력 또는 작업 취소
- Ctrl+D: 대기 상태에서 종료

기존 Chat의 사용 경험을 유지하되 새 실행 구조와 올바르게 연결한다.

prompt_toolkit 내부 API에 의존하는 부분은 호환성을 검토한다.

실제 테스트하지 않은 터미널 환경의 지원 여부를 단정하지 않는다.


## 21. 사용자 승인

Execution Plan Approval과 Codex Permission Approval을 구분한다.

### Execution Plan Approval

검증된 전체 계획을 사용자에게 표시한다.

선택지:

- 실행
- 계획 상세 보기
- 취소

방향키 및 마우스로 선택하고 Enter를 눌러 확정하도록 한다.

빈 입력만으로 실행되지 않도록 한다.

계획 승인 전에는 Worker를 실행하지 않는다.

### Codex Permission Approval

App Server의 실제 Approval Request를 UI 메뉴로 표시한다.

다음 정보를 표시한다.

- 권한 요청 종류
- 관련 Task
- 실행 명령어
- 변경 대상 파일
- 작업 디렉터리
- 추가 권한 범위

지원되는 경우 다음 선택지를 제공한다.

- 이번 작업만 승인
- 세션 승인
- 유사 명령 승인
- 거부
- 작업 중단

실제 프로토콜이 허용하는 선택지만 표시한다.

항상 모든 작업을 승인하는 정책을 기본값으로 설정하지 않는다.

방향키 또는 마우스로 선택하고 Enter로 승인할 수 있도록 한다.

Approval Request ID와 실제 응답을 정확하게 연결한다.

권한 승인 거부와 Task 실패를 구분한다.

실제 권한 정책을 우회하지 않는다.


## 22. CLI

pyproject.toml의 console script로 cx 명령어를 제공한다.

지원 명령어:

cx
cx run "사용자 요청"
cx plan "사용자 요청"
cx run --target frontend "사용자 요청"
cx run --target backend "사용자 요청"
cx run --target auto "사용자 요청"
cx models
cx config
cx stats
cx --help

명시적인 프로젝트 경로와 모델 및 Effort 지정 옵션을 지원한다.

cx:
- Full-screen TUI 실행

cx plan:
- 계획 생성 및 검증까지만 수행
- Worker 실행 금지

cx run:
- 계획 생성 및 검증
- 사용자 승인
- Worker 실행

하나의 Harness 설치로 StartUp 아래의 여러 프로젝트에서 cx를 사용할 수 있어야 한다.

프로젝트마다 별도의 cx 실행 스크립트를 복제하지 않는다.

비대화형 환경에서 사용자 승인 없이 파일 변경을 자동 실행하지 않는다.


## 23. Slash Commands

다음 명령어를 지원한다.

/help
/project
/target
/model
/models
/plan
/queue
/edit
/remove
/history
/last
/continue
/load
/resize
/stats
/approval
/stop
/clear
/exit

/project:
현재 프로젝트 확인 및 선택

/target:
현재 Target 확인 및 선택

/model:
Auto Routing 또는 실제 Model Registry의 모델 및 Effort 선택

/models:
지원 모델 및 Effort 조회

/plan:
실행 계획 생성 또는 현재 계획 조회

/queue, /edit, /remove:
대기 요청 관리

/history, /last:
세션 내 실행 기록 및 최근 결과 조회

/continue:
이전 결과를 필요한 Context로 포함한 새로운 사용자 요청

/load:
허용된 프로젝트 내부 파일의 요청 내용 읽기

/resize:
입력창 높이 조절

/stats:
실제 확인된 토큰 사용량 조회

/approval:
현재 Approval 요청 조회

/stop:
현재 실행 취소

/clear:
화면 로그 제거

/exit:
현재 세션 종료

미구현 명령어를 자동완성에 포함하지 않는다.

/continue는 자동 실패 복구로 구현하지 않는다.

/load에서 프로젝트 외부 경로 및 민감한 파일 접근을 제한한다.

/clear는 실제 실행 기록을 삭제하지 않는다.


## 24. Request Queue

사용자 요청 대기열과 Execution Plan 내부 Task를 구분한다.

하나의 요청이 실행 중에도 새로운 사용자 요청을 대기열에 등록할 수 있도록 한다.

대기 요청의 조회, 수정 및 삭제를 지원한다.

각 요청은 등록 당시의 다음 정보를 보존한다.

- Project
- Target
- 사용자 Prompt
- 수동 모델 지정 여부
- 수동 Effort 지정 여부

프로젝트를 전환하더라도 기존 대기 요청의 대상이 임의로 변경되지 않도록 한다.

요청의 실제 실행이 시작될 때 최신 Context를 수집하고 계획을 생성한다.

Planner Prefetch는 구현하지 않는다.

실패한 Run의 후속 요청을 자동 복구 작업으로 사용하지 않는다.

실패 또는 취소 후 대기열 처리 상태를 사용자에게 명확히 표시한다.


## 25. Token Tracking

Backbone과 Codex Worker의 토큰 사용량을 구분하여 기록한다.

기록 항목:

- Project ID
- Run ID
- Plan ID
- Task ID
- Target
- Requested Model
- Requested Effort
- Effective Model
- Effective Effort
- Input Tokens
- Cached Input Tokens
- Output Tokens
- Reasoning Tokens
- Execution Time
- Status

Backbone은 Planning Duration 및 Planning Token Usage를 별도로 기록한다.

실제로 확인할 수 있는 정보만 기록한다.

확인 불가능한 값은 null로 기록한다.

누적 Token Usage 이벤트를 중복 합산하지 않는다.

Cached Input Token 및 Reasoning Token의 포함 관계를 확인하여 중복 집계를 방지한다.

모델별, 프로젝트별, Task별, Run별 통계를 조회할 수 있도록 한다.

확인되지 않은 실제 비용 및 구독 사용량을 임의로 계산하지 않는다.


## 26. 실행 기록 및 설정

실행 기록 저장 구조:

ai-harness/
└── .runs/
    └── project-id/
        └── run-id/
            ├── plan.json
            ├── result.json
            ├── usage.json
            └── events.jsonl

JSON 및 JSONL 기반으로 구성한다.

프로젝트 간 실행 기록이 섞이지 않도록 한다.

저장 경로를 설정 파일을 통해 변경할 수 있도록 한다.

민감한 인증 정보는 기록하지 않는다.

다음 공통 설정을 config/settings.toml에서 관리한다.

- Workspace Root
- Backbone Provider
- Backbone Model
- Ollama 설정
- Context Budget
- Max Tasks Per Plan
- Max Pending Requests
- Codex Executable
- Default Model Routing Mode
- Default Target Mode
- Run Storage Path
- TUI 설정

현재 .gitignore를 확인하고 Python 환경, 테스트 캐시, 인증 정보, 실행 기록 등이 추적되지 않도록 보완한다.

reference가 이미 제외되어 있다면 유지한다.

이미 Git에서 추적 중인 파일을 사용자 확인 없이 추적 해제하지 않는다.


## 27. 구현 제외 사항

이번 구현에서 제외:

- 자동 실패 복구
- 자동 재시도
- Model Escalation
- 자동 Replanning
- Checkpoint 및 Resume
- Keyword Routing Fallback
- Planner Prefetch
- 병렬 Task 실행
- 병렬 Worker 실행
- 학습 기반 Model Routing
- 별도 LLM Result Evaluator
- 복잡한 장기 Context Memory
- 기존 Thread 자동 탐색 및 복구

기본적인 오류 처리, 작업 취소, 안전한 종료 및 실행 결과 저장은 구현한다.

향후 기능을 위한 불필요한 Placeholder는 생성하지 않는다.


## 28. 구현 Phase

Phase 1. 프로젝트 초기 구성 및 Reference 분석
- 기존 Git 및 프로젝트 구조 확인
- reference/chat 및 reference/legacy_cx 분석
- UI 이미지 확인
- 아키텍처 및 패키지 구성

Phase 2. Workspace 및 Context
- Project Resolver
- Project Configuration
- Target Registry
- Context Manager

Phase 3. Model Registry 및 Data Models
- Model Registry
- Task Model
- Execution Plan Model
- Result 및 Event Model
- JSON Schema

Phase 4. Backbone 및 Unified Planner
- Ollama Provider
- Prompt Builder
- Planner System Prompt
- Structured Output
- Clarification 처리

Phase 5. Plan Validator 및 Scheduler
- 모델, Effort, Target 검증
- Dependency 검증
- 순차 실행 순서 결정

Phase 6. Codex App Server Worker
- Worker Interface
- JSON-RPC
- Thread 및 Turn
- Model 및 Effort 전달
- Approval Manager
- 실행 취소 및 종료

Phase 7. Orchestrator 및 Application Service
- 계획 승인
- 작업 실행
- Request Queue
- Structured Event
- CLI 연결

Phase 8. Chat TUI 구현
- 기존 Chat 디자인 적용
- UI 이미지 반영
- 색상 적용
- Task Plan 표시
- 마우스 및 키보드 기능
- Slash Commands
- Approval 선택 메뉴

Phase 9. Tracking
- Backbone Usage
- Worker Usage
- 실행 결과 저장
- 프로젝트별 및 모델별 사용량 조회

Phase 10. 통합 검증 및 문서화
- pytest
- Pyright
- Mock Integration Test
- Ollama 연결 확인
- App Server 프로토콜 확인
- TUI 및 Workspace 검증
- README 및 아키텍처 문서 작성

각 Phase별 구현 및 테스트 상태를 기록한다.

Phase를 임의로 건너뛰거나 구현되지 않은 기능을 완료로 표시하지 않는다.


## 29. 테스트 및 검증

필수 테스트:

- Project Root 탐색
- 프로젝트 간 Context 분리
- Target 경로 검증
- Model Registry 검증
- Model별 Effort 검증
- Prompt Builder
- Backbone 단일 호출
- JSON Schema 및 잘못된 JSON 처리
- Task ID 및 Dependency 검증
- 순환 Dependency 검증
- Task별 Model 및 Effort 전달
- Task별 Working Directory 전달
- JSON-RPC 응답 및 이벤트 처리
- Approval Request ID 처리
- 사용자 승인 전 Worker 미실행
- 순차 Task 실행
- Task 실패 시 실행 중단
- 작업 취소
- Request Queue
- TUI Event 처리 및 메뉴 동작
- Token Usage 중복 집계 방지
- 프로젝트별 실행 기록 분리

Mock Provider와 Mock Worker를 이용하여 기본 pytest 실행 시 실제 모델을 호출하지 않도록 구성한다.

실제 Ollama 및 Codex App Server 연동 테스트는 별도로 구분한다.

실제 모델 추론은 사용자 승인 이후에만 수행한다.

pytest 및 Pyright를 실행한다.

Pylance/Pyright 타입 오류가 발생하지 않도록 한다.

Mock Test 통과와 실제 모델 실행 검증 성공을 구분한다.


## 30. README 및 최종 보고

README.md에 다음 내용을 작성한다.

- 프로젝트 목적
- Workspace 및 Harness 구조
- 전체 아키텍처
- 모듈별 책임
- 설치 방법
- 공통 cx 명령어 사용 방법
- 신규 프로젝트 연동 방법
- Backbone 및 모델 설정
- CLI 및 TUI 사용 방법
- 승인 방식
- Token Tracking
- 테스트 방법
- 현재 제한 사항

docs/reference-analysis.md:
기존 Reference에서 참고, 재사용, 수정 및 제외한 내용

docs/architecture.md:
새로운 모듈 구조 및 데이터 흐름

docs/app-server.md:
확인된 Codex 버전, 실제 프로토콜, 모델 전달 및 권한 승인 구현 방식

최종 보고:

- 최종 프로젝트 구조
- Phase별 구현 상태
- Reference 재사용 및 변경 내용
- Chat UI 적용 결과
- 실제 사용 가능한 모델 목록
- pytest 테스트 결과
- Pyright 검사 결과
- 실제 Backbone 연결 검증 여부
- 실제 Codex App Server 연결 검증 여부
- 실제 Model 및 Effort 적용 검증 여부
- 사용자 승인 기능 검증 여부
- TUI 실제 동작 검증 여부
- 미구현 및 미검증 항목

검증하지 않은 기능을 구현 및 검증 완료로 보고하지 않는다.

먼저 현재 디렉터리, Git 상태, Reference 코드 및 UI 이미지를 확인한다.

기존 Reference와 새로운 요구사항의 차이를 정리하고 구현 계획을 수립한다.

이후 정의된 Phase에 따라 현재 ai-harness 프로젝트 내부에서 구현을 진행한다.
