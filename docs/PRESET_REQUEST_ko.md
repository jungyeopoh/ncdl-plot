# NCDL Plot 프리셋 요청 가이드

원하는 그림과 원시 데이터를 Claude(Claude Code)에게 주고 NCDL Plot 프리셋을 만들어 달라고 할 때 쓰는 안내서입니다.
앞부분은 요청하는 사람, 마지막 절은 요청을 받는 Claude가 읽습니다. 이 파일을 Claude에게 그대로 보여 주면 됩니다.

**프리셋이 하는 일.** 프리셋은 "이런 종류의 데이터는 이런 모양으로 그린다"는 약속입니다. 열 이름이 아니라 **뜻**(게이트 전압,
드레인 전류 …)으로 열을 고르므로, 한 번 만들면 같은 종류의 다른 측정 파일에도 그대로 맞습니다.
프리셋에는 축 설정, 곡선별 색·심볼·선, 범례, 프레임과 글씨 크기, 피팅·CDF 같은 표시 방식이 들어갑니다.

## 1. 준비물

| 준비물 | 꼭 필요? | 설명 |
|---|---|---|
| 원하는 그림 | 필수 | PNG, 스크린샷, PPT 슬라이드, 논문 PDF의 해당 페이지. 따라 하고 싶은 그림이 여러 개면 모두 |
| 원시 데이터 파일 | 필수 | 장비에서 나온 파일을 **가공하지 않은 그대로** (Keithley .xls, CSV, TXT, XLSX). 형식이 다른 파일이 섞여 있으면 종류마다 하나씩 |
| 같은 종류의 두 번째 파일 | 권장 | 다른 소자·다른 날 측정한 파일. 프리셋이 다른 파일에도 맞는지 확인하는 데 씁니다 |
| 크기 정보 | 있으면 좋음 | 프레임(축으로 둘러싸인 상자) 가로×세로 mm, 기준 글씨 pt. 모르면 비워 두세요. Claude가 그림에서 재서 채웁니다 |

**데이터 보안.** 미발표 데이터는 GitHub나 공개된 곳에 올리지 마세요. 내 PC에서 실행한 Claude Code에 파일 경로로만 주면 됩니다.
저장소 안에 두어야 할 때는 `samples/private/`에 넣으세요. 이 폴더는 git에 올라가지 않습니다.

## 2. 요청하는 방법

1. ncdl-plot 저장소를 내려받은 폴더에서 Claude Code를 엽니다. 그러면 Claude가 프로그램 구조와 규칙 문서를 바로 읽을 수 있습니다.
2. 첫 줄에 이렇게 씁니다: **"docs/PRESET_REQUEST_ko.md 대로 프리셋을 만들어 줘."**
3. 그 아래에 3절의 양식을 복사해 채우고, 그림과 데이터 파일 경로를 적습니다(또는 파일을 첨부합니다).
4. 모르는 칸은 비워 두세요. Claude가 그림을 보고 채우고, 짐작한 값은 짐작이라고 표시해서 알려 줍니다.

## 3. 요청 양식 (복사해서 채우기)

