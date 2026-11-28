# Big Rig Repair

Browser prototype of a heavy-duty semi-truck repair shop game.

Trucks arrive with a driver complaint. Pull them into a bay, read J1939 fault codes (SPN/FMI) with the scanner, inspect for clues, and pick the right repair. Right fix = paid. Wrong fix = you eat the part and lose reputation.

## Play
- `index.html`: 2D shop-management prototype. Open in any browser.
- `3d/index.html`: first-person 3D prototype (Three.js). Do a front-left brake job on a semi: jack, lug nuts, wheel, drum, shoes, and back. Needs keyboard + mouse.

No build step for either.

## Roadmap
- Prototype the core diagnose-and-repair loop here (done: v1)
- First-person 3D brake job in the browser (done: 3d/)
- Move to Unreal Engine 5: first-person mechanic sim with part-by-part disassembly
