# 구현 상태

기준: `docs/implementation-plan.md`. 실제 모델 추론은 수행하지 않았다.

## Phase 1 — 초기 구성 및 참조 분석

- 상태: 초기 구성과 참조 및 이미지 분석 완료. 패키지와 아키텍처는 후속 Phase에서 계속 확장한다.
- 파일: `pyproject.toml`, `docs/reference-analysis.md`, `docs/architecture.md`, `docs/app-server.md`.
- 검증: 저장소 상태 및 Codex 0.179.0 프로토콜 스키마 생성 확인. 실제 모델 실행은 미실시.
- 남은 작업: 최종 문서 정리 및 실제 외부 연동 검증은 Phase 10.

## Phase 2 — Workspace 및 Context

- 상태: 진행 중. `.harness.toml` 기반 탐색, target 경로 검증 및 제한된 프로젝트 컨텍스트 구현.
- 파일: `src/ai_harness/workspace/`, `src/ai_harness/context/manager.py`, `tests/unit/test_workspace.py`.
- 검증: 프로젝트 탐색, 경로 탈출 및 심볼릭 링크, 범위와 크기 제한 테스트. 외부 프로젝트 변경 없음.
- 남은 작업: 설정 연동, 프로젝트 선택 및 실제 애플리케이션 연동. 관련 정보 수집과 제외 규칙을 통합 시 추가 검증.

## Phase 3–10

- 미완료. 기존에 일부 계획 모델, validator 및 Ollama 요청 함수가 작성되어 있으나 통합되지 않았다.
- 실제 Ollama, Codex 작업, 모델·effort 적용, 사용자 승인 및 TUI는 아직 검증되지 않았다.

### Phase 2 추가 진행

- 공통 `config/settings.toml`, 호출 디렉터리에 독립적인 설정 로더와 명시적으로 설정된 workspace 자식 프로젝트 목록을 추가했다.
- 테스트는 임시 프로젝트에만 실행하며, 외부 프로젝트 파일을 생성하거나 변경하지 않았다.
- CLI/TUI 프로젝트 선택 및 실제 통합은 해당 Phase에서 연결해야 한다. 패키지 설치 시 공통 리소스 경로도 통합 검증이 필요하다.

## Phase 3 — Model Registry 및 Data Models

- 상태: 구현 진행 중. Pydantic 계획 모델과 생성된 JSON Schema를 유지하고 결과·이벤트 모델 및 서버 확인 결과와 설정을 교차 검증하는 모델 레지스트리를 추가했다.
- 파일: `config/models.json`, `src/ai_harness/routing/registry.py`, `src/ai_harness/models/`, `tests/unit/test_registry.py`.
- 검증: 모의 서버 모델 목록과 설정의 교집합, 비활성 모델, 중복 ID 테스트. 전체 pytest 10개 통과.
- 실제 확인: Codex 0.179.0은 이 샌드박스에서 `Operation not permitted`로 app-server 시작 실패. 후보 ID와 effort는 확인되지 않았으며 모두 기본 비활성화되어 있다. 실제 사용 가능한 목록은 아직 확인하지 못했다.
- 남은 작업: app-server의 실제 `model/list` 응답 연결, 전체 필드 및 시스템 통합 검증.

## Phase 4 — Backbone 및 Unified Planner

- 상태: 핵심 구성 진행 중. Provider 인터페이스, Ollama 어댑터, 구조화된 요청과 단일 호출 Planner, Pydantic JSON 파싱을 추가했다.
- 파일: `src/ai_harness/providers/`, `src/ai_harness/planner/`, `prompts/planner.md`, `tests/unit/test_planner.py`.
- 검증: Mock Provider의 호출 횟수, JSON Schema 전달, 잘못된 JSON, 원본 요청과 제약 보존. 전체 pytest 12개 통과, Pyright 오류 0개.
- 실제 Ollama 연결과 Qwen 추론은 미검증이며 추론은 수행하지 않았다. Model Registry 지침, 전체 시스템 실행 경로 및 clarification UI 통합은 남아 있다.

## Phase 5 — Plan Validator 및 Scheduler

