# AI Ti Sans

AI가 쓴 티가 나는 한국어 구절에 물결 밑줄을 치는 폰트다. 글꼴을 AI Ti Sans로 바꾸면 밑줄이 보이고, 다른 글꼴로 돌아가면 사라진다. 스크립트나 확장 프로그램은 필요 없다.

![AI Ti Sans로 쓴 문장. 단어집에 있는 구절 아래에만 물결 밑줄이 있다.](docs/preview.png)

글자는 Noto Sans KR Regular 그대로다. 단어집에 있는 구절을 만나면 OpenType 문맥 치환이 그 글자들을 밑줄이 붙은 글리프로 바꾼다. 영어 폰트 [Slop Sans](https://github.com/context-dot-dev/slopsans)의 방식을 한국어에 옮겼고, 단어집은 `humanizer-kill-gpt` 스킬의 목록에서 시작해, AI가 쓴 글과 사람이 쓴 글에 나오는 횟수를 비교해 골랐다.

## 써 보기

- 저장소를 받아 `index.html`을 브라우저로 연다. 글을 붙여 넣으면 바로 밑줄이 쳐진다. **Red underline**을 체크하면 빨간 밑줄 판으로 바뀐다.
- 컴퓨터에서 쓰려면 `fonts/AITiSans-Regular.ttf`를 설치하고 편집기의 글꼴을 AI Ti Sans로 바꾼다. 빨간 밑줄 판은 `fonts/AITiSansRed-Regular.ttf`이고 글꼴 이름은 AI Ti Sans Red다. 두 판을 함께 설치해도 된다.

## 웹 페이지에서 쓰기

페이지의 `<head>`에 이 한 줄을 넣는다.

```html
<link rel="stylesheet" href="https://kargn.as/fonts/ai-ti-sans/v1/ai-ti-sans.css">
```

그다음 밑줄을 볼 곳의 글꼴을 AI Ti Sans로 바꾼다. 빨간 밑줄 판의 글꼴 이름은 `"AI Ti Sans Red"`다.

```css
.draft {
	font-family: "AI Ti Sans", sans-serif;
}
```

[조건부 항목](#밑줄이-쳐지는-구절)에도 밑줄을 치려면 `font-feature-settings: "ss01";`을 더한다.

- 웹폰트는 판마다 조각 네 개로 나뉘어 있고, 브라우저는 페이지에 있는 글자의 조각만 내려받는다. 한국어 페이지는 쓰는 판마다 약 0.7MB짜리 파일 하나를 받는다. 나머지 조각은 페이지에 한자나 가나, `「」`나 `㈜` 같은 기호가 있을 때 받는다.
- 콘텐츠 보안 정책(Content-Security-Policy)을 쓰는 사이트는 `style-src`와 `font-src`에 `https://kargn.as`를 허용해야 한다.
- 다른 곳에 직접 올리려면 `webfont/` 폴더를 통째로 복사한다. CSS가 폰트 파일을 상대 주소로 가리키므로 고칠 것이 없다. 라이선스 문서인 `OFL.txt`도 폴더에 그대로 둔다.

## 두 가지 판

밑줄 색이 다른 폰트 두 벌이 있다. 밑줄이 쳐지는 구절, 글자 윤곽, 글자 폭은 두 판이 같다. 두 판 모두 밑줄이 쳐진 글자를 옆 글자와 똑같이 그린다. 화면에 그려지는 글자 굵기는 판과 브라우저에 따라 다르다.

| | AI Ti Sans | AI Ti Sans Red |
| --- | --- | --- |
| 밑줄 색 | 글자색 | 빨강 `#FA2B40` |
| 설치하는 파일 | `fonts/AITiSans-Regular.ttf` | `fonts/AITiSansRed-Regular.ttf` |
| 웹폰트 조각 | `webfont/AITiSans-Regular-*.woff2` | `webfont/AITiSansRed-Regular-*.woff2` |
| macOS의 Chrome에서 글자 | Noto Sans KR과 픽셀까지 같다 | 밑줄이 있든 없든 모두 가늘어진다 |
| Safari의 엔진인 WebKit에서 글자 | Noto Sans KR과 픽셀까지 같다 | Noto Sans KR과 픽셀까지 같다 |
| 굵은 글씨 안에서 밑줄이 쳐진 글자 | 옆 글자와 똑같이 굵어진다 | 옆 글자와 똑같이 굵어진다. WebKit에서는 글자 사이가 조금 벌어진다 |

![AI Ti Sans Red로 쓴 문장. 밑줄이 빨갛고 본문 글자가 위 그림보다 가늘다.](docs/preview-red.png)

- 밑줄이 맞춤법 검사 표시처럼 눈에 띄어야 하면 AI Ti Sans Red를 쓴다.
- macOS의 Chrome에서 글자 굵기가 Noto Sans KR과 달라지면 안 되면 AI Ti Sans를 쓴다.
- Safari에서 볼 글에 굵은 글씨가 많으면 AI Ti Sans를 쓴다.

AI Ti Sans Red는 밑줄에 색을 넣으려고 색 글리프 테이블(COLR, CPAL)을 쓴다. macOS의 Chrome은 이 테이블이 있는 폰트의 글자를 밑줄이 없는 것까지 모두 가늘게 그린다. Chrome 159에서 32px 글자를 재면 밑줄 없는 문장의 잉크 양이 Noto Sans KR보다 2배율 화면에서 19%, 1배율 화면에서 28% 적다. 잉크 양은 글자 픽셀의 진하기를 모두 더한 값이다. `-webkit-font-smoothing: antialiased`를 쓰는 페이지에서는 차이가 8%와 16%로 줄어든다. WebKit에서는 차이가 없다.

AI Ti Sans Red에서 색 글리프는 밑줄뿐이다. 밑줄이 쳐진 글자는 글자 글리프와 폭이 0인 밑줄 글리프 둘로 그려진다. 브라우저는 색 글리프에 글꼴 다듬기와 굵은 글씨를 보통 글자와 다르게 적용한다. 밑줄이 쳐진 글자는 색 글리프가 아니어서 밑줄이 없는 글자와 똑같이 그려진다.

이 폰트에는 굵기가 하나뿐이어서 굵은 글씨는 브라우저가 만들어 낸다. WebKit은 굵은 글씨를 만들 때 글리프마다 간격을 더한다. 그래서 WebKit의 굵은 글씨에서는 밑줄이 쳐진 글자 사이가 벌어진다. 32px 글자에서 글자마다 0.9px이다. 화면에 그려진 글이 그만큼 자리보다 길어져서, 굵은 구절의 마지막 글자가 뒤따르는 글자와 겹쳐 보일 수 있다. macOS의 Chrome에서는 벌어지지 않는다.

macOS 앱에서 글자 간격을 넓히면 AI Ti Sans Red의 밑줄 친 글자 사이가 두 배로 넓어진다. macOS의 글자 엔진인 CoreText가 밑줄 글리프에도 간격을 더하기 때문이다. 글자 간격을 넓혀 쓰는 글에는 AI Ti Sans를 쓴다. 웹 페이지의 `letter-spacing`에서는 두 판의 간격이 같다.

## 밑줄이 쳐지는 구절

단어집은 [`lexicon.toml`](lexicon.toml)이다. 항목은 두 가지다.

- 기본 항목은 항상 밑줄이 쳐진다. `결론적으로`, `역할을 합니다`, `로 봅니다`처럼 AI가 쓴 글에는 자주 나오고 사람이 쓴 글에는 드문 구절이다.
- 조건부 항목은 문맥을 봐야 판단할 수 있다. `해자`는 사업 이야기에서는 AI 티지만 성 이야기에서는 평범한 낱말이다. 조건부 항목은 꺼져 있고, OpenType 기능 `ss01`을 켜면 밑줄이 쳐진다. `index.html`에서는 **Conditional entries**를 체크하고, CSS에서는 `font-feature-settings: "ss01";`을 쓴다.

`뿐만 아니라`나 `십시오`처럼 사람도 그만큼 쓰는 말은 AI 티로 알려져 있어도 기본 항목에 넣지 않는다.

밑줄은 구절의 한글과 공백, 한글 사이의 가운뎃점에만 쳐진다. 뒤에 붙은 조사에는 쳐지지 않는다. 쉼표가 조건인 항목도 있다. AI는 `아니라`나 `따라서` 뒤에 쉼표를 자주 찍고 사람은 드물게 찍어서, `속도가 아니라, 안정성`에는 밑줄이 쳐지고 `속도가 아니라 안정성`에는 쳐지지 않는다. 줄표(` — `)는 앞뒤 공백에 밑줄이 쳐진다. 항목마다 경계 조건을 둘 수 있어서, `자, 그럼`에는 밑줄이 쳐지고 `모자, 그럼`에는 쳐지지 않는다. 경계 조건을 쓰는 법은 `lexicon.toml` 첫머리에 있다.

## 한계

- 밑줄은 판정이 아니다. 밑줄이 있어도 사람이 쓴 글일 수 있고, 밑줄이 없어도 AI가 쓴 글일 수 있다.
- 폰트는 구절만 본다. 목록이 너무 길거나, 같은 조사가 되풀이되거나, 문장마다 마침표가 찍힌 것 같은 문단 단위의 티는 잡지 못한다.
- 되풀이되는 구절만 잡는다. `ss01`을 켜도 `humanizer-kill-gpt` 스킬이 구절만 보고 짚는 티의 절반 넘게 놓친다. 비유처럼 글마다 새로 지어내는 표현은 단어집에 넣어도 다른 글에서 다시 나오지 않는다.
- `ss01`을 켜면 한글 사이의 가운뎃점(`검색·구매`)에 밑줄이 쳐진다. 신문 기사는 가운뎃점을 AI만큼 자주 써서 사람이 쓴 기사에도 밑줄이 많이 쳐진다. 글자 엔진에 따라 `1·2`나 `검색·API`처럼 한글이 아닌 글자 옆에 있는 가운뎃점에도 쳐진다.
- 단어집을 고를 때 쓴 사람 글은 ChatGPT가 나오기 전의 블로그, 국민청원, 뉴스와 KatFish 데이터의 학생 글, 논문 초록이다. 업무 메일과 설명서는 없어서, 그런 글에서 사람도 자주 쓰는 말이 기본 항목에 있을 수 있다.
- 구절이 줄바꿈으로 나뉘면 다음 줄로 넘어간 부분은 밑줄이 빠진다.
- 가로쓰기를 기준으로 만들었다. Chrome의 세로쓰기에서는 밑줄이 그려지지 않는다.
- 웹폰트에서는 일본어 가나 바로 옆에 온 전각 쉼표(`，`)의 간격이 설치한 폰트보다 조금 넓다.
- macOS의 Chrome, WebKit, CoreText에서 확인했다. WebKit은 Safari의 엔진이고 CoreText는 macOS 앱이 쓰는 글자 엔진이다. Windows와 Firefox에서는 확인하지 않았다.

## 빌드

[uv](https://docs.astral.sh/uv/)가 필요하다.

```sh
uv run build.py
uv run pytest
```

`build.py`는 `lexicon.toml`과 Noto Sans KR 가변 폰트를 읽어 두 판의 TTF를 `fonts/`에 만들고, 웹폰트를 `webfont/`에 만든다. `webfont/`에는 판마다 WOFF2 조각 네 개가 있고, 두 판을 함께 담은 `ai-ti-sans.css`와 `fonts/OFL.txt`의 사본이 있다. 원본 폰트는 google/fonts 저장소의 커밋과 sha256을 고정해 `.cache/`에 내려받는다. 입력이 같으면 출력 파일의 바이트도 같다.

웹폰트를 조각으로 나누는 것은 `kargn.as`의 서버가 파일 하나를 약 735KB까지만 보낼 수 있기 때문이다. 브라우저는 CSS의 `unicode-range`를 보고 글자마다 조각을 고르고, 치환 규칙을 조각마다 따로 적용한다. 그래서 구절의 글자가 두 조각에 나뉘면 밑줄이 사라진다. 빌드는 밑줄 규칙이 보는 글자를 모두 `hangul` 조각에 넣어 이것을 막는다. 한글, 로마자, 숫자, 공백, 문장부호가 그런 글자이고, 폰트가 그 글자 대신 쓰는 전각 꼴과 세로쓰기 꼴도 들어간다. 빌드가 이 글자들을 폰트의 치환 규칙에서 계산하므로, 단어집에 새 글자가 들어와도 구절은 한 조각에 남는다.

AI Ti Sans Red는 모든 조각에 색 글리프 테이블이 있다. 테이블이 없는 조각의 글자는 macOS의 Chrome에서 옆 글자보다 굵게 그려진다.

빌드는 다음 경우에 멈춘다.

- 내려받은 원본의 sha256이 다르다.
- `lexicon.toml`의 항목이 형식에 맞지 않는다. 오류 메시지가 몇 번째 항목인지 알려 준다.
- 밑줄을 칠 글자가 원 폰트의 GPOS에 쓰인다. GPOS는 글자 사이 간격을 조정하는 표여서, 그런 글자를 다른 글리프로 바꾸면 간격이 달라진다. 가운뎃점은 로마자 옆에서만 간격이 조정되고 규칙이 그 자리를 피하므로 예외다.

`uv run pytest`는 만들어진 두 판을 모두 검사한다. HarfBuzz와 CoreText로 구절마다 밑줄이 맞게 쳐지는지, 밑줄이 없는 글이 원 폰트와 같은 글리프와 폭으로 나오는지, 원 폰트의 OpenType 기능이 그대로 동작하는지 본다. Chrome이 있으면 헤드리스로 화면을 찍어 밑줄이 구절 아래에만 있는지 픽셀로 본다. AI Ti Sans는 밑줄 없는 글이 원 폰트와 픽셀까지 같아야 하고, AI Ti Sans Red는 색이 구절 아래에만 있어야 한다. 웹폰트는 `webfont/ai-ti-sans.css`를 읽어 검사한다. 구절의 글자가 모두 한 조각에 있는지, 그 조각이 구절을 TTF와 똑같이 그리는지 HarfBuzz로 본다. 한글, 한자, 가나, 기호가 섞인 줄은 Chrome에서 조각으로 그린 것과 TTF로 그린 것이 픽셀까지 같아야 한다. CoreText 검사는 macOS에서만 돈다.

## 단어집 고치기

1. `lexicon.toml`에 항목을 넣거나 고친다. 기본 항목과 조건부 항목을 나누는 기준은 [AGENTS.md](AGENTS.md)의 단어집 절에 있다.
2. 경계 조건을 넣었으면 `tests/test_ground_truth.py`에 밑줄이 쳐져야 하는 문장과 쳐지면 안 되는 문장을 더한다.
3. `uv run build.py`와 `uv run pytest`를 돌리고, 다시 만들어진 `fonts/`와 `webfont/`의 파일을 함께 커밋한다.
4. 새 웹폰트를 공개하려면 `webfont/`를 `kargnas/test-af` 저장소의 `resources/fonts/ai-ti-sans/`에 새 버전 폴더(`v2`)로 복사해 배포하고, 이 문서의 주소를 새 폴더로 바꾼다. 한 번 공개한 버전 폴더는 브라우저에 1년 동안 캐시되므로 고치지 않는다.

## 라이선스

- `fonts/`와 `webfont/`의 폰트 파일은 [SIL Open Font License 1.1](fonts/OFL.txt)을 따른다. Noto Sans KR의 수정본이고, 원 저작권 표시는 `Copyright 2014-2021 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'`다. 예약된 이름 `Source`는 이 폰트의 이름에 쓰지 않는다.
- 코드와 단어집은 [GPL-3.0](LICENSE)을 따른다.
