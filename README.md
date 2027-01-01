# Storage Status Board · 저장장치 상태판
**v0.1.0 preview** · macOS local read-only dashboard / Windows preview

CPU, memory, storage capacity, connection visibility, supported drive temperatures and optional copy-progress metadata in one shared local browser screen with click-to-expand cards and one read on opening; manual refresh only. No remote access, external requests, accounts, advertising, disk repair or formatting.

![Shared interface, Windows synthetic preview](docs/windows-preview-synthetic.png)

## 한국어 안내
Mac과 Windows 저장장치의 연결 상태, 용량, CPU·메모리 및 지원되는 센서 정보를 읽기 전용으로 확인하는 무료 오픈소스 프로그램입니다. Mac은 우상단 고정 패널, Windows는 브라우저 방식의 시험판입니다. 기존 Python 3.10+가 필요합니다. 자동 설치·복구·포맷·외부 전송은 없습니다. MIT 라이선스에 따라 저작권 및 라이선스 문구를 유지하면 자유롭게 사용·수정·재배포할 수 있습니다.

- Mac: [GitHub 미리보기 배포](https://github.com/overthinkingoff/storage-status-board/releases)에서 DMG를 내려받아 앱을 Applications로 옮깁니다. 개발자 ID 및 공증이 없어 OS 경고가 있을 수 있으며 우회하지 않습니다.
- Windows: 소스+Windows ZIP의 Start-Windows.cmd를 실행하는 시험판입니다. 실제 Windows 기기 검증 전입니다.
- [자세한 한국어/영문 사용법](USER_GUIDE.md) · [변경 내역](CHANGELOG.md) · [라이선스](LICENSE)

## Quick start
Mac installation preview: open the separately provided DMG and drag the app to Applications. Python 3.10+ required, not bundled. Ad-hoc signed, not notarized; see USER_GUIDE.md.
Python 3.10+ is required; no Python package installation needed.

- **Mac:** open `Start-Mac.command` or run `python3 -B dashboard.py --open`.
- **Windows (preview):** open `Start-Windows.cmd` or run `py -3 -B dashboard.py --open`.
- Browser: `http://127.0.0.1:8765/`. Stop with Ctrl+C in the terminal.
- Safe demo without device queries: `python3 -B dashboard.py --demo --open` (Windows: `py -3 ...`).

Optional progress JSON rejects duplicate/nonfinite values, symbolic-link/reparse-point path components and traversal; use a direct absolute path (macOS: canonical /private paths, not /var or /tmp aliases). **Windows has no real-machine verification yet.** Synthetic parser/command-contract tests are not a Windows hardware test. Unknown readings are shown as “측정 불가,” never invented. On macOS, the OS thermal-pressure level is not a temperature.

See [USER_GUIDE.md](USER_GUIDE.md) for detailed Korean/English usage, [CHANGELOG.md](CHANGELOG.md) for versions and known limits. This is the v0.1.0 pre-release under the [MIT License](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md).

Windows GPU temperature preview: optional existing NVIDIA driver utility only; actual Windows hardware not tested. CPU package temperature and AMD/Intel GPU sensors are unsupported until separately verified. See guide.

Shared original icon assets: Mac .icns, Windows .ico and PNG in assets/. Windows CMD shortcut can use the included ICO; no Windows installer or tested Windows hardware is claimed.

Mac preview also includes an upper-right corner panel, click-to-expand details, explicit pin and close/Escape; one lookup per opening with no hidden sensor polling. Physical hover not yet tested. Windows browser UI unchanged.