- 상태: 검증기와 결정적 순차 위상 정렬의 기반 구현. 실행 직전 재검증 및 Worker 연결은 Phase 7에서 필요하다.
- 파일: `src/ai_harness/validation/plan_validator.py`, `tests/unit/test_plan.py`.
- 검증: 순환·없는 의존성, 순서, 모델 effort 및 사용자 제약, 요구사항 참조. 전체 pytest 13개 통과, Pyright 오류 0개.
- 남은 작업: 모든 오류 조합과 실행 직전 경로 변경 및 승인된 계획의 불변성 통합 검증.

## Phase 6 — Codex App Server Worker

- 상태: 진행 중. 생성된 Codex 0.179.0 JSON Schema에서 thread/turn 파라미터와 승인 응답 필드를 확인했고, 비동기 JSON-RPC 응답 ID 및 서버 요청 분리 기반을 작성했다.
- 파일: `src/ai_harness/workers/jsonrpc.py`, `tests/unit/test_jsonrpc.py`.
- 검증: 모의 스트림에서 역순 응답과 서버 요청 ID 구분. 전체 pytest 14개 통과, Pyright 오류 0개.
- 남은 작업: 프로세스 수명주기, thread/turn, 모델 목록, 취소 및 승인 처리와 통합 테스트 전부. 실제 app-server 시작은 샌드박스의 `Operation not permitted`로 실패했다.

### Phase 6 Worker 추가 진행

- 변경: `workers/base.py`, `workers/codex_app_server.py`, `tests/fixtures/mock_app_server.py`, `tests/unit/test_codex_worker.py`.
- 구현: stdio 프로세스, 초기화, 페이지별 모델 목록, task별 thread 및 turn, 모델·effort 요청, delta·item·토큰 이벤트, 승인 ID 응답, interrupt 및 종료. 사용자 승인 선택을 자동으로 내리지 않는다.
- Mock 검증: 실제 별도 Mock 프로세스로 초기화, 모델 조회, 요청 파라미터, 출력, 승인 거부 응답 ID, 토큰 및 정상 종료 확인. pytest 15개 통과, Pyright 오류 0개.
- 남은 작업: 취소·비정상 종료·동시 이벤트·다양한 승인 유형의 추가 검증, 상위 서비스 연결. 실제 App Server, 실제 적용 모델·effort와 실제 권한 메뉴는 아직 미검증이다. turn에 전달한 effort의 실제 적용값은 확인할 수 없어 null로 둔다.

## Phase 7 — Orchestrator 및 Application Service

- 상태: 핵심 연결 진행 중. 프로젝트 탐색, Context 수집, Planner 단일 호출, 검증, 명시적 승인, 실행 직전 재검증과 순차 Worker 실행을 연결했다. 대기열은 등록 당시 프로젝트·대상·모델 설정을 보존한다.
- 변경: `application/service.py`, `execution/request_queue.py`, `workers/base.py`, `tests/integration/test_service.py`.
- Mock 검증: 승인 전 Worker 미실행, 승인 후 단일 Planner 호출, 의존성 순서와 선행 결과·cwd·모델 전달, 계획 재실행 방지 및 대기 요청 수정. pytest 17개 통과, Pyright 오류 0개.
- 남은 작업: CLI/TUI 연동, 실패·취소·승인 UI와 실행 기록 통합 및 추가 예외 경로 검증. Mock은 실제 Codex 실행을 뜻하지 않는다.

## Phase 8 — CLI 및 TUI

- 상태: 기본 연결 진행 중이며 미완료. `cx` entry point, `plan`, `run`, `models`, `config`, 구조화 이벤트 기반 prompt_toolkit 화면과 계획·권한 승인 선택을 추가했다.
- 변경: `pyproject.toml`, `cli/app.py`, `chat/tui.py`, `tests/unit/test_cli_tui.py`.
- Mock 검증: CLI 도움말 및 비활성 모델 표시, 승인 이벤트의 TUI 메뉴 표시. 전체 pytest 19개 통과, Pyright 오류 0개.
- 남은 작업: 전체 slash 명령, TUI 마우스 승인 선택·드래그 복사·크기 조절·로그 탐색, 큐 편집 및 실패 후 정책, 통계, 다양한 터미널에서의 실제 화면과 키 조작 검증. Mock 모드 UI 제공도 아직 없다. 실제 서버 연결이 실패하는 환경에서는 초기화 오류를 표시한다.
- 실제 검증: App Server는 `.codex` 데이터베이스 접근 거부로 실행 실패. 샌드박스 외부 실행 요청은 `sandbox_approval: false` 정책에 의해 자동 거절되었다. 실제 모델이나 승인 흐름은 미검증.

