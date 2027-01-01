# 사용 안내서 / User guide
버전: **v0.1.0 Preview**

## 1. 이것은 무엇인가요?
저장장치와 컴퓨터의 현재 **조회 가능한 상태만** 보는 작은 프로그램입니다. Mac과 Windows에서 화면은 같습니다. CPU·메모리, 용량, 연결된 볼륨, 지원되는 장치 온도, 선택한 복사 상태 파일을 확인합니다. 장치 이름·일련번호·사용자 이름·개별 경로를 표시하거나 전송하지 않습니다.

- 읽기 전용: 디스크 복사, 삭제, 수리, 포맷, 권한 변경, 드라이버 설치를 수행하지 않습니다.
- 인터넷 전송·계정·결제 없음. 브라우저는 이 컴퓨터의 `127.0.0.1`에만 접속합니다. 다른 컴퓨터/휴대폰에서 직접 열지는 않습니다.
- 디스크가 느리면 화면에 이전 값을 표시하고 갱신 지연이라고 표시합니다. 이를 하드 고장 판정이나 복사 중단으로 단정하지 않습니다.

## 2. Mac에서 실행하기
1. Python 3.10 이상이 설치되어 있는지 터미널에서 `python3 --version`으로 확인합니다. 프로그램은 Python을 자동 설치하지 않습니다.
2. 이 폴더의 `Start-Mac.command`를 엽니다. macOS가 서명되지 않은 파일 실행을 막으면 보안 설정을 해제하지 마세요. 아래의 터미널 방식으로 같은 폴더에서 실행합니다.
3. 터미널 대안: `python3 -B dashboard.py --open`
4. 기본 브라우저가 열리지 않으면 `http://127.0.0.1:8765/`를 직접 엽니다.
5. 종료는 실행한 터미널에서 Ctrl+C.

## 3. Windows에서 실행하기 (Preview, 실제 기기 미검증)
1. Python 3.10 이상을 사용합니다. `py -3 --version` 또는 `python --version`으로 확인합니다.
2. `Start-Windows.cmd`를 엽니다. 일반 사용자 계정으로 실행하세요. 관리자 권한, 보안정책 해제, 별도 스크립트 우회가 필요하지 않습니다.
3. 명령 프롬프트 대안: `py -3 -B dashboard.py --open`. Python Launcher가 없으면 `python -B dashboard.py --open`.
4. 화면 주소·종료는 Mac과 동일합니다. Windows에서도 열린 때 한 번과 사용자가 누른 새로고침만 조회합니다. 기본 캐시 기준은 최소 30초이며, 자동으로 주기적 장치 조회를 하지 않습니다.
5. Windows에서 읽기 권한이나 storage 제공자가 해당 정보에 접근할 수 없으면 “측정 불가” 표시가 나올 수 있습니다. 관리자 권한을 켜도 된다는 의미가 아닙니다.

## 4. 화면을 어떻게 읽나요?
- **CPU:** 논리 코어와 OS가 보고한 사용률. 순간 샘플/근사치이므로 다른 모니터와 수치가 다를 수 있습니다.
- **메모리:** 전체·사용/여유 용량. OS가 제공하는 방식에 따라 차이가 있습니다.
- **볼륨 연결/용량:** 현재 OS가 보고한 로컬 볼륨 목록. 번호는 조회 순서에 따른 임시 표시이며 장치 고유 ID가 아닙니다. 연결이 끊긴 장치는 다음 정상 목록에서 빠집니다. Mac 추가 볼륨이 반드시 외장 저장장치라는 뜻은 아니고 Windows 고정 볼륨은 가상/공유 저장장치일 수 있습니다.
- **용량 표시:** 85% 미만 초록, 85% 이상 주황, 95% 이상 빨강. 용량 경고이지 물리적인 고장 진단이 아닙니다.
- **Mac 온도:** OS의 열 압박 단계는 온도가 아예 아닙니다. 이 후보는 CPU/SSD/HDD의 센서 온도를 추정하지 않아 “측정 불가”로 표시합니다.
- **Windows 온도:** Get-StorageReliabilityCounter에서 양의 섭씨 수치(1–120°C)를 실제 제공할 때만 표시. 0·미지원·조회실패는 측정 불가. 물리 디스크와 논리 볼륨은 별도 목록으로 표시되고 일대일 연결을 추정하지 않습니다. Windows CPU 온도, 열 압박, 전원은 이번 Preview 미지원.
- **복사 진행:** 선택한 상태 JSON을 작성하는 다른 복사 도구가 보고한 숫자입니다. 본 앱은 Finder/Explorer의 모든 복사를 감지하지 않고 복사 자체를 시작·재개하지 않습니다.

