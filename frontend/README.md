# MuleTrace India · Draft 04

## Present a case

Pick a priority case on Overview, then select Present. The five chapters show the accounts, replay transfers, expose shared links, turn the paths into a 3D illustration and open the evidence. Arrow keys move between chapters. The range control seeks within replay. Native fullscreen is optional.

## Review a case

Use Cases to combine search terms with date, amount, risk, review and shared-device filters. Ctrl or Command + K opens global search. Try “MT-0247 split” and press Enter. Select an account to add a flag or save a note. The footer buttons and Ctrl or Command + Z and Shift + Z undo or redo up to 50 saved changes during the session. While typing, the text field handles undo.

Use the layout icon beside the date to toggle four dashboard widgets. Tools includes settings for reduced motion and color theme. The operating system's reduced motion preference takes priority.

## Data and privacy

The three synthetic cases and illustrative scores come from data.js. Reports assemble their corresponding records using fixed templates. Preferences, notes, flags, review status and the activity log use browser storage. A demo profile supplies display details only. Use synthetic files only. The local importer accepts CSV or JSON under 2 MB and up to 1,000 rows. Graph previews use the first 100 transfers. Imported data stays in tab memory.

## Development

Use Node 24 and npm ci. Start Vite with npm run dev. The static production build runs with npm run build. Routes use URL fragments so a direct link to a case works on static hosting.

- main.jsx manages navigation, the replay controls and the case inspector.
- Workspace.jsx contains the overview and case list. TrailMotion.jsx loads scrolling effects on the money trail.
- Actions.jsx and investigation.js manage reversible edits, filters and customization.
- Graph.jsx draws the network and the follow camera. Controls.jsx projects the ring from network paths. Studio.jsx presents the five chapters.
- adapter.ts validates imports. exports.js renders the PDF and SVG.

## Verification

Run these commands from the project root.

```sh
node_modules/.bin/tsc
node verify.mjs
node_modules/.bin/esbuild check-components.jsx --bundle --platform=node --packages=external --format=esm --outfile=.replay-test.mjs
node .replay-test.mjs
rm .replay-test.mjs
npm run build
```

Check keyboard focus, chart labels, fullscreen exit, saved preferences, reduced motion and graph sizing at narrow, tablet and wide widths. Repeat in Safari and Firefox before claiming those engines have been tested.
