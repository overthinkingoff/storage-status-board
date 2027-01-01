# Version history / 버전 안내

## v0.1.0 Preview — initial public pre-release (2027-01-02)
- Reuse the existing Mac mount/df, system and thermal-pressure measurement concepts in a public-safe adapter.
- Common read-only mobile-friendly HTML UI for macOS and Windows.
- Windows preview: local Get-Volume / Get-PhysicalDisk / Get-StorageReliabilityCounter / CIM, separate physical and logical inventory.
- Unsupported measurements remain null; no guessed CPU or drive temperature.
- Optional explicitly chosen local progress JSON; normalized metadata only. No automatic copy or repair.
- Local loopback, GET-only HTTP, strict Host/origin checks, no upload or remote exposure.
- Separate launchers, README and Korean/English user guide.
- Known limits: Windows not tested on real Windows, Mac temperature unsupported, optional Mac physical-detail provider availability not guaranteed, native Mac corner panel is included; Windows corner/desktop overlay is not included, no account or auto-start.
- MIT license for original project material; public prerelease, no production stability claim.

## Future updates (not yet implemented)
- Verify real Windows 10/11 standard-user behavior on physical HDD/SSD/USB storage.
- Validate provider-specific device temperatures against trusted native tools and label unsupported cases.
- Optional platform-native tray launcher and connection notification only after actual testing.

### Preview hardening (before publication)
- Reject all symlink/reparse path components, parent traversal, duplicate JSON keys and nonfinite values; missing/unsupported native checks fail closed. Windows native handle protection remains unverified on Windows.

### Compact UI preview V2
- Native keyboard/touch accordion cards; concise key values, expanded details, no hover dependence.
- Preserve card state during refresh; no device capacity double-counting.
- Capacity meters animate from zero only on entrance, from the previous value on changes; reduced-motion uses immediate values.

### One-shot refresh preview V3
- On open and explicit refresh only. Wait for existing collection once (bounded); no background browser polling.

### Mac installer preview
- Generic universal Swift/WebKit app wrapper, local ephemeral loopback server, original disk/gauge ICNS, DMG drag-to-Applications layout.
- Requires existing Python 3.10+; no interpreter bundled, no auto install, no startup item, no Developer ID/notarization.

### Windows GPU/CPU sensor preview
- Separate CPU usage/CPU package temperature/GPU core temperature/storage temperature.
- Optional NVIDIA installed utility, fixed query, known protected paths, cached Authenticode and NVIDIA publisher validation, unknown values stay unknown. No drivers or vendor SDK installed; Windows hardware unverified.

### Selected design packaging
- Warm two-drawer HDD icon with a 30% larger flat gauge; shared macOS ICNS and multi-size Windows ICO.
- macOS app and Windows preview built from the same latest source, no automatic installation.

### Mac corner / pin preview V7
- Native upper-right floating WebKit panel, hover detection without telemetry polling, pinned state, slide transitions and explicit hide/quit. Fresh one-shot request and collapsed details on each re-open.
- Synthetic panel geometry and actual WebKit lifecycle verified, physical mouse hover not verified.