```markdown
## 프리셋 요청

### 기본
- 프리셋 이름: (목록에 보일 이름, 예: Transfer - MoS2 FET (log))
- 한 줄 설명: (예: I_D와 |I_G|를 V_G에 대해 log 축으로, I_G는 점선)
- 그림 종류: (transfer / output / memristor I-V / retention / endurance / LTP-LTD / PPF / pulse / CDF / 히스토그램 / 막대 / 라만·PL / 기타: ___)

### 파일
- 원하는 그림: (경로, 여러 개면 모두. 그림이 여러 패널이면 "Fig. 2b"처럼 어느 것인지)
- 따라 할 범위: (전부 / 크기·글씨만 / 색·심볼만 / 기타: ___)
- 원시 데이터: (경로)
- 측정 장비 / 프로그램: (예: Keithley 4200 Clarius .xls, 프로브 스테이션 CSV)
- 확인용 두 번째 파일: (경로, 없으면 "없음")

### 축
- X: (어느 열 또는 무엇, 예: 게이트 전압) / 제목: (예: V_{G} (V)) / scale: (linear / log / 기타) / 범위·간격: (자동 / 고정: -20 ~ 20, 간격 10)
- Y (왼쪽): (예: 드레인 전류, 게이트 전류) / 제목: (예: I_{D}, I_{G} (A)) / scale: (log) / |값|: (예 / 아니오) / 범위·간격: (자동 / 고정: ___)
- Y (오른쪽): (없음 / 있으면 무엇)
- 눈금: (안쪽 / 바깥쪽 / 양쪽) / 위·오른쪽에도 틱: (예 / 아니오) / 격자선: (없음 / 있음)

### 곡선
- 곡선을 나누는 기준: (run별 / cycle별 / V_G step별 / 파일의 열마다)
- 모양: (선 / 점 / 선+점) / 심볼: (예: ○ 속 빈 원, □) / 선: (실선, 게이트 전류는 점선 등)
- 색: (Origin 기본 / 그라데이션 / 회색 + 마지막만 빨강 / 한 가지 색 / 직접 지정: #000000, #FF0000 …)
- 피팅·통계: (없음 / 직선 / 지수 감쇠 / 이중 지수(PPF) / 포화(LTP) / Power / Gauss / CDF / 히스토그램)

### 범례
- 위치: (자동 / 왼쪽 위 / 오른쪽 아래 / 곡선 옆에 이름 / 범례 없음)
- 테두리: (없음 / 있음) / 배경: (투명 / 흰색)
- 항목 이름: (예: "Run 1" 대신 "Forward", "Run 2" 대신 "Reverse")

### 크기와 글씨
- 프레임 가로 × 세로: (예: 70 × 56 mm, 모르면 비움)
- 전체 그림(캔버스) 크기를 고정해야 하나: (아니오 / 예: 111.5 × 83.4 mm)
- 기준 글씨: (예: 11 pt, Arial Bold) / 프레임 선 두께: (예: 1.5 pt)

### 고정할 것과 파일마다 달라도 되는 것
- 꼭 고정: (예: 크기, 글씨, 색, Y는 항상 log)
- 파일마다 자동: (예: 축 범위, 곡선 개수)

### 기타
- 프로그램이 못 하는 게 있을 때: (가장 가깝게 만들고 차이를 알려 줘 / 먼저 물어봐 줘)
- 그 밖의 요청: ___
```

## 4. 받은 뒤 확인하기

1. Claude가 프리셋 파일을 내 폴더 `%USERPROFILE%\.ncdlplot\presets\`에 넣어 줍니다(프로그램의 **Open preset folder**로 열리는 곳).
   프리셋 파일(.json)만 받았다면 그 폴더에 직접 복사하세요.
2. NCDL Plot을 열면 왼쪽 **Presets** 목록에 새 이름이 보입니다. 목록 아래에 주황색 글씨가 뜨면 파일에 문제가 있다는 뜻이고, 이유가 함께 나옵니다.
3. 프리셋을 고르고 데이터 파일을 창에 끌어다 놓습니다. 두 번째 파일로도 확인해 보세요.
4. 고칠 점은 짧게 구체적으로 알려 주면 빠릅니다.
   - 좋은 예: "X축 제목이 숫자에서 너무 멀어. 2 mm 줄여 줘", "Run 2도 Run 1처럼 속 빈 원으로"
   - 창에서 직접 고친 뒤 **Update selected**를 누르면 그 상태로 프리셋이 덮어써집니다. 작은 수정은 이쪽이 더 빠릅니다.
5. 다 같이 쓸 프리셋이면 .json 파일을 관리자(교수님)에게 보내 주세요. 다음 버전에 기본 프리셋으로 넣습니다.

**프리셋에 들어가지 않는 것.** 글상자·화살표 같은 주석, 수식 칼럼, 특정 파일 하나에만 맞춘 값은 프리셋에 넣지 않습니다.
이런 것까지 그대로 남기려면 그림 파일(**File → Save as one file (.ncdl)**)로 저장하세요.

## 5. 채운 예

```markdown
## 프리셋 요청

### 기본
- 프리셋 이름: Transfer - MoS2 FET (log)
- 한 줄 설명: I_D와 |I_G|를 V_G에 대해 log 축으로. I_G는 같은 색 점선
- 그림 종류: transfer

### 파일
- 원하는 그림: samples/private/fig2b.png (논문 Fig. 2b)
- 따라 할 범위: 전부
- 원시 데이터: samples/private/MoS2_D3_transfer.xls
- 측정 장비 / 프로그램: Keithley 4200 Clarius .xls (Run 2개)
- 확인용 두 번째 파일: samples/private/MoS2_D5_transfer.xls

