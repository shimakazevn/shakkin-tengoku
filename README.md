# Shakkin Tengoku — iOS unsigned IPA build

Builds an **unsigned** iOS `.ipa` of a minimal Godot **4.6.3** template
project on a GitHub Actions macOS runner (real Xcode, no Apple ID needed).

## Why a template project?

The actual game data lives in a single 2.43 GB Godot `.pck` file, which is
far too large to put in this repo. So the runner only builds the Godot iOS
shell (engine + a tiny dummy `.pck`), producing a small `unsigned.ipa`
artifact. Afterwards, locally:

1. Download the `unsigned-ipa` artifact from the workflow run.
2. Inject the real game pack into the app bundle:

   ```sh
   python3 inject_pck_ipa.py unsigned.ipa 借金天国.pck ShakkinTengoku.ipa
   ```

   This replaces the dummy `.pck` inside `Payload/*.app/` (keeping the
   original filename) and rezips the IPA. Because the IPA is unsigned,
   swapping the pack after the build is fine.
3. Sideload `ShakkinTengoku.ipa` and sign it with your own Apple ID
   (e.g. SideStore / AltStore). A free Apple ID signature expires after
   7 days; just re-sign to keep playing.

## Notes

- Godot version must match the `.pck` exactly: the pack header says
  **4.6.3**, so this repo pins Godot `4.6.3-stable` editor + export
  templates in the workflow.
- Bundle identifier: `com.shimakazevn.shakkin`. The App Store Team ID in
  `export_presets.cfg` is a placeholder (`ABCDE12345`) — Godot requires a
  value to export, but the build is unsigned so it is never used.
- The template project uses the Compatibility renderer and landscape
  orientation. At runtime the settings inside the injected `.pck`
  (`project.binary`) are what actually apply.
- Trigger: push to `main`, or run **Actions → Build unsigned iOS IPA →
  Run workflow** manually.
