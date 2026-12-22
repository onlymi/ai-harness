# 구현 및 검증 상태

기준 문서: [implementation-plan.md](implementation-plan.md). 구현 상태와 검증 상태는 별개다. 아래 상태는 현재 코드 기준이며, Mock 성공을 실제 모델·서비스 검증으로 간주하지 않는다.

| Phase / 요구사항 | 구현 상태 | 검증 상태 및 남은 작업 |
| --- | --- | --- |
| 1 초기 구성·참조 분석 | Implemented | Mock Verified: 참조 코드와 이미지 분석, 독립 저장소 및 src 구조. |
| 2 프로젝트 탐색·target 경계 | Partially Implemented | Mock Verified: `.harness.toml`, 상위 탐색, 경로와 symlink 검사, 프로젝트 목록. TUI 프로젝트·target 선택과 현재 디렉터리 기본 target은 Mock 검증 완료. Real Environment Verified: 임시 venv에 wheel을 설치하고 checkout 외부에서 리소스를 읽었다(의존성은 기존 venv 공유). |
| 2 컨텍스트·격리 | Partially Implemented | Mock Verified: 범위별 AGENTS, 바이트 제한, 제외 규칙 및 task별 context. 비 Git 프로젝트의 `.gitignore`가 존재하면 안전하게 컨텍스트 읽기를 제한한다. 관련 정보 수집과 세부 ignore 동작 보완이 필요하다. |
| 3 모델 레지스트리·데이터 모델 | Partially Implemented | Mock Verified: 설정, 서버 ID/effort 교집합, Pydantic 계획·결과·이벤트. 실제 서버 모델은 Blocked by Environment; 확인 전 후보 비활성 유지. |
| 4 Ollama·Planner | Partially Implemented | Mock Verified: 단일 provider 호출, schema, JSON 오류, 원본 요청과 제약. 실제 qwen3:8b Structured Output·요청 유형별 품질은 미검증이며 실추론은 별도 승인 필요. |
| 5 계획 검증·순서 | Partially Implemented | Mock Verified: 모델·target·ID·DAG·task 수·경로 검증 및 순차 순서. 승인 시와 실행 직전 모델 목록 재조회는 Mock 검증 완료. 전체 예외 경로 검증 필요. |
| 6 Codex Worker | Partially Implemented | Mock Verified: stdio 초기화, model/list, task별 thread/turn, 승인 ID, 출력, 토큰. thread 시작 중 취소는 Mock 검증 완료. Mock 서버 비정상 종료와 그 전 토큰 보존 검증 완료. 유사 명령·네트워크·세션 선택을 schema 기반 Mock 검증했다. 실제 권한 승인 검증은 미완료. 실제 App Server는 Blocked by Environment. |
| 7 Service·승인·대기열 | Partially Implemented | Mock Verified: 승인 전 실행 차단, 계획 재검증, 단일 planner 호출, 선행 결과·실패 시 중단, 대기열 스냅샷. 실패 후 큐 일시정지 및 명시적 시작은 구현했다. 추가 취소·오류 시 기록 및 실제 서비스 통합 검증 필요. |
| 8 CLI·TUI | Partially Implemented | Mock Verified: `cx`, `plan`, `run`, `models`, `config`, `stats`, 기본 TUI·승인 및 오프라인 `/help`·`/models`·`/project`·`/queue`. Real Environment Verified: 실제 Mac CLI `--help`, `models`는 사용자 확인. 프로젝트·target·수동 모델 선택, 큐 편집, 내역 및 입력 높이 명령을 추가했다. 계획 문서의 slash 명령 연결; 마우스 승인 선택 및 높이 조작은 단위 Mock 검증. 전체 명령과 PageUp/Down의 실제 터미널 검증은 필요하다. 드래그 선택 시 클립보드 복사 및 target/model 색상 구현. 구분선 드래그는 prompt_toolkit 호환 경로와 Mock 검사 구현. 실제 터미널의 드래그·마우스·클립보드 검증은 미완료. |
| 9 토큰·기록 | Partially Implemented | Mock Verified: 누적 이벤트 스냅샷, 작업 결과·프로젝트별 JSON/JSONL, 비밀 가능성이 있는 원문 생략. 계획 실패 기록은 Mock 검증 완료. 계획 취소, 실행 중 일부 예외 기록 및 모델·프로젝트·Run별 집계는 Mock 검증 완료. 모든 예외 경로의 기록은 미검증. 실제 토큰 의미 검증 필요. |
| 10 통합·문서 | Partially Implemented | Mock Verified: Mock Provider→계획→승인→Mock Server→결과 기록. 실제 Ollama·App Server·권한·모델 적용·TUI 대화는 미검증. TUI 입력부터 Mock Provider·Mock Server·권한 거부·기록까지 E2E 검증 완료. 실제 TUI 실행 검증은 별도 필요하다. wheel 리소스와 verification 문서는 준비되었다. |

## 최근 변경 및 검증