## 5. 추가 옵션
| 옵션 | 설명 |
| --- | --- |
| `--demo` | 실제 장치 조회 없는 합성 예시 |
| `--open` | 실행 후 기본 브라우저 열기 |
| `--port 8770` | 이미 포트를 쓰고 있을 때 다른 로컬 포트 |
| `--interval 15` | 일반 API 캐시 기준 5–120초 (Windows 최소30초), 화면 자동 조회 없음 |
| Mac `--internal-only` | 내장 볼륨만 조회 |
| Mac `--storage-detail` | 읽기 전용 diskutil 추가 조회로 제공자 내장/매체/연결 정보 확인. 잠든 디스크를 깨울 수 있어 기본 끔. 가상/미제공이면 측정 불가. |
| `--progress-file` | 직접 지정한 절대 로컬 경로의 JSON만 읽기. 링크·상위 링크·중복 키·NaN/Infinity 거절. Mac은 실제 경로(/private/var 등) 사용. 기본값 없음. |

복사 상태 생산자 JSON 예시 (수치는 가상입니다):
```json
{"status":"copying","completed_bytes":40000,"total_bytes":100000,
 "completed_files":4,"total_files":10,"updated_at":1700000000,"error_count":0}
```
`updated_at`은 UTC epoch 초입니다. 상태는 copying/verifying/done/error/paused. 기존 생산자의 phase/bytes/files/time 필드도 알려진 상태와 숫자만 변환합니다. 파일 경로, PID, 개별 오류 원문, 사용자 정보 등의 추가 필드는 표시하지 않습니다. 읽기 지연/120초 이상 오래된 값은 별도 경고합니다. 완료 보고는 원본의 실제 파일 검증과 동일하지 않습니다. 이 앱은 복사 작업을 통제하지 않습니다.

## 6. 테스트와 제한
- Mac: 기존 상태판의 공식 OS 조회 방식을 재사용하고 내부 볼륨 조회 및 공통 UI를 실제 검수했습니다. 백업 중 외장 드라이브 분리·신규 연결·추가 diskutil 실물 시험은 하지 않았습니다.
- Windows: PowerShell/Storage/CIM 명령 설계와 synthetic fixture 테스트만 진행했습니다. 실제 Windows PC에서 권한, 장치/브리지 호환, 센서 수치, 실행기는 검증하지 못했습니다.
- 이 공개용 Mac 앱은 공통 웹 화면을 네이티브 우상단 패널로 표시합니다. 기존 개인용 메뉴 앱과 별개이며, Windows는 공통 브라우저 화면만 제공하고 우상단 제스처는 없습니다.
- Mac은 로컬 ad-hoc 서명 검토판이며 Apple Developer ID·공증이 없습니다. 자동실행 등록 없음. 프로젝트 원본 코드는 MIT 라이선스로 배포하며 별도 제3자 고지는 THIRD_PARTY_NOTICES.md를 참고하세요.

## English quick guide
Run the OS-specific launcher or `python3 -B dashboard.py --open` (Windows: `py -3 -B dashboard.py --open`). Python 3.10+; no additional packages or administrator elevation. Browser endpoint is local-only `http://127.0.0.1:8765/`. Ctrl+C stops the local server.

The common interface displays read-only provider metadata; Mac thermal pressure is not Celsius. Windows device temperatures appear only when actually provided; otherwise unknown. Logical volumes and physical disks are not guessed to match. Optional copy-progress JSON is producer-reported metadata only. Direct absolute paths are required; symlink/reparse components, traversal, duplicate keys and nonfinite numbers are rejected. Windows native path protection has no real-machine verification. **Windows is an unverified hardware preview; tests use synthetic data.** No drive writes, repair, format, external upload, remote access or auto-start are performed.