## Phase 9 — Token Tracking 및 실행 기록

- 상태: 기본 기록 및 조회 구현, 통합 검증은 진행 중. 누적 토큰을 task별 최신 스냅샷으로 보관하고, 확인되지 않은 필드는 null이다. 프로젝트/Run/task/요청 모델별 기록 조회를 CLI `stats`와 TUI `/stats`에 연결했다.
- 변경: `tracking/`, `application/service.py`, `cli/app.py`, `chat/tui.py`, `tests/unit/test_tracking.py`, `tests/integration/test_service.py`.
- 검증: 중복 집계 방지, 실패 시 후속 task 중단·skipped 상태·실행 파일 생성, 원문 미저장, 프로젝트와 Run 식별. Mock pytest 23개 통과, Pyright 오류 0개.
- 기록 보안: 프롬프트, 출력, 명령어, 상세 승인 payload는 기록하지 않고 `plan.json`, `result.json`에는 제한된 메타데이터만 저장한다. 따라서 저장된 파일은 계획 재실행 용도가 아니다.
- 남은 작업: 실제 Codex 토큰 포함 관계 검증, 취소·예외 경로에서 기록 보장, 모델별 합산 및 필터, Planning 실패 기록과 완료 전 프로세스 종료 검증.

## Phase 10 — 통합 검증 및 문서화

- 상태: 진행 중. 별도 Mock App Server 프로세스 및 Mock Backbone을 사용해 Context → 계획 → 검증 → 승인 → Worker → 사용량 기록을 통합 검증했다.
- 변경: `tests/integration/test_service.py`, `README.md`, `docs/app-server.md`.
- 검증: pytest 24개 통과, Pyright 오류 0개. Mock 결과이며 실제 모델 실행의 증거가 아니다.
- 남은 작업: Phase 2~9에 기록한 미완료 사항, 실제 UI 동작·권한·취소·외부 연결 검증, 배포 리소스 경로 검증. 실제 모델 추론을 실행하지 않았다.
- 추가 확인: 로컬에 이미 있는 setuptools를 이용해 editable 설치를 실행했고 `.venv/bin/cx --help`와 `cx models`가 동작한다. 일반 wheel 설치 및 checkout 외부 리소스 경로는 미검증이다.

## TUI 입력 및 모델 확인 개선

- 변경: `chat/tui.py`, `cli/app.py`, `routing/catalog.py`, `workers/codex_app_server.py`, `application/service.py`, `models/event.py` 및 관련 테스트.
- TUI 입력 포커스와 Enter 처리를 명확히 하고, 빈 계획/승인 패널의 고정 공간을 제거했다. `/help`, `/models`, `/project`, `/queue`는 외부 연결 없이 로컬에서 동작한다. 일반 입력은 접수와 서비스 오류를 표시하며, 모델 확인·Context 수집·Backbone 호출·계획 상태를 구조화 이벤트로 표시한다.
- `cx models --refresh` 및 TUI `/models refresh`는 실제 서버의 `model/list`를 조회한다. 서버가 반환한 `id`, `model`, `displayName`, effort를 구분하고 정확한 ID 일치와 설정의 enabled·effort 교집합만 실제 Routing에 사용한다. 확인된 마지막 목록은 `.cache`에 보관해 조회용으로 표시하며, 실행할 때는 서버를 다시 확인한다. 확인만으로 비활성 설정을 자동 활성화하지 않는다.
- 검증: prompt_toolkit 파이프 입력과 터미널 렌더링에서 `/help`, `/models`, `/project`, `/queue` 및 서비스 미연결 오류 표시를 확인했다. 별도 Mock Server 모델 새로고침, ID 매핑·effort 교집합, 잘못된 ID·활성 모델 없음에서 Planner/Worker 미호출을 검증했다. pytest 29개 통과, Pyright 오류 0개.
- 실제 환경: 이 샌드박스에서 `cx models --refresh`는 App Server 연결 종료로 실패했다. 실제 모델 목록과 effort는 여전히 미확인이며 Mock 데이터로 실제 확인을 주장하지 않는다. 기존 UI 기능과 Phase 2~10의 나머지 미완료 항목은 위 기록과 같다.