### 축
- X: 게이트 전압 / 제목: V_{G} (V) / scale: linear / 범위·간격: 자동
- Y (왼쪽): 드레인 전류, 게이트 전류 / 제목: I_{D}, I_{G} (A) / scale: log / |값|: 예 / 범위·간격: 1e-13 ~ 1e-4
- Y (오른쪽): 없음
- 눈금: 안쪽 / 위·오른쪽에도 틱: 아니오 / 격자선: 없음

### 곡선
- 곡선을 나누는 기준: run별
- 모양: 선+점 / 심볼: 속 빈 원(Run 1), 속 빈 사각(Run 2) / 선: I_D 실선, I_G 점선(심볼 없음)
- 색: Run 1 검정, Run 2 빨강
- 피팅·통계: 없음

### 범례
- 위치: 왼쪽 위 / 테두리: 없음 / 배경: 투명
- 항목 이름: 그대로

### 크기와 글씨
- 프레임 가로 × 세로: 모름 (그림에서 재 줘)
- 전체 그림(캔버스) 크기를 고정해야 하나: 아니오
- 기준 글씨: 11 pt

### 고정할 것과 파일마다 달라도 되는 것
- 꼭 고정: 크기, 글씨, 색, Y log와 범위
- 파일마다 자동: X 범위, run 개수

### 기타
- 프로그램이 못 하는 게 있을 때: 가장 가깝게 만들고 차이를 알려 줘
```

---

## 6. 요청을 받은 Claude에게 (작업 순서)

You are making an NCDL Plot figure preset from a target figure and raw data. Talk to the requester in Korean.

1. **Read first**: `docs/EXTENDING.md` section 1 (preset format; sections 2-3 if the file is not read correctly),
   `ncdlplot/core/preset.py` (allowed keys: `SERIES_STYLE_KEYS`, `RULE_WHEN_KEYS`), `ncdlplot/gui/session.py`
   (`AXIS_KEYS`, `LEGEND_KEYS`), `ncdlplot/core/spec.py` (`Size`, `FrameStyle`; `margins_mm` = left, right,
   bottom, top), and two built-in presets in `ncdlplot/presets/` as models.
2. **Check the data is read with the right meanings**: `pip install -e .` (once), then `ncdlplot inspect <file>`
   (quantity, unit, role per column) and, for terminals,
   `python -c "from ncdlplot.io.importers import read_dataset as r; d = r('<file>'); print([(c.name, c.quantity, c.terminal) for c in d.columns], d.validate())"`.
   Every column needs the right quantity, unit and terminal. If not, write a format file
   (`~/.ncdlplot/formats/<name>.json`, no code) before the preset; an importer (`.py`) only if the file needs logic.
3. **Measure the target figure**: frame W × H (mm), base font (pt), frame line width, tick direction and lengths,
   axis titles (NCDL markup: `V_{G} (V)`, `\mu`), scales, fixed or automatic ranges, curve grouping, colours (hex),
   markers, line styles, legend place and frame. Mark every value you estimated.
4. **Write the preset** by meaning (`x` / `y` / `y2` = `{"quantity", "terminal"}`), not by column names. Put
   repeated looks in `styles` rules (`when` -> `set`), per-curve order in `series_styles`, the rest in `axis`,
   `legend`, `frame`, `size`. Keep ranges automatic unless the requester says they are fixed.
5. **Render and compare**: `ncdlplot batch <data> --preset <preset.json> -o <out> --formats png`, then
   `python tools/compare.py <out>/compare.png <target.png> <rendered.png>` (montage + difference score).
   Fix and repeat until the remaining differences are ones the program cannot make. Render the second file too.
6. **Install and hand over**: copy the preset to `~/.ncdlplot/presets/` (on Windows `%USERPROFILE%\.ncdlplot\presets\`),
   show the requester the rendered PNGs next to the target, and list in Korean: values you estimated, differences
   left, and anything the program cannot do (as a request for the program, not a workaround).
7. **Rules**: never commit the requester's data or figures (keep them in `samples/private/` or outside the repo);
   do not change the program's default style values (`core/theme.py`) to make one preset fit; a missing drawing
   feature goes to the maintainer (`docs/EXTENDING.md` section 4), not into the preset.
