# Hunger overlay (개인용)

HUNGER 화면의 퀘스트 글자를 읽어(OCR) 지금 단계와 메모, 지도 위 위치를 게임 위에 작은 창으로 보여 줘요.
게임 프로세스와 메모리는 건드리지 않고 화면 캡처만 써요. 내 실시간 위치는 추적하지 않아요.

## 설치 (게임을 하는 윈도우 PC)

1. Python 3.12를 설치해요.
2. 이 폴더에서 `python -m venv .venv` 다음 `.venv\Scripts\pip install -r requirements.txt`
3. 처음 실행할 때 한글 인식 모델(약 10~20MB)을 한 번 내려받아요.

게임은 창 모드나 테두리 없는 창 모드로 두세요. 독점 전체 화면에서는 창이 안 보여요.

## 쓰는 순서

| 명령 | 하는 일 |
| --- | --- |
| `python -m hunger_overlay calibrate` | 화면에서 퀘스트 글자가 나오는 영역을 끌어서 정하고, 오른쪽 클릭으로 안내 창 자리를 정해요. Enter로 저장 |
| `python -m hunger_overlay read` | 지금 그 영역에서 읽힌 글자와 찾은 퀘스트를 보여 줘요(점검용) |
| `python -m hunger_overlay learn` | 영역에 보이는 퀘스트를 줄 간격으로 나눠서(첫 줄 = 이름, 아래 줄 = 단계) 아직 없는 것만 모두 `data/quests.json`에 추가해요 |
| `python -m hunger_overlay mark "<퀘스트 이름>" <단계 번호> <지도 이름>` | `data/maps/<지도 이름>.png`를 띄우고 클릭한 곳을 그 단계의 위치로 저장해요 |
| `python -m hunger_overlay run` | 2초마다 읽어서 고정한 퀘스트와 남은 단계를 모두 안내 창에 띄워요. 단계 앞 번호는 지도 위 번호와 같고, 자리가 모자라면 이름 옆 `+숫자`가 숨긴 단계 수예요. 작업 표시줄 아이콘에서 숨기기/끝내기 |

- 지도 그림은 게임 지도 화면을 직접 캡처해 `data/maps/`에 넣어요. 메모는 `data/quests.json`의 `note`에 적어요.
- 안내 창이 읽는 영역과 겹치면 자기 글자를 읽으니 겹치지 않게 두세요.
- 설정은 `config.json`(영역, 창 자리, `interval_ms`, `language`)이에요. `language`를 `en`으로 바꾸면 영어 모델을 써요.

## 점검

`python -m unittest discover -s tests`
