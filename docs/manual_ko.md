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
2. 데이터 파일(CSV/TXT/XLSX)을 창에 끌어다 놓습니다. 바로 그려집니다.
3. 틀린 부분만 고칩니다.
   - **Data columns**: 열마다 물리량(직접 입력 가능)과 역할(X / Y / Y (right) / Series by / —). "X ↔ Y"로 맞바꾸기.
   - **Axes**: X | Y | Y right 한 표에서 제목, log, 범위, 주 눈금 간격, 보조 눈금 수, 소수 자릿수, 뒤집기, 색, |값|. 비우면 자동.
   - **Plots**: 칼럼마다 표시, Line / Scatter / Line + Symbol, 색, 심볼, 채움, 크기, 선 종류, 두께. 이름을 더블클릭하면 범례 글씨 수정.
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
