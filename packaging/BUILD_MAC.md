# Mac wrapper source (preview)
The app uses the existing standard-library Python dashboard in an embedded WebKit corner panel. Python 3.10+ must already be installed. Xcode with macOS SDK is required to rebuild the Swift launcher.
- Compile StorageBoardApp.swift with swiftc -O for arm64-apple-macos12.0 and x86_64-apple-macos12.0, then use lipo -create.
- Put executable StorageBoard in Contents/MacOS, Info.plist in Contents, and assets/StorageBoard.icns in Contents/Resources.
- Copy core.py, dashboard.py, mac_adapter.py, windows_adapter.py, win_telemetry.py, win_gpu.py, progress_adapter.py and ui.html into Contents/Resources/board.
- For a local review, ad-hoc sign the bundle and verify its signature with codesign. This is not a Developer ID or notarized distribution.
- The DMG contains the app and a symlink Applications -> /Applications. No auto-install, login item, or driver installation.
- Rebuild the original vector icon using MakeIcon-SlideDrawer-LargerGauge.swift; macOS iconutil creates ICNS. Use the supplied Windows ICO for shortcuts.
