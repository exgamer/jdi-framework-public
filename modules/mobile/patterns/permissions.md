# Permissions

Camera, photos, location, microphone, contacts, notifications, Bluetooth, tracking. A tag's finding level — `review-tags.md`.

---

## <a id="just-in-time"></a>Just in time

- Ask when the user starts the feature that needs it, not at launch and not "all at once" (`permission-upfront`).
- Before the system dialog — a short in-app explanation of why, when the reason is not obvious. The system dialog can be shown only once or twice; a wasted one is lost.
- Ask for the narrowest permission:
  - location — approximate before precise, "while using" before "always";
  - photos — the system photo picker (Android Photo Picker, `PHPickerViewController`) needs no permission; full library access only for a gallery app;
  - contacts, files — the system picker when one item is enough.
- Every declared permission has a use in the release. An unused one — removed (store review and users see the list).
- iOS usage strings (`NS*UsageDescription`) — specific and localized: "to scan the parking ticket", not "the app needs camera access".

## <a id="denial"></a>Denial paths

Each permission has three outcomes, and each has a working path:

| Outcome | App behavior |
|---|---|
| Granted | feature works |
| Denied (can ask again) | feature unavailable with an explanation and a "try again" action; rest of the app works |
| Denied permanently / restricted (parental controls, MDM) | explanation + a button to system settings; no repeat prompts |

- Denial is not a dead end (`permission-upfront`): manual address entry when location is denied, upload from files when camera is denied.
- Check the permission on every use and on return to foreground. The user can revoke it in settings at any time; Android may auto-reset unused permissions.
- "Only this time" / one-time permissions — the next use asks again.

## <a id="background"></a>Background permissions

- Background location, "always" access — only with a feature that needs it and a store justification. Ask after "while using" is granted, as a separate step.
- Exact alarms, battery-optimization exemptions, full-screen intents — only for features that the store policy allows (alarms, calls, navigation).

## <a id="code"></a>In code

- The permission state is an input of the model (an interface over the platform API), so the denial paths are unit-testable.
- The model does not call the platform dialog itself: it emits an effect, the UI shows the dialog and sends the result back (`architecture/layers.md#udf`).