- Context 설정의 제외 규칙을 계획과 task별 Context 수집에 연결하고 해당 target의 AGENTS 지시만 Worker에 전달한다. 변경: `application/service.py`, `cli/app.py`, `tests/integration/test_service.py`.
- 기존 모델 조회는 `cx models --refresh`, TUI `/models refresh`에서 실제 서버의 ID·모델명·effort를 조회한다. 실행 후보는 활성 설정과 서버의 정확한 일치만 허용한다. 캐시는 조회용이며 실행 시 다시 확인한다.
- 기존 실행 기록은 프롬프트·출력·명령·권한 상세 대신 제한된 메타데이터를 저장한다. 저장된 계획은 재실행용이 아니다.
- 현재 Mock 테스트: pytest 69개 통과, Pyright 오류 0개. 사용자가 일반 Mac 터미널에서 `cx --help`, `cx models`를 확인했다. 실제 추론, App Server의 model/list 및 권한 처리는 확인하지 않았다.
- 이 샌드박스에서 App Server는 Codex 상태 DB 접근 거부로 시작되지 않았다. 기존 샌드박스 외 실행 요청은 `sandbox_approval: false`에 의해 자동 거절되었다. 동일 권한 요청을 반복하지 않는다.

- Worker thread 시작 중 취소 요청을 보존해 turn ID 확인 후 interrupt한다. 계획 실패는 사용자 원문 없이 상태·확인 가능한 사용량과 경과 시간으로 기록한다. 변경: `workers/codex_app_server.py`, `application/service.py`, 관련 Mock 테스트. 설정 기본 Ollama 모델은 요청된 `qwen3:8b`이며 설치와 추론은 미검증이다.
- 실제 Mac의 단계별 절차를 `docs/verification.md`에 추가했다. 읽기 전용 점검과 추론·파일 변경 승인 단계를 구분하며 Tovely 설정을 자동 수정하지 않는다.
- 비 Git 프로젝트에 적용 가능한 `.gitignore`가 있으면 임의로 무시하지 않고 컨텍스트 수집을 제한한다. 심볼릭 링크가 프로젝트 내부의 `.env` 등 제외 경로를 가리켜도 읽지 않는다. 변경: `context/manager.py`, `tests/unit/test_workspace.py`.
- TUI에 `/project <path>`, `/project list`, `/target`, `/model`, `/edit`, `/history`, `/last`, `/plan`, `/approval`, `/resize`, `/queue start`를 연결했다. 큐 항목은 프로젝트 전환 후에도 등록 당시 설정을 보존하며 실패 후 자동으로 다음 요청을 시작하지 않는다. 관련 선택지와 큐 보존은 Mock 테스트로 검증했다.
- 승인 및 실행 직전 `model/list`와 registry를 재조회한다. 승인 후 모델이 비활성화되면 Worker를 시작하지 않는 Mock 검증을 추가했다. 변경: `application/service.py`, `cli/app.py`, `tests/integration/test_service.py`.
- Wheel에 공통 설정·프롬프트·schema를 포함하고 checkout 또는 설치 환경의 리소스를 찾도록 했다. 별도 임시 venv에서 wheel 설치 후 `/private/tmp`에서 `cx models`와 실제 로딩 경로를 확인했다(의존성은 기존 venv를 공유).
- CLI는 기본 target 미지정 시 현재 위치에서 target을 추론하고, `--target auto`는 명시적으로 auto를 유지한다. 관련 Mock 테스트와 TUI 전체 흐름 검증을 추가했다. 변경: `cli/app.py`, `tests/unit/test_cli_tui.py`, `tests/integration/test_service.py`.
- task별 target과 실행 시간을 결과에 기록하고, 토큰 이벤트마다 스냅샷을 저장한다. 실행 중 Context 오류 및 task 취소 예외 시 이전 결과·확인된 사용량을 보존하며 모델·프로젝트·Run별 합계는 누락값 개수도 표시한다. 변경: `application/service.py`, `models/result.py`, `tracking/run_tracker.py`, CLI/TUI stats 및 테스트.
- TUI 메뉴 마우스 선택, 입력창 자동/수동 높이, 로그 페이지 이동, `/continue` 및 제한된 `/load`를 추가했다. `/load`는 파일을 입력창에 넣어 검토하게 하며 프로젝트 외부·제외·민감·대용량 파일을 거부한다. 변경: `chat/tui.py`, `context/manager.py`, 관련 테스트.
- Planning 도중 취소 시 진행 중 HTTP 요청은 timeout/반환까지 계속될 수 있으나 응답 계획은 폐기한다. 실행 직전 모델 취소 또는 검증 실패도 실패·skipped 결과로 저장한다. Mock 테스트로 Worker 미실행과 기록을 검증했다.
- Mock App Server가 토큰 이벤트 후 비정상 종료되는 경우 실패와 이전 토큰을 보존한다. thread 기본 모델/effort가 turn 실제 적용을 증명하지 않으므로 effective 값은 확인 전 null로 둔다. 변경: Worker, Mock fixture, 통합 테스트 및 `docs/app-server.md`.
- 승인 패널에서 방향키 또는 마우스로 명시적으로 선택하기 전 빈 Enter만으로 실행/권한을 승인하지 않는다. 계획 취소 시 Worker를 실행하지 않고 취소된 결과를 저장한다. `/plan <요청>`도 기존 서비스의 계획 생성과 승인 흐름에 연결했다.
- Execution Plan의 target 및 모델 색상을 데이터에 연결하고 reference의 텍스트 선택·스크롤·Mac 클립보드 처리 방식을 적용했다. 색상은 Mock 검증했으며 실제 터미널에서의 드래그 복사는 미검증이다.
- Planner에 설정된 모델별 routing guidance를 전달하고, Worker에 task 범위·해당 요구사항·수용 기준을 전달한다. 체크인된 JSON Schema가 Pydantic 원본과 일치하는 테스트를 추가했다.
- reference 구현을 참고해 입력창 구분선 드래그를 추가했다. prompt_toolkit 렌더러 내부 호환 경로는 사용할 수 없으면 기존 `/resize`를 유지한다. 상태 조작은 Mock 검증했고 실제 터미널 호환성은 미검증이다.
- Ollama 정상 Structured Output 요청과 연결 실패·timeout·불완전 응답·잘못된 JSON을 Mock으로 검증하고 자동 재시도 없이 구분된 오류를 표시한다. 실제 Ollama 및 모델 추론은 여전히 미검증이다.
- `cx --mock`은 `[MOCK]`로 명확히 구분되는 시뮬레이션 TUI를 연다. Backbone·Codex 호출, 프로젝트 변경 및 실제 실행 통계 저장을 수행하지 않는다. 이 옵션을 일반 `run` 등 하위 명령에 적용하는 것은 거부한다.
- `cx stats` 및 TUI `/stats`에서 task별 값뿐 아니라 미실행·계획 실패 Run의 Backbone 사용량도 조회한다. 확인되지 않은 값은 null을 유지한다.
- TUI 대기열 제한을 공통 설정과 연결하고 승인 응답에 `ApprovalResolved` 이벤트를 추가했다. Mock TUI 전체 흐름에서 이벤트 기록을 확인한다.
- Mock App Server 초기화 전 비정상 종료 시 프로세스 정리, 실패 후 대기열이 자동 실행되지 않는 동작을 테스트했다.

