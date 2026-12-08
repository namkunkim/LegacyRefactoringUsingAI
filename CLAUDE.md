# CLAUDE.md — bakerydemo 최신화(현대화) 작업

Wagtail 데모 사이트(bakerydemo)의 개발환경과 코드를 목표 판으로 올린다. 브랜치: `feature/modernize`. 기준 커밋 `e6ce35a`(레거시 원본).

## 목표 판

| 구성 | 지금 | 목표 | 비고 |
|---|---|---|---|
| Python | 3.10 (`runtime.txt`: 3.10.2) | **3.12** | Wagtail 8.1은 3.11+, 3.12는 Wagtail 5.2+ 필요 |
| Django | 4.0.10 | **6** | Wagtail 5.0부터 Django 4.0 미지원 |
| Wagtail | 2.16.3 | **8.1** | |
| 화면 JS | jQuery 1.12.4 · bootstrap.js 3.3.7 · html5shiv · respond | 지원 중인 판 또는 순수 JS | 모바일 메뉴(☰) 접기가 jQuery/bootstrap.js에 의존 |
| 아이콘 | FontAwesome 글꼴 (`wagtailfontawesome`) | 그림(SVG) 방식 | 글꼴 글자로 그리는 방식 탈피 |

## 왜 하는가
알려진 취약점 100건+(절반이 Pillow). 의존성이 서로 묶여 있다 — Wagtail 2.16이 Pillow<10으로 묶고, Pillow 9.5에는 Python 3.12용 설치 파일이 없다. **하나씩 따로 올릴 수 없으니 목표 판으로 한 번에 올린다.** 테스트가 0개라 깨져도 모르므로 테스트가 먼저다.

## 작업 순서 (반드시 이 순서)

1. **기능 고정** — 판을 올리기 *전에* 기존 `.venv`(구판)에서 기능 중심 테스트를 만들고 통과시킨다. 기대값은 **지금 사이트가 실제로 내는 결과**(코드가 맞아야 하는 값이 아니라 관찰값)다. 유저 화면과 API(`bakerydemo/api.py`, `/api/v2/` 계열) 둘 다 커버한다. 응답 본문, 페이지 수·이미지 수도 기록한다.
   - 테스트 데이터는 `python manage.py load_initial_data`가 채우는 데이터를 기준으로 한다(테스트 DB는 매번 새로 만들어지므로 테스트 안에서 이 명령으로 채운다).
   - **테스트는 구판·신판 양쪽에서 그대로 돌아야 한다.** Django 테스트 클라이언트와 HTTP 응답, `django.apps.apps.get_model()`만 쓴다. `wagtail.*`·앱 내부 모듈을 import하지 않는다(`wagtail.core` 등은 신판에서 사라져 테스트 자체가 깨진다).
   - **판이 바뀌면 원래 달라지는 값은 처음부터 비교에서 뺀다**(정규화하거나 무시): 이미지 rendition 파일명의 해시, CSRF 토큰, 날짜·시간 형식, API `meta`에 새로 생기는 필드, `/admin/` 화면 HTML. 비교 대상은 사용자가 보는 내용(제목·본문 텍스트·링크·목록 순서·이미지 개수)과 API 응답의 필드 값이다.
2. **돌아갈 기준점 남기기** — 테스트를 커밋한 뒤, DB(저장소 루트의 `bakerydemodb`, sqlite)를 `baseline/bakerydemodb`로 복사해 커밋한다(`bakerydemodb`는 `.gitignore` 대상이라 원본 이름으로는 커밋되지 않는다). 업로드 이미지(`bakerydemo/media/`)도 같은 커밋에 포함한다.
3. **목표 판으로 한 번에 올린다** — 새 가상환경(`.venv` 재사용 금지, `.venv-new`로 새로 만든다)에 목표 판을 설치하고, 테스트가 모두 통과할 때까지 **코드만** 고친다. **테스트와 기대값은 고치지 않는다.**
   - 막히면 기준점으로 돌아와 Wagtail LTS를 차례로 거쳐 나눠 올린다: 2.16 → 4.1 → 5.2 → 6.3 → 7.0 → 8.1. 단계마다 테스트를 통과시킨 뒤 다음 단계로 간다.

## 완료 조건 (모두 참이어야 끝)

| 조건 | 확인 |
|---|---|
| Wagtail 8.1 · Django 6 · Python 3.12로 돈다 | `pip list` / `python --version` |
| 유저가 쓰는 기능이 그대로다 | 기능 테스트 전부 통과 + 화면이 원본과 같다(주요 페이지 — 홈·빵 목록/상세·지점·블로그·검색 — 를 구판/신판에서 데스크톱·모바일 폭으로 띄워 눈으로 비교. 아이콘이 글꼴→SVG로 바뀌는 것은 같은 모양·위치면 같다고 본다) |
| 외부 연동 API 응답이 그대로다 | 같은 테스트 |
| DB 데이터가 그대로다 | `baseline/bakerydemodb`를 복사해 신판에서 `migrate`한 뒤, 게시된 페이지 수·이미지 수·문서 수, 앱별 모델 행 수, 페이지 제목·slug·url_path가 원본과 같다(스키마 변경은 허용) |
| 남은 취약점 | `pip-audit` 결과를 보고한다. 0건이 아니면 각 건의 이유(수정판 없음 등)를 적는다 |
| 기준점과 올린 결과가 커밋되어 있다 | `git log` · `git status`(clean) |

## 규칙

- 테스트·기대값 수정 금지. 기대값이 틀려 보이거나, 위 "비교에서 뺀다" 목록에 없는 판 차이로 통과가 불가능하면 멈추고 사용자에게 묻는다. Wagtail 내부 동작을 흉내 내는 코드로 테스트를 억지로 맞추지 않는다.
- 동작 변경이 필요한 경우(예: 제거된 API) 기능을 바꾸지 말고 같은 결과를 내는 대체 코드를 쓴다.
- 단계마다 커밋한다: ① 테스트 ② 기준점(DB 복사) ③ 업그레이드. 한 커밋에 섞지 않는다.
- 의존성 파일(`requirements/base.txt`, `requirements/production.txt`, `requirements.txt`, `Dockerfile`, `runtime.txt`, `.travis.yml`, `docker-compose.yml`의 Python/패키지 판)도 함께 목표 판으로 맞춘다. 낡은 핀(`elasticsearch==5.5.3`, `boto3==1.9`, `whitenoise<5.1` 등)은 목표 판과 충돌하면 올린다. `requirements/production.txt`는 판만 맞추고 `pip install --dry-run -r requirements/production.txt`로 해석되는지까지만 확인한다(운영 서비스 연동 테스트는 범위 밖). `.travis.yml`은 지우지 않고 Python 판만 맞춘다.
- 정적 파일 교체 시 `bakerydemo/static/js/`의 구 JS를 지우고 템플릿(`bakerydemo/templates/`)의 `<script>`/IE 조건부 주석도 함께 정리한다.
- 불필요한 리팩터링·기능 추가 금지. 범위는 "판 올리기 + 그에 필요한 코드 수정"까지.

## 명령 (Windows / PowerShell)

```powershell
py -3.12 -m venv .venv-new
.\.venv-new\Scripts\Activate.ps1
pip install -r requirements/base.txt
python manage.py migrate
python manage.py test
python manage.py runserver
```

## 최종 보고에 포함할 것
설치된 판 목록, 테스트 결과(통과/전체), 바꾼 파일 요약, 남은 취약점 여부(`pip-audit`), 기준점 커밋 해시.
