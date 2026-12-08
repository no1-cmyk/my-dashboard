# 나의 대시보드

오늘의 할 일 · 날씨 · 주요 경제지표와 주식 · 공유 메모 · 주식 배수 계산기 · 무료 게시판을 한 페이지에 모은 개인 대시보드입니다.
GitHub Pages로 서비스되고, 시세는 GitHub Actions가 30분마다 갱신합니다.

- 주소: https://no1-cmyk.github.io/my-dashboard/

## 구성

| 경로 | 설명 |
| --- | --- |
| `index.html` | 대시보드 본체 (HTML/CSS/JS 한 파일, 빌드 없음) |
| `board.html` | 게시판 글 보기·쓰기·수정 페이지 (제목을 누르면 이 페이지로 전환) |
| `data.json` | Actions가 만드는 시세 스냅샷 (페이지가 읽어서 표시) |
| `data.json` 외 | 개인 데이터(할 일·게시글·스크랩·메모)는 이 저장소에 두지 않고 비공개 저장소 `no1-cmyk/my-dashboard-data`에 저장합니다 |
| `scripts/fetch_data.py` | 시세 수집기 (표준 라이브러리만 사용) |
| `.github/workflows/update-data.yml` | 30분마다 `data.json` 갱신 (백업: `setup/update-data.yml.txt`) |

## 접속 잠금 (🔒)

사이트를 열면 먼저 아이디·비밀번호를 묻는 잠금 화면이 뜨고, 통과해야 본문이 보입니다.

- 아이디와 비밀번호는 **SHA-256 해시로만** 비교합니다(두 파일에는 해시값만 있고 평문은 없습니다).
  `crypto.subtle.digest`를 쓰고, 쓸 수 없는 환경에서는 같은 결과를 내는 동기 SHA-256으로 대체합니다.
- **로그인 유지**(기본 체크)를 켜면 `localStorage`(`dash.auth.v1`)에, 끄면 그 탭의 `sessionStorage`에만 인증 토큰(해시)을 남깁니다.
- 상단의 **🔒** 버튼으로 언제든 다시 잠급니다(토큰 삭제 후 새로고침).
- `index.html`과 `board.html`은 같은 토큰을 씁니다 — 한 번만 로그인하면 됩니다.
- 비밀번호를 바꾸려면 두 파일의 `AUTH_ID_HASH`·`AUTH_PW_HASH`·`AUTH_TOKEN` 값을 새 아이디·비밀번호의 SHA-256으로 바꿉니다.

> **한계:** 이 잠금은 브라우저로 들어와 보는 사람을 막는 화면일 뿐입니다. 저장소와 Pages가 공개(PUBLIC)라서
> `index.html` 소스와 `data.json`(시세)은 주소를 알면 로그인 없이도 직접 열립니다.
> 개인 데이터(할 일·게시글·스크랩·메모)는 이 저장소에 없고 **비공개 저장소** `no1-cmyk/my-dashboard-data`에만 있어서,
> `repo` 권한 토큰이 없으면 페이지에도 전혀 표시되지 않습니다.

## 데이터

- **날씨**: 브라우저에서 Open-Meteo를 직접 호출합니다(키 없음).
  동탄(37.2075, 127.0581) · 진주(35.1800, 128.1076) · 세종(36.4801, 127.2890) · 서울 강남(37.4979, 127.0276)
  현재 날씨 + 24시간 시간대별 + 7일 주간 예보를 함께 보여줍니다. 미세먼지(PM2.5)도 함께 표시합니다.
- **지수·환율**: 코스피, 코스닥, S&P 500, 나스닥, 다우존스, 원/달러
- **주식**: 삼성전자, SK하이닉스, 테슬라, 엔비디아, 애플, 마이크로소프트, 구글(알파벳), 아마존, 메타
- **ETF**: TQQQ, SOXL
- **디지털 자산**: 비트코인(BTC-USD) — Yahoo Finance, 막히면 CoinGecko

### 갱신 방식

`.github/workflows/update-data.yml`이 30분마다(그리고 `scripts/` 변경 push 시) 실행됩니다.

1. Yahoo Finance 차트 API로 시세를 받고, 막히면 네이버 금융 실시간 API로 대체합니다.
2. `data.json`을 커밋한 뒤 Pages 재빌드를 API로 요청합니다(GITHUB_TOKEN 커밋은 워크플로를 다시 트리거하지 않기 때문).