## 잔여 요구사항의 명시적 분류

- **Partially Implemented:** `required_context`의 프로젝트 내부 텍스트 파일을 크기·경로·제외 규칙과 기본 자격증명 패턴 검사 후 Worker에 전달한다. 기본 패턴 검사는 모든 비밀을 식별하지 못하므로 파일 검토가 필요하다. **Not Implemented:** 사용 가능한 MCP/도구 자동 탐색; 미등록 도구 요구는 거부한다.
- **Partially Implemented:** schema 기반 유사 명령 execpolicy와 네트워크 정책 제안 선택, 추가 권한 세션 선택을 구현하고 Mock 검증했다. 실제 App Server에서 제안·승인 동작은 미검증이다.
- **Partially Implemented:** 프로젝트 선택은 `/project list`와 경로 입력으로 제공하며 별도의 방향키 프로젝트 선택 메뉴는 없다. 비 Git 프로젝트에서 `.gitignore`가 있으면 전체 context를 보수적으로 제한한다.
- **Partially Implemented:** 계획 생성 취소는 이미 진행된 Ollama HTTP 호출을 중단하지 않고 반환 후 계획을 폐기한다. 모든 종류의 비정상 종료에서 기록 보장은 검증하지 못했다.
- **Mock Verified:** 단순·복합·frontend·backend·full-stack의 사전 작성된 Mock 계획에 대해 원본 요청, target 제약, 의존성 및 Worker 전달을 확인했다. 이는 Qwen의 실제 분해·선택 품질을 검증한 것이 아니다.
- **Real Environment Verified:** 사용자가 확인한 Mac CLI 도움말과 모델 설정 조회, 별도 임시 venv의 wheel 리소스 조회. 나머지 실제 모델·권한·마우스 호환성 검증은 미실시다.
- **Blocked by Environment:** 이 세션의 실제 App Server 상태 DB 접근. 같은 승인 요청은 반복하지 않았다. 실제 Ollama 모델 추론은 별도 승인 전 수행하지 않았다.
- 승인 선택지는 요청에 포함된 실제 제안으로부터 생성한다. 유사 명령과 네트워크 제안은 명시적으로 선택한 경우에만 서버의 원래 제안을 응답하며, 파일 변경 이벤트에서 확인된 경로와 cwd도 승인 정보에 포함한다.
- Planner가 요청한 추가 컨텍스트는 승인 전과 실행 직전 프로젝트 범위·제외 규칙·크기를 검사하고 task별 예산 안에서 Worker에 전달한다. 파일명 및 자격증명 패턴 검사는 완전한 비밀 탐지기가 아니다.
