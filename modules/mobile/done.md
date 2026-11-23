# "Done" for a mobile screen

Slot `ui.done`. Filled in the result of a task with a screen; what is not verified is stated, not silently "done".

| What | Verified | How |
|---|---|---|
| Platforms | <iOS / Android> | <device / emulator> |
| OS versions | <minimum supported and latest> | |
| Screen sizes | <small phone, large phone, tablet — if supported> | <screenshots> |
| Offline | no network, slow network, network recovery, change queue | |
| Lifecycle | rotation, backgrounding, process death, return via deep link | |
| Locales and accessibility | all locales, RTL, largest font, screen reader (VoiceOver, TalkBack) | |
| Platform look | dark theme, edge-to-edge and insets, system back; large screen or foldable — if supported | |
| Upgrade | install over the previous release with existing data (DB migration, session kept) | |
| Roles | <each role with access; without permissions — "no permission"> | |
| Project checks | linter, build, tests | <commands and result> |

The mode of the check — `approaches/process/ui-view.md` (`code` or `live`, named in the result). On the simulator — the coordinator with Computer Use, with the user's consent (runtime `ops.md`, row «user's browser and desktop»), else "not visually verified". No device or emulator — the line "not verified on device" in the result and a list of what a human checks by hand.