> **참고:** 이 저장소를 만든 GitHub 앱(Pickle)에는 workflow 파일 쓰기 권한이 없어
> `.github/workflows/update-data.yml`은 저장소 소유자가 직접 추가했습니다(2026-11-28).
> 같은 내용이 `setup/update-data.yml.txt`에 백업되어 있습니다.
> 수동 실행: [Actions → Update market data → Run workflow](https://github.com/no1-cmyk/my-dashboard/actions/workflows/update-data.yml)

수동 갱신은 Actions 탭에서 **Update market data → Run workflow** 를 누르거나,
아래처럼 실행할 수 있습니다.

```bash
gh workflow run update-data.yml -R no1-cmyk/my-dashboard
```

## 오늘의 할 일 (✅)

구분(개인·업무) · 날짜(년 없이 `MM/DD`) · 항목 · 완료 체크를 한 줄로 입력합니다.
날짜는 `11/29`, `11-29`, `11.29`, `1129` 어느 쪽으로 적어도 `MM/DD`로 정리됩니다.

- 목록은 **날짜 오름차순**(같은 날짜면 개인 → 업무 → 입력 순)으로 자동 정렬됩니다.
- **완료 체크한 항목은 목록에서 숨기고** 머리말의 `완료 N건` 배지로만 셉니다.
- **날짜가 지났는데 완료하지 않은 항목은 계속 남고** 날짜 옆에 `지남` 표시가 붙습니다.
- 각 줄의 **`✎`** 를 누르면 그 자리에서 구분·날짜·항목을 고칠 수 있고(저장하면 날짜순으로 다시 정렬), **`✕`** 로 삭제합니다.
- 머리말의 `2026년 연간계획 ↗` 링크로 노션 페이지를 바로 엽니다.

저장은 두 겹입니다. 개인 데이터는 `repo` 권한 토큰이 있어야만 읽고 씁니다.

1. `localStorage`(`dash.todos.v1`)에 즉시 저장하고 바로 그립니다.
2. 페이지를 열 때 비공개 저장소 `no1-cmyk/my-dashboard-data`의 `todos.json`을 Contents API로 읽어
   항목별 `updatedAt`이 더 최신인 쪽을 남깁니다.
3. 추가·완료·수정·삭제할 때마다 `todos.json`을 커밋합니다(이때 `repo` 권한 필요).
   삭제한 항목은 `deleted: true`로 남겨 다른 기기에서 되살아나지 않게 합니다.

`todos.json` 형식:

```json
{
  "year": 2026,
  "notionPageId": "4266620b-e046-81f9-bac7-f1c1bf9c0a6d",
  "updatedAt": "2026-11-28T13:23:09Z",
  "items": [
    { "id": "t1", "kind": "업무", "date": "11/25", "text": "보고서 마감", "done": false,
      "createdAt": "2026-11-28T01:00:00.000Z", "updatedAt": "2026-11-28T01:00:00.000Z", "doneAt": null }
  ]
}
```

## 공유 메모 (📝)

PC와 스마트폰 사이에 글을 주고받는 메모 칸입니다.

- **복사**: 메모 전체를 클립보드로 복사합니다.
- **저장**: 이 브라우저(localStorage)와 비공개 저장소의 `memo.json`에 함께 저장합니다.
- **불러오기**: `memo.json`의 최신 내용을 가져옵니다.
- **동기화 설정**: GitHub Personal Access Token(**repo 권한**)을 넣으면 연결됩니다.
  토큰 하나로 할 일(`todos.json`)·게시글(`board.json`)·스크랩(`scraps.json`)·메모(`memo.json`)를 모두 다룹니다.
  토큰이 없으면 이 네 가지 개인 데이터는 화면에 표시되지 않고 안내만 나옵니다.
## 주식 배수 계산기 (🧮)

목표가·배수 계산용 표입니다. 왼쪽 칸에 값을 넣고 가운데 칸에 Z 배수를 넣으면 오른쪽 칸에 곱한 값이 바로 나옵니다. 숫자 칸 위의 점선 빈칸에는 종목명 같은 이름을 직접 적을 수 있습니다. 값이 없으면 `—`입니다.

- 입력하는 즉시 계산되고, 왼쪽 값이나 Z 배수 중 하나라도 비어 있거나 숫자가 아니면 `—`로 표시합니다.
- 값은 이 브라우저의 `localStorage`(`dash.calc.v1`)에, 이름 빈칸은 `dash.calc.labels.v1`에 저장되어 새로고침해도 남습니다. **초기화**는 숫자 값만 지우고 이름은 남깁니다.
- 이름 빈칸은 A~F 여섯 개이고, 비워 두면 `A`~`F`가 흐리게 보입니다(최대 30자).
- 결과 칸을 누르면 그 숫자를 클립보드로 복사합니다(쉽표 없는 숫자, 예: `1481.472`).
- 표시는 `ko-KR` 형식(천 단위 쉰표, 소수 넷째 자리까지)이고, 입력칸은 포커스를 벗어날 때 쉰표를 붙여 정리합니다.



## 무료 게시판 (📋)

대시보드 맨 아래 **📋 게시판**에는 글 제목만 목록으로 나옵니다. 제목을 누르면 `board.html?id=…`로 페이지가 바뀌면서 글 전체가 열리고,
**글쓰기**는 `board.html?new=1`로 바로 새 글 화면을 엽니다.

- 목록: 제목만 (날짜·본문 미리보기 없음). 최근에 쓴 글이 위로 옵니다.
- 글 화면(`?id=`): 제목 · 작성·수정 시각 · 본문(줄바꿈 그대로) + **수정** · **삭제** · **목록으로**
- 쓰기/수정(`?new=1`, `?edit=`): 제목 + 내용 + **저장** / **취소** (Ctrl·⌘+Enter 로도 저장)
- 라이트/다크 테마는 `localStorage`의 `dash.theme`를 대시보드와 함께 씁니다.

저장은 할 일과 같은 방식입니다.

1. `localStorage`(`dash.board.v1`)에 먼저 저장하고 바로 그립니다.
2. 페이지를 열 때 비공개 저장소의 `board.json`을 Contents API로 읽어
   글 id별 `updatedAt`이 더 최신인 쪽을 남깁니다(그래서 Pages 캐시를 기다리지 않아도 새 글이 바로 보입니다).
3. 글을 쓰거나 고치거나 지울 때마다 `board.json`을 커밋합니다(`repo` 권한 필요).
   토큰이 없으면 개인 글은 표시되지 않습니다.
4. 지운 글은 브라우저에 삭제 시각을 남겨(90일) 다른 기기의 옛 사본에서 되살아나지 않게 합니다.

`board.json` 형식:

```json
{
  "updatedAt": "2026-11-28T13:30:00Z",
  "posts": [
    { "id": "p1", "title": "제목", "body": "본문\n둘째 줄",
      "createdAt": "2026-11-28T13:20:00.000Z", "updatedAt": "2026-11-28T13:20:00.000Z" }
  ]
}
```

개인 데이터는 비공개 저장소 `no1-cmyk/my-dashboard-data` 하나에 모아 PC와 스마트폰이 같은 내용을 씁니다.

1. [토큰 발급](https://github.com/settings/tokens/new?scopes=repo&description=my-dashboard-private)에서 **repo**를 체크해 토큰을 만듭니다.
2. 대시보드의 **동기화 설정**에 토큰을 붙여넣고 저장하면, 토큰과 비공개 저장소 접근 권한을 확인한 뒤
   할 일·게시글·스크랩·메모를 한 번에 불러옵니다.
3. 다른 기기에서 같은 토큰으로 한 번만 연결하면 같은 내용을 불러옵니다.

`memo.json` 형식은 아래와 같고, 마지막으로 바뀐 쪽(`updatedAt`)이 이깁니다.

```json
{
  "memo": "…",
  "updatedAt": 0
}
```

- 페이지를 열면 `memo.json`을 한 번 읽어 최신 내용을 반영하고, 메모를 저장할 때마다 갱신합니다.
- 토큰이 없으면 개인 데이터는 표시되지 않고 `동기화 설정에서 GitHub 토큰(repo 권한)을 입력해 주세요` 안내만 나옵니다.
- 토큰은 그 브라우저의 `localStorage`(`dash.sync.v1`)에만 저장되고 저장소에는 남지 않습니다.
  공용 PC라면 쓰지 않거나, 쓰고 나서 **연결 해제**로 지우세요.

## 로컬에서 보기

```bash
python3 scripts/fetch_data.py        # data.json 새로 만들기
python3 -m http.server 8000          # http://localhost:8000
```

`index.html`을 파일로 바로 열면 브라우저 보안 정책 때문에 `data.json`을 읽지 못하므로
간단한 로컬 서버로 여는 것을 권합니다.
