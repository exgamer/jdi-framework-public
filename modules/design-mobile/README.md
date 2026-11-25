# design-mobile

Mobile app surface of the UI/UX design module (`kind: "design"`, on `design` by `requires`): platform conventions — iOS HIG and Material 3, native navigation, font scaling, safe areas, target sizes (`mobile.md`, slot `design.surface`). The roles, the result forms, `verify.py`, the checklist and tags — in `design`.

## How to connect

In `.jdi/modules.json` next to the `mobile` direction: `{"name": "design-mobile", "source": "{DF}/modules/design-mobile"}` — `design` comes with it; the installer preselects it in «Extras» when the project root has `pubspec.yaml`, `build.gradle*` or `*.xcodeproj`.
