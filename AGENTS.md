# AGENTS.md

이 저장소에서 일하는 에이전트가 지킬 규칙이다. 사용법과 빌드 계약은 [README.md](README.md)에 있다.

## 생성물

- `fonts/`의 TTF 두 개와 `webfont/`의 모든 파일은 `uv run build.py`가 만든다. 손으로 고치지 않는다.
- `build.py`나 `lexicon.toml`을 바꿨으면 다시 만든 `fonts/`와 `webfont/`의 파일을 같은 커밋에 넣는다. 빌드는 같은 입력에 같은 바이트를 내므로, 커밋한 뒤 한 번 더 빌드해서 `git status`가 깨끗한지 본다.
- `docs/preview.png`와 `docs/preview-red.png`는 `index.html`과 `index.html?red`를 헤드리스 Chrome으로 찍은 것이다. 표본 문장, 밑줄 모양, 페이지 모양이 바뀌면 둘 다 다시 찍는다.

```sh
shoot() {
	"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --hide-scrollbars \
		--user-data-dir="$(mktemp -d)" --force-device-scale-factor=2 --window-size=1000,560 \
		--virtual-time-budget=5000 --screenshot="docs/$1" "file://$PWD/index.html$2"
}
shoot preview.png ""
shoot preview-red.png "?red"
```

## 단어집

- 구절은 `lexicon.toml`에만 둔다. `build.py`에는 구절을 쓰지 않는다.
- 항목은 AI가 쓴 글과 사람이 쓴 글에서 나온 횟수를 비교해 정한다. 사람 글은 ChatGPT가 나오기 전에 쓴 것만 쓴다. 장르가 하나뿐인 AI 글에만 나오는 말은 말투가 아니라 그 장르의 낱말일 수 있으니 넣지 않는다.
- 기본 항목은 다음 둘 중 하나를 만족해야 한다.
  - 출처를 가린 문맥 판정에서 3분의 2 이상이 티이고, AI 글에 2배 이상 많고, 사람 글 10만 자에 1번 이하로 나온다.
  - AI 글에 10배 이상 많고, 두 가지 이상의 글이나 세 회사 이상의 모델에서 나온다.
- 문맥을 봐야 판단할 수 있는 항목은 `conditional = true`로 두고, `note`에 그 말이 정상으로 쓰이는 경우를 적는다. 문맥을 12개 이상 봐도 티가 20%보다 적으면 단어집에 넣지 않는다.
- 스킬 목록에 있어도 위 기준을 따로 확인한다. 사람이 더 자주 쓰는 말도 그 목록에 있다. 비교할 글에 거의 나오지 않는 스킬 항목은 그대로 둔다.
- 단어집을 고치는 데 쓴 글로 결과를 채점하지 않는다. 글을 처음에 둘로 나눠 한쪽은 채점에만 쓴다.
- 채점에 쓴 대화 기록과 내려받은 글은 저장소에 넣지 않는다.
- 횟수, 목록 길이, 문장 구조처럼 구절 하나로 판단할 수 없는 티는 단어집에 넣지 않는다.
- 경계 조건을 더하거나 바꾸면 `tests/test_ground_truth.py`에 손으로 쓴 사례를 더한다. `tests/support.py`의 정규식 오라클은 단어집을 그대로 읽으므로 단어집의 실수를 잡지 못한다.

## 웹폰트 조각

- 밑줄 규칙이 보는 글자는 모두 한 조각에 둔다. 브라우저가 치환 규칙을 조각마다 따로 적용해서, 구절의 글자가 두 조각에 나뉘면 밑줄이 사라진다. 이 글자들은 `build.py`가 치환 규칙에서 계산한다. 목록을 손으로 적지 않는다.
- AI Ti Sans Red의 모든 조각에 색 글리프 테이블을 남긴다. 테이블이 없는 조각의 글자는 macOS의 Chrome에서 옆 글자보다 굵게 그려진다.

## 원 폰트와의 관계

- 원 폰트의 글리프, 메트릭, 기존 GSUB 조회는 바꾸지 않는다. 새 글리프와 새 조회를 뒤에 덧붙이기만 한다.
- 밑줄 글리프는 한글 음절과 공백에만 만든다. 문장부호는 GPOS 커닝에 쓰여서, 다른 글리프로 바꾸면 자간이 달라진다.
- 색 글리프 테이블(COLR, CPAL)은 AI Ti Sans Red에만 넣고 밑줄을 칠하는 데만 쓴다. AI Ti Sans에는 색 글리프 테이블을 넣지 않는다. macOS의 Chrome이 그런 폰트의 모든 글자를 다르게 그려서 `tests/test_render.py`가 실패한다.
- 글자의 윤곽이 들어간 글리프를 색 글리프로 만들지 않는다. 브라우저가 색 글리프에는 글꼴 다듬기와 굵은 글씨를 보통 글자와 다르게 적용해서, 그 글자가 옆 글자와 다르게 그려진다. `tests/test_render.py`와 `tests/test_coretext_drawing.py`가 이것을 검사한다.
- AI Ti Sans Red는 AI Ti Sans에 다음만 더한 것이다. 글자 없이 물결만 있는 글리프의 폭을 0으로 바꾼다. 밑줄 친 글자를 그 물결 글리프와 원래 글자 글리프로 나누는 조회 하나를 맨 뒤에 붙이고, 단어집 조회가 등록된 기능 모두에 등록한다. 색 테이블과 이름을 넣는다. 그 밖의 글리프, 메트릭, 조회를 한 판에서만 바꾸지 않는다.
- 밑줄 친 공백은 나누지 않고 글리프 하나로 둔다. WebKit이 공백 문자에 딸린 글리프마다 공백 폭을 줘서, 나누면 공백이 두 배로 벌어진다.
- 폰트 이름(nameID 1, 3, 4, 6)에 `Source`와 `Noto`를 쓰지 않는다. `Source`는 원 폰트의 예약된 이름이다. nameID 0, 7, 8, 9, 11, 13, 14와 `fonts/OFL.txt`는 그대로 둔다.

## 검증

- 끝내기 전에 `uv run build.py`와 `uv run pytest`를 돌린다. macOS에서는 CoreText 테스트와 Chrome 테스트가 건너뛰어지지 않아야 한다.
- 브라우저는 헤드리스로만 띄우고 `--user-data-dir`에 임시 폴더를 준다. 만든 폰트를 시스템에 설치하지 않는다.
- Python은 `uv`로만 실행한다.
