# dev-workflow

[English](README.en.md)

AI 코딩 도구와 개발할 때 반복하는 작업의 절차를 모아 둔 저장소입니다. 지금은 주석 검수 워크플로가 있으며, Claude Code 플러그인으로 설치해 사용할 수 있습니다.

주석을 어떻게 쓸지 같은 규칙은 각 프로젝트의 문서에 둡니다. 이 저장소에는 그 규칙에 맞춰 작업하는 순서와 스크립트가 있습니다. 덕분에 여러 프로젝트에서 같은 절차를 쓸 수 있고 AI 도구를 바꾸더라도 프로젝트 문서는 고치지 않아도 됩니다.

## 워크플로

| 이름 | 하는 일 |
|---|---|
| [주석 검수](core/comment-review/README.md) | 새로 쓰거나 고친 주석을 모두 찾아 프로젝트 규칙에 맞는지 확인하고 대안을 제안합니다. 어떤 문장을 쓸지는 사용자가 고릅니다 |

플러그인을 켜 두면 세션을 시작할 때와 대화가 압축된 뒤에 프로젝트의 주석 규칙과 커밋 메시지 규칙을 AI에게 자동으로 알려 줍니다.

## 설치

Claude Code에서 다음 명령을 실행합니다.

```
/plugin marketplace add codejellydev/dev-workflow
/plugin install dev-workflow@dev-workflow --scope local
```

`--scope local`을 붙이면 현재 프로젝트에서만 플러그인이 켜집니다. GitHub SSH 키가 없다면 설치하기 전에 환경 변수 `CLAUDE_CODE_PLUGIN_PREFER_HTTPS`를 `1`로 설정해야 합니다.

## 사용

플러그인을 설치한 프로젝트에서 `/dev-workflow:comment-review`를 실행합니다. 먼저 아래의 설정 파일을 프로젝트에 추가해야 합니다.

검수할 주석은 웹 페이지(아티팩트)로 보여 줍니다. 따라서 아티팩트를 게시할 수 있는 Claude Code 환경이 필요합니다.

## 프로젝트 설정

프로젝트 루트에 `.conventions.json`을 만들고 규칙이 적힌 문서의 위치를 적습니다.

```json
{
  "comments": {
    "document": "docs/conventions.md",
    "section": "주석",
    "vocabulary": "docs/vocabulary.json",
    "decisions": "docs/decisions.json",
    "checks": { "summaryPeriod": true }
  },
  "commits": {
    "document": "docs/git.md",
    "section": "커밋 메시지"
  }
}
```

- `document`는 규칙을 적은 문서이고, `section`은 그 문서에서 읽을 `##` 제목에 들어 있는 말입니다.
- 필요 없는 항목은 적지 않아도 됩니다. 파일이 없는 프로젝트에서는 아무 규칙도 읽지 않습니다.
- `vocabulary`, `decisions`, `checks`는 [주석 검수 문서](core/comment-review/README.md#프로젝트-설정)에서 설명합니다.

## 구조

| 위치 | 내용 |
|---|---|
| `core/<워크플로>/` | 작업 절차와 프롬프트, 스크립트. 특정 AI 도구에 의존하지 않습니다 |
| `core/session-rules/` | 세션에 프로젝트 규칙을 알려 주는 스크립트 |
| `core/conventions.py` | `.conventions.json`을 읽는 공용 코드 |
| `claude/` | Claude Code에서 워크플로를 실행하는 데 필요한 스킬, 에이전트, 훅, 검수 페이지 |
| `projects/<이름>/` | 특정 프로젝트에서만 쓰는 기능. 아직 비어 있습니다 |

`claude/`처럼 워크플로를 AI 도구에 연결하는 부분을 어댑터라고 부릅니다. 이 저장소는 Claude Code 플러그인 마켓플레이스 역할도 합니다.

## 기능 추가

### 워크플로

1. `core/<이름>/procedure.md`에 작업 절차를 씁니다. 특정 도구의 이름이나 기능은 넣지 않습니다.
2. 판단이 필요 없는 작업은 스크립트로 만들어 `scripts/`에 넣습니다.
3. 프로젝트에 필요한 파일과 워크플로의 한계를 `README.md`에 적습니다.
4. 어댑터마다 이 워크플로를 실행하는 명령이나 스킬을 추가합니다.

### 어댑터

1. 저장소 루트에 도구 이름으로 폴더를 만듭니다.
2. `procedure.md`의 절차를 그대로 실행하는 명령이나 스킬을 워크플로마다 만듭니다.
3. 검수할 내용을 보여 주고 답을 받는 화면은 도구에 맞게 구현합니다.

프로젝트마다 달라지는 규칙은 이 저장소에 넣지 않고 프로젝트에서 읽습니다.

### 로컬에서 확인

`claude --plugin-dir <이 저장소 경로>`로 실행하면 수정 중인 플러그인을 바로 써 볼 수 있습니다. 실행한 뒤에 고친 내용은 `/reload-plugins`로 다시 불러옵니다.

스크립트 테스트는 저장소 루트에서 `python -m unittest discover -s tests`로 실행합니다.

## 라이선스

[MIT](LICENSE)
