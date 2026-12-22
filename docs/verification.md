# Mac 실제 환경 검증 절차

이 절차는 사용자가 일반 Mac 터미널에서 직접 실행하기 위한 것이다. 실제 서비스 검증 결과는 Mock 테스트 결과와 별도로 기록한다. 모델 추론이나 파일 변경이 필요한 단계는 사전에 사용자가 명시적으로 승인한 경우에만 수행한다. 승인된 실행 계획이라도 실제 Codex 권한 요청은 별도로 확인한다. 예상과 다른 권한 요청은 거부하고 중단한다.

## 1. Python 및 설치

```sh
cd ~/Programming/Project/StartUp/ai-harness
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python --version
cx --help
pytest -q
pyright
```

Editable 설치는 checkout의 리소스를 사용한다. Wheel 설치는 해당 Python 환경의 `share/ai-harness` 리소스를 사용한다. 별도 임시 wheel 환경에서 리소스 조회를 확인했으며, 다른 Python 배포 환경에서도 동일하게 확인한다.

## 2. Ollama 연결과 모델 확인 (추론 없음)

```sh
ollama list
curl --fail http://127.0.0.1:11434/api/tags
```

`qwen3:8b`가 설치되어 있고 Ollama 서버가 실행 중인지 확인한다. 기본 설정은 `config/settings.toml`에 있다. 모델 설치 또는 서버 실행은 사용자의 환경에 맞게 별도로 결정한다.

## 3. qwen3:8b Structured Output (실제 추론 승인 필요)

승인을 받은 후 다음 명령으로 하나의 작은 schema 응답을 확인한다. 이 단계는 모델 추론이며 실제 프로젝트 파일을 변경하지 않는다.

```sh
curl --fail --max-time 120 http://127.0.0.1:11434/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen3:8b","stream":false,"think":false,"format":{"type":"object","properties":{"ok":{"type":"boolean"}},"required":["ok"],"additionalProperties":false},"messages":[{"role":"user","content":"Return JSON with ok set to true."}]}'
```

응답의 `done`과 `message.content`가 완전한 JSON인지 확인한다. 이 확인은 Harness 전체 Execution Plan 품질 검증을 대신하지 않는다.

## 4. Codex App Server 실행 (추론 없음)

```sh
codex --version
codex app-server --help
```

서버 자체의 초기화·모델 목록은 다음 단계의 `cx models --refresh`로 확인한다. 인증과 샌드박스 설정을 변경하거나 권한 정책을 우회하지 않는다.

## 5. 실제 Model Registry 조회 (추론 없음)

```sh
cx models
cx models --refresh
```

서버가 표시한 실제 `model` ID와 노력 수준을 `config/models.json`과 비교한다. 후보 ID가 서버 ID 또는 모델명과 정확히 일치하고 설정에서 명시적으로 활성화된 경우에만 그 교집합이 routing에 사용된다. 표시 이름만 같다는 이유로 자동 매핑하지 않는다. 서버 확인이 실패하면 캐시는 실제 실행 허가로 취급되지 않는다. `config/models.json` 변경 전 실제 목록과 조직의 모델 사용 정책을 확인한다.

## 6. 실제 Planning (실제 추론 승인 필요)

임시 프로젝트만 사용한다. 아래는 `shared` target을 가진 임시 프로젝트를 만든다. 이 명령은 임시 디렉터리에 설정 파일을 생성한다.

```sh
HARNESS_TEST_PROJECT="$(mktemp -d)"
printf '[project]\nname = "Harness verification"\n[targets.shared]\npath = "."\ndescription = "Temporary project"\n' > "$HARNESS_TEST_PROJECT/.harness.toml"
```

서버에서 확인되고 활성화된 모델이 있어야 한다. 승인을 받은 후:

```sh
cx plan --project "$HARNESS_TEST_PROJECT" '현재 프로젝트 설정을 읽기 전용으로 설명해줘.'
```

계획에 유효한 target, 실제 확인된 모델·effort, dependency와 수용 기준이 있는지 확인한다. 한 요청에서 Backbone이 한 번만 호출되어야 한다. 실제 코드 변경 작업을 실행하지 않는 `plan` 명령이다.

## 7–9. 계획 승인, 최소 범위 작업 및 Permission Approval

실제 모델 호출과 Codex Worker 실행은 사용자 승인이 필요하다. 아래 명령은 읽기 전용 요청이지만 모델이 제안하는 도구 사용은 실행 전 확인해야 하며, 작업 디렉터리만으로 파일 접근이 격리되지는 않는다.

```sh
cx run --project "$HARNESS_TEST_PROJECT" '현재 프로젝트 설정을 읽기 전용으로 설명해줘. 파일을 수정하거나 명령을 실행하지 마.'
```

전체 계획을 검토한 후에만 `run`을 입력한다. 빈 입력은 실행을 승인하지 않는다. 별도의 Codex Permission Approval이 나타나면 종류·명령·대상·권한을 검토하고 예상하지 못한 요청은 거부한다. 읽기 전용 요청에서는 권한 요청이 없을 수 있으므로 이를 권한 UI 검증 성공으로 기록하지 않는다. 별도 승인 없이 실제 프로젝트 파일을 수정하는 테스트를 진행하지 않는다.

## 10. Token Tracking

```sh
cx stats
```

계획과 작업의 실제 보고값을 확인하고, 제공되지 않은 값은 null로 남아 있는지 확인한다. 상세 원문과 명령은 저장하지 않는다. 금액이나 구독량은 계산하지 않는다. 추론하지 않은 경우 실제 토큰을 검증했다고 기록하지 않는다.

## 11. TUI

```sh
cd "$HARNESS_TEST_PROJECT"
cx
```

`/help`, `/project`, `/models`, `/queue`의 응답과 `/models refresh`를 확인한다. 실제 모델 호출 없이 UI 흐름을 점검하려면 `cx --mock`을 사용할 수 있으며 화면에 `[MOCK]`가 표시된다. 실제 계획 생성에는 모델 호출 승인이 필요하다. 계획·권한 승인 메뉴, 한글 입력, 창 크기 변경과 종료를 사용하는 터미널에서 확인하고, 아직 구현되지 않은 기능은 [구현 상태](implementation-status.md)에 기록한다.

## 12. Tovely 연동

실제 앱 소스를 수정하지 않는다. 프로젝트 루트의 `.harness.toml` 유무와 target 경로를 읽기 전용으로 확인한다. 해당 파일 생성·변경이나 다른 저장소의 설정 변경이 필요하면 먼저 사용자 승인을 받는다. 설정이 이미 존재한다면 해당 경로를 지정해 `/project`와 `cx plan`을 확인한다. `cx plan`은 실제 모델 추론이므로 별도 승인이 필요하다.
