# NCDL Plot 사용 설명서 (v0.1 nightly)

파일을 넣으면 Origin 스타일의 논문 그림이 바로 나오는 프로그램입니다. 같은 설정이면 언제나 같은 그림이 나오고,
크기는 mm·pt 실제 단위라 PPT에 100%로 넣으면 설정한 글씨 크기가 그대로입니다.

## 1. 설치 / 실행

**A. Windows 실행 파일 (파이썬 필요 없음)**
1. GitHub `jungyeopoh/ncdl-plot` → **Actions** 탭 → 가장 최근 "Windows build" → 아래 **Artifacts**의
   `NCDLPlot-windows-nightly`를 내려받습니다.
2. 압축을 풀고 `NCDLPlot.exe`를 실행합니다. (처음 실행 시 Windows가 경고하면 "추가 정보 → 실행")

**B. 파이썬이 있는 PC (Anaconda 포함)**
1. GitHub에서 저장소를 내려받습니다(Code → Download ZIP, 또는 `git clone`).
2. 폴더 안의 `run_ncdlplot.bat`를 더블클릭합니다. 처음에만 설치가 몇 분 걸립니다.

## 2. 30초 사용법
1. 왼쪽 **Presets**에서 그림 종류를 고릅니다(Transfer (log), Output family, Memristor I-V …). 모르겠으면 "(automatic)".
2. 데이터 파일(CSV/TXT/XLS/XLSX)을 창에 끌어다 놓습니다. 바로 그려집니다.
   엑셀에서 셀을 복사(Ctrl+C)한 뒤 창에서 **Ctrl+V** 해도 됩니다(제목 줄 + 숫자 열).
3. 틀린 부분만 고칩니다.
   - **Data columns**: 열마다 물리량(직접 입력 가능)과 역할(X / Y / Y (right) / Series by / Y error (±) / —). "X ↔ Y"로 맞바꾸기.
     Std·error 열은 자동으로 "Y error (±)"가 되어 바로 앞 Y에 오차 막대를 그립니다(— 로 바꾸면 사라짐).
   - **Axes**: X | Y | Y right 한 표에서 제목, log, 범위, 주 눈금 간격, 보조 눈금 수, 소수 자릿수, 뒤집기, 색, |값|. 비우면 자동.
   - **Plots**: 칼럼마다 표시, 종류(Line / Scatter / Line+Sym / Bar / CDF / Histogram), 색, 심볼, 채움, 크기, 선 종류,
     두께, **Fit**. 이름을 더블클릭하면 범례 글씨 수정.
   - 범례 위치 **curves**: 범례 상자 대신 곡선마다 옆에 이름을 씁니다(빈 자리를 찾아서). **stack curves**: 곡선을 위로 쌓기.
   - **Figure**: 프레임 크기(mm), 기준 글씨(pt), 프레임 선 두께·색, 눈금 길이·방향. "Page fixed"로 바꾸면 캔버스 크기와 프레임 위치를 직접 지정.
4. **Save (Ctrl+S)**: 같은 이름으로 SVG·PDF·PNG(600 dpi)·JSON(설정)을 저장합니다. **Copy (Ctrl+C)**: 클립보드로 복사.

## 3. 글씨 표기
`V_{DS} (V)` → V<sub>DS</sub> (V), `10^{-3}` → 10<sup>−3</sup>, `\mu` → µ, `\tau` → τ, `\Delta` → Δ.
Axes 표 위의 **x₂ / x² / αβ** 버튼이 지금 쓰던 칸에 넣어 줍니다. "Shown as" 줄에 실제 모양이 보입니다.

## 4. 수식 칼럼
Data columns의 **ƒ(x) Formula columns…**: 한 줄에 하나씩 `이름 = 식`.
예: `gm = grad(Id, Vg)`, `Id_uA = Id*1e6`, `R = Vd/Id`, `logI = log10(abs(Id))`. 식은 그림 설정(JSON)에 저장되어 다시 열어도 계산됩니다.

## 5. 프리셋
지금 그림을 **Save current as…**로 저장하면 축 설정, 계열별 색·심볼, 크기, 프레임이 그대로 프리셋이 됩니다.
**Update selected**로 덮어쓰기. 내 프리셋은 `%USERPROFILE%\.ncdlplot\presets` (**Open preset folder**).
프리셋은 열 이름이 아니라 **뜻**(게이트 전압, 드레인 전류, 게이트 전류 …)으로 열을 고르므로, 장비가 달라도 같은 프리셋이 맞습니다.
쓸 수 없는 프리셋 파일은 목록 아래에 주황색으로 이유와 함께 표시됩니다.
그림과 원시 데이터를 Claude(Claude Code)에게 주고 프리셋을 만들어 달라고 할 때의 요청 양식: `docs/PRESET_REQUEST_ko.md`.

