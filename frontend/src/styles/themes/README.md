# Retheming runbook

Themes are CSS files that define design tokens (CSS custom properties) on `:root`. Components only use `var(--token)`, so changing the look for an event means swapping the Theme file. No component code changes.

Files in this folder:

- `theme-default.css`: canonical Theme. Defines every token.
- `theme-new-years-eve.css`: event Theme with event-specific values for every token, including `--icon-favorite: 'fa-solid fa-champagne-glasses'`.

The active Theme is the single `@import './styles/themes/...'` line at the top of `frontend/src/styles.css`.

## Token list

Every Theme file defines all of these tokens:

- Colors: `--color-primary`, `--color-background`, `--color-surface`, `--color-text`, `--color-error`
- Controls panel: `--controls-background`. Background of the shared panel (`.drink-menu__controls`) that holds the Ingredients filter and ABV sort. Use `transparent` to turn the panel background off (default Theme). The New Year's Eve Theme uses the same value as `--color-surface`.
- Typography: `--font-display`, `--font-body`
- Spacing: `--spacing-card`
- Layout: `--grid-columns-phone-portrait`, `--grid-columns-phone-landscape`, `--grid-columns-tablet`
- Decorative imagery: `--decor-background-image`
- Icons: `--icon-favorite`

## Steps for a new event Theme

1. **Duplicate.** Copy `theme-default.css` to `theme-<event>.css` in this folder.
2. **Override.** Edit the copy. Keep every token name exactly as in the canonical file and change the values: colors, typography, spacing, grid columns, `--decor-background-image`, and icon tokens. Do not add or remove tokens. Icon tokens must be FontAwesome 7 Free identifiers (for example `'fa-solid fa-champagne-glasses'`). Check that all canonical tokens appear in the copy, e.g. compare the output of `grep -o '^ *--[a-z-]*' <file> | sort` for both files.
3. **Activate.** In `frontend/src/styles.css`, change the single Theme import to the new file, for example `@import './styles/themes/theme-new-years-eve.css';`. Keep exactly one Theme import.
4. **Build.** From `frontend/`, run `npm run build`. Fix any errors and open the result locally to check contrast and layout.
5. **Deploy.** Deploy the build output through the normal frontend deployment process.

## Reverting after the event

Point the import in `frontend/src/styles.css` back to `theme-default.css`, then repeat the build and deploy steps.