Official documentation: [Get-Volume](https://learn.microsoft.com/en-us/powershell/module/storage/get-volume), [Get-PhysicalDisk](https://learn.microsoft.com/en-us/powershell/module/storage/get-physicaldisk), [Get-StorageReliabilityCounter](https://learn.microsoft.com/en-us/powershell/module/storage/get-storagereliabilitycounter), [Storage temperature units](https://learn.microsoft.com/en-us/windows-hardware/drivers/storage/msft-storagereliabilitycounter), [Win32_OperatingSystem](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-operatingsystem), [Win32_Processor](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-processor).

## 간결 UI 검토 후보 (V2)
카드를 클릭·탭하거나 Enter/Space 키를 누르면 바로 아래 상세 정보가 열립니다. 새로고침해도 펼친 카드는 유지됩니다. 첫 볼륨 전체 용량과 조회된 볼륨 수, 제공되는 장치 센서의 최고값을 위에 표시합니다. APFS 공유 등으로 중복 합산할 수 있어 전체 장치 용량을 합산하지 않습니다.

Click/tap or use Enter/Space to expand a card. Refresh preserves expanded cards. The top row shows the first volume capacity, listed volume count, and highest reported device sensor reading; no duplicate capacity summation.

용량 막대는 처음 열 때 0에서 실측 사용률까지 0.55초 동안 부드럽게 채워지고, 이후 실제 수치에 변화가 있을 때만 이동합니다. 움직임 줄이기 설정에서는 즉시 표시하며 미측정 값은 애니메이션하지 않습니다.

새로 열 때 1회 확인하며, 이후에는 새로고침 버튼을 눌렀을 때만 다시 조회합니다. 표시된 확인 시각을 참고하세요. 늦어진 조회는 자동 반복하지 않으며 수집 지연으로 표기하고 수동 재시도할 수 있습니다.

One bounded check on opening, then manual refresh only. The displayed timestamp identifies the measurement; a delayed check is not retried automatically.

## Mac 앱과 DMG 설치 (미리보기)
1. 제공된 DMG를 열고 Storage Status Board 앱을 Applications에 끌어 놓습니다. 이 작업은 사용자가 직접 합니다.
2. Python 3.10 이상이 Mac에 설치되어 있어야 합니다. 이 앱에는 Python 인터프리터가 포함되지 않습니다. Homebrew 또는 공식 Python 설치는 별도이며 여기서 자동 설치하지 않습니다.
3. 앱을 실행하면 오른쪽 위 작은 로컬 패널이 열립니다. 인터넷 또는 계정 없이 동작하며, 최초 한 번 및 새로고침 버튼을 누를 때의 읽기 전용 조회만 수행합니다.
4. 패널 닫기는 닫기 버튼/Esc, 앱 전체 종료는 Command+Q입니다. 닫아도 앱을 종료하기 전에는 메뉴 막대 또는 오른쪽 위에서 다시 열 수 있습니다. 독립 앱은 기존 개인용 패널과 별개이며 로그인 항목을 추가하지 않습니다.
5. Apple Developer ID 및 notarization은 아직 없습니다. 로컬 ad-hoc 서명된 검토본으로 배포용 인증·Gatekeeper 통과를 보장하지 않습니다. 출처·SHA-256을 확인하고 OS 경고가 뜨면 우회하지 말고 관리자에게 확인하세요.
6. Mac 실행 파일은 arm64/x86_64 universal로 빌드되었으나 실제 실행은 Apple Silicon 합성 예시만 확인했습니다. Intel 및 다른 macOS 버전 미검증입니다. Windows는 별도의 Start-Windows.cmd 미리보기입니다.

## Mac app and DMG installation (preview)
Open the DMG and drag Storage Status Board.app into Applications. Python 3.10+ must already be installed; the interpreter is NOT bundled or installed automatically. The app uses an embedded local WebKit floating panel and an ephemeral loopback server. Close hides the panel; Command+Q stops the app and local server. No startup item, remote access or changes to drives. The universal binary was built for macOS 12+; only Apple Silicon demo execution was verified. Ad-hoc signed; not Developer ID signed or notarized. Verify the supplied SHA-256 and do not bypass OS security warnings. Windows remains a separate command-line launcher preview.

## Windows CPU/GPU 온도 미리보기
- CPU 사용률, CPU 온도, GPU 온도, 저장장치 온도는 다른 값입니다. 일반 ACPI 열 영역 값을 CPU 패키지 온도로 바꾸어 표시하지 않습니다. 호환되는 실제 CPU 센서 제공자가 없으면 미지원으로 표시합니다.
- 기존 NVIDIA 드라이버가 설치한 공식 경로의 nvidia-smi만 검사합니다. PATH 또는 사용자 폴더에서 검색하지 않으며, 로컬 캐시 전용 Authenticode 및 NVIDIA 발행자 이름 확인 실패·링크·타임아웃·미지원이면 실행하지 않거나 측정 불가를 표시합니다. 모델명·일련번호·UUID를 수집하지 않습니다. 고정 명령으로 GPU 코어 온도/사용률만 읽습니다.
- AMD의 ADLX 공식 GPUTemperature/IsSupportedGPUTemperature는 별도 후보이며 현재 미연동입니다. Intel 및 CPU 공급자도 향후 실제 장치에서 승인 후 별도 구현해야 합니다. 새 드라이버 설치, 관리자 권한, 클라우드, 장치 설정 변경은 없습니다.
- 공식 자료: NVIDIA https://docs.nvidia.com/deploy/nvidia-smi/ ; NVIDIA driver location https://developer.download.nvidia.com/display-mode-selector-tool/NVIDIA-Display-Mode-Selector-Tool-User-Guide_v08_Feb24.pdf ; Microsoft https://learn.microsoft.com/en-us/windows/win32/api/wintrust/ns-wintrust-wintrust_data ; CPU sensor caveat https://learn.microsoft.com/en-us/dotnet/api/iot.device.cputemperature.cputemperature?view=iot-dotnet-latest ; AMD https://gpuopen.com/manuals/adlx/adlx-sdk-references/adlx-interfaces/performance-monitoring/iadlxgpumetrics/gputemperature/.
- Windows 실제 기기 실행 및 로컬 서명 검증 호출, GPU 센서 값의 정확도는 미검증입니다. 현재 합성 자료 검수만 완료했습니다.

Windows preview: existing signed NVIDIA utility only, fixed temperature/utilization query, local cached trust verification, no identifiers. CPU package temperature cannot be inferred from generic ACPI zones. AMD/Intel are not integrated; no new drivers, elevation, or downloads. Real Windows execution remains unverified.

## 공통 앱 아이콘
Mac DMG의 앱은 밝은 2단 서랍/HDD 아이콘을 기본 적용했습니다. Windows에서는 Start-Windows.cmd의 바로가기를 생성하고 속성 → 바로가기 → 아이콘 변경에서 assets/StorageBoard.ico를 선택할 수 있습니다. CMD 자체는 아이콘을 내장하는 실행파일이 아니며 실제 Windows 바로가기 화면은 미검증입니다.

Mac and Windows use the same original icon. For Windows launcher shortcuts, select assets/StorageBoard.ico in shortcut Properties → Change Icon; no .exe or automatic installer is claimed.

## Mac 오른쪽 위 상태 패널 및 고정
1. 앱 실행 후 메뉴 막대의 저장장치 아이콘을 눌러 열거나, 화면 오른쪽 위 모서리에 마우스를 잠깐 올리세요. 화면에 직접 열린 패널에서만 한 번 최신 데이터를 조회합니다.
2. 카드를 클릭하면 상세가 바로 아래 펼쳐집니다. 수동 새로고침 외 자동 센서 갱신 없음. 마우스 위치 확인 타이머는 장치 조회를 하지 않습니다.
3. 모서리로 열었을 때 패널 전체 영역 밖으로 마우스를 이동하면 잠시 뒤 닫힙니다. 상단 ‘고정’을 체크하면 바깥으로 이동해도 닫히지 않습니다. 닫기/Esc로 숨기고 다시 열면 고정 및 상세 상태가 초기화됩니다. 직접 메뉴나 앱으로 연 패널은 명시적으로 닫기 전까지 유지할 수 있습니다.
4. 움직임 줄이기 설정이면 슬라이드·막대 효과를 줄입니다. 단, 실제 Mac 마우스 물리 이동/고정의 사용자 화면 검증은 아직 없으며 합성 네이티브·WebKit·좌표 테스트만 확인했습니다. Windows에서 이 Mac 전용 모서리 기능은 제공하지 않습니다.

Mac-only corner panel: hover at the upper-right of the screen, expand details by click, pin to prevent hover exit, close or Escape to hide. A fresh single read occurs on opening and reset on close; no hidden polling. Real physical hover has not been tested; synthetic native geometry and WebKit lifecycle tests pass. Windows remains the common browser UI.

프로젝트 원본 소스·문서·아이콘은 MIT 라이선스입니다. 저작권 및 라이선스 전문 유지 조건으로 무료 사용·수정·재배포가 가능합니다. 외부 플랫폼 또는 드라이버에는 각 공급자의 조건이 적용됩니다.
