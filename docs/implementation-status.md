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