## 5-4. 새 파일 형식 가르치기 (코드 없이 / 코드로)
**File → Open my folder**를 누르면 내 폴더(`%USERPROFILE%\.ncdlplot`)가 열립니다. 프로그램을 업데이트해도 이 폴더는 그대로입니다.
- `formats\` : 코드 없이 새 CSV/엑셀 모양을 알려 주는 `.json` 파일 (어떤 파일인지 + 열마다 무엇인지). 예시: 프로그램 폴더의 `examples_formats`.
- `importers\` : 읽는 데 계산이 필요한 파일은 파이썬 `.py` 파일 하나로 (예시: `examples_importers`). 믿을 수 있는 사람의 파일만 쓰세요.
- `presets\` : 그림 프리셋.
자세한 방법(영문, 다른 사람의 Claude에게 그대로 보여 줘도 됨): `docs/EXTENDING.md`, 구조: `docs/ARCHITECTURE.md`.

## 5-1. 그림 종류별 메모
- **막대 (Bar)**: 첫 열이 글자(샘플 이름, 방법, 데이터셋)이고 나머지가 숫자면 자동으로 막대그래프. Y 열이 여러 개면 나란히.
  이름이 길면 두 줄로 나누거나 비스듬히 씁니다.
- **피팅 (Fit)**: Plots 표의 Fit 칸에서 Linear / Exp(감쇠) / 2-Exp(PPF) / Satur.(LTP류) / Power. 점선으로 그려지고,
  τ 등 값은 그림 안 상자와 Checks 탭에 R²와 함께 나옵니다. 프리셋 "PPF (double-exp fit)"은 고르기만 하면 바로 피팅.
- **CDF / Histogram**: 사이클별 V<sub>SET</sub>/V<sub>RESET</sub>, HRS/LRS 산포. 종류를 CDF로 바꾸면 X가 그 값,
  Y가 누적 확률(0–100 %)이 됩니다.
- **혼동 행렬 (heatmap)**: 첫 열의 이름과 제목 줄의 이름이 같은 표(예: `True \ Predicted, 0, 1, … 9`)는 자동으로
  색 칸 + 숫자 + 색 막대. Plots 아래 "cells:"에서 개수 / 행별 % / 전체 %를 고릅니다. 열 역할을 바꾸면 보통 그래프로 돌아갑니다.
- **라만/PL 여러 개**: Intensity (a.u.) 열이 여러 개면 자동으로 위로 쌓고, 이름을 곡선 옆에 씁니다(Y 숫자 없음).
- **전달 곡선 숫자**: X가 게이트 전압, Y가 전류면 Checks 탭에 on/off 비와 가장 가파른 SS(mV/dec, 그때의 V<sub>G</sub>)를 보여 줍니다.
- 단위: 파일 제목에 이미 ms, µA, kΩ처럼 접두어가 있으면 그대로 씁니다. A, V, s처럼 기본 단위면 µA, mV 등으로 자동 환산.

## 5-2. 여러 파일 한꺼번에 (Batch)
지금 창의 설정(프레임, 글씨, 축, 계열 모양)으로 여러 파일을 같은 모양으로 저장: **File → Batch export (Ctrl+B)** →
파일 여러 개 선택 → 저장 폴더 선택. 열은 물리량으로 맞추므로 열 이름이 달라도 됩니다. 읽지 못한 파일은 Checks에 표시.
명령줄: `ncdlplot batch data\*.xls --preset "Transfer (log)" -o figs`

## 5-3. 그림 하나 = 파일 하나 (.ncdl)
**File → Save as one file (.ncdl)** (Ctrl+Alt+S): 그림 설정, 불러온 데이터 전체(보이는 범위 밖, 안 그린 곡선 포함),
원본 측정 파일(20 MB 이하), 미리보기를 파일 하나에 담습니다. 창에 끌어다 놓으면 그대로 다시 편집. 한 번 이렇게 열거나 저장하면
그 뒤 Ctrl+S도 그 파일 하나에만 저장합니다. 그림 파일(PNG/SVG/PDF)이 필요하면 Export.
저장한 **PNG 안에도 같은 정보가 들어 있어서**, 그 PNG를 창에 끌어다 놓으면 편집 상태로 열립니다(PPT에 '삽입 → 그림'으로 넣은 PNG도 PPT 파일 안에 그대로 남음).

## 6. 다시 고치기
저장한 `.json`을 창에 끌어다 놓거나 File → Open figure. 같은 데이터, 같은 모양으로 열립니다. Ctrl+Z / Ctrl+Y로 되돌리기.

## 7. PPT에서 크기 확인 (100%)
1. PPT → 삽입 → 그림 → 저장한 **SVG** 또는 **PNG**를 넣습니다.
2. 그림 오른쪽 클릭 → **크기 및 위치** → 배율이 **100%**인지 확인합니다. 100%면 프레임과 글씨가 설정값 그대로입니다.
3. Copy(Ctrl+C) 후 PPT에 붙였을 때 크기가 다르면 알려 주세요(붙여넣기 방식은 확인 중). 그동안은 2번 방법을 쓰세요.

## 8. 자주 생기는 일
- 열을 잘못 인식: Data columns에서 역할/물리량만 바꾸면 됩니다.
- 범례가 데이터를 가림: Checks 탭에 경고가 뜹니다. Plots 아래 범례 위치를 바꾸세요.
- 글꼴: Windows는 Arial Bold. Arial이 없으면 같은 폭의 Liberation Sans Bold를 쓰고 Checks에 알립니다.
