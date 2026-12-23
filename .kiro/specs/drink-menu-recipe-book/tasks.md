
# Implementation Plan: Drink Menu & Recipe Book

## Overview

Implement the drink menu and recipe book web application incrementally: database schema first, then the Python REST API, then the Angular frontend. Each phase builds on the previous, ending with full integration. The frontend phase also establishes the token-based Theme system so the UI can be rethemed for events with token-only changes. A local Mock_Backend, enabled by an environment flag, lets the Angular UI run without the API. Each service ships its own mock handlers beside its code, and the production build disables the mock.

## Tasks

- [x] 1. Set up database schema and backend project structure
  - Create the MariaDB schema with all tables: `ingredients`, `drinks`, `drink_ingredients`, `recipes`, `admins`, `sessions`
  - Set up Python 3.11.14 project with `requirements.txt` (FastAPI, mysql-connector, bcrypt, hypothesis, pytest)
  - Create database connection module with connection pooling
  - Seed one admin user with a bcrypt-hashed password for initial access
  - _Requirements: 10.1, 10.3_

- [x] 2. Implement public drink endpoints
  - [x] 2.1 Implement `GET /drinks` — return only drinks whose every ingredient has `in_cabinet = true`
    - Query joins `drinks`, `drink_ingredients`, `ingredients` and filters by cabinet availability
    - Return JSON array of drink list items (id, name, image_url, abv, recipe_type)
    - _Requirements: 1.1, 1.2_

  - [x] 2.2 Write property test for cabinet filtering correctness
    - **Property 1: Cabinet filtering correctness**
    - **Validates: Requirements 1.2**

  - [x] 2.3 Implement `GET /drinks/:id` — return single drink with recipe detail
    - Include ingredients list, instructions, and url fields
    - Return 404 if drink not found
    - _Requirements: 3.4_

  - [x] 2.4 Write property test for recipe type round-trip
    - **Property 6: Recipe type round-trip**
    - **Validates: Requirements 3.4**

  - [x] 2.5 Implement `GET /ingredients` — return all ingredients with `in_cabinet = true`
    - _Requirements: 2.2_

- [x] 3. Implement authentication endpoints
  - [x] 3.1 Implement `POST /auth/login` — validate credentials, create session token, return token
    - Use bcrypt to verify password hash
    - Store session in `sessions` table with expiry
    - Return 401 on invalid credentials
    - _Requirements: 4.1, 4.2, 4.3_

  - [x] 3.2 Implement `POST /auth/logout` — invalidate session token
    - Delete session row from `sessions` table
    - _Requirements: 4.5_

  - [x] 3.3 Implement auth middleware for all `/admin/*` routes
    - Validate `Authorization: Bearer <token>` header against `sessions` table
    - Return 401 if missing, invalid, or expired
    - _Requirements: 4.6_

  - [x] 3.4 Write unit tests for auth endpoints
    - Login returns token on valid credentials
    - Login returns 401 on invalid credentials
    - Logout invalidates token (subsequent request with same token returns 401)
    - Missing auth header returns 401 on all `/admin/*` routes
    - _Requirements: 4.2, 4.3, 4.5, 4.6_

  - [x] 3.5 Write property test for API auth rejection
    - **Property 8: API rejects unauthenticated admin requests**
    - **Validates: Requirements 4.6**

- [x] 4. Implement admin ingredient endpoints
  - [x] 4.1 Implement `GET /admin/ingredients` — return all ingredients with cabinet status
    - _Requirements: 5.1_

  - [x] 4.2 Implement `POST /admin/ingredients` — add new ingredient
    - Validate unique name; return 409 on duplicate
    - _Requirements: 5.3, 5.4_

  - [x] 4.3 Implement `PATCH /admin/ingredients/:id` — toggle `in_cabinet` status
    - _Requirements: 5.2_

  - [x] 4.4 Write unit tests for admin ingredient endpoints
    - Duplicate ingredient name returns 409
    - Edit/delete non-existent ingredient returns 404
    - _Requirements: 5.3, 5.4_

  - [x] 4.5 Write property test for cabinet toggle round-trip
    - **Property 10: Cabinet toggle round-trip**
    - **Validates: Requirements 5.2**

  - [x] 4.6 Write property test for add ingredient round-trip
    - **Property 11: Add ingredient round-trip**
    - **Validates: Requirements 5.3**

- [x] 5. Implement admin drink/recipe endpoints
  - [x] 5.1 Implement `GET /admin/drinks` — return all drinks regardless of cabinet state
    - _Requirements: 8.1_

  - [x] 5.2 Write property test for admin recipe list completeness
    - **Property 15: Admin recipe list shows all drinks**
    - **Validates: Requirements 8.1**

  - [x] 5.3 Add Favorite flag persistence and exposure
    - Add `is_favorite BOOLEAN NOT NULL DEFAULT FALSE` to the `drinks` table (schema.sql migration for the already-created schema)
    - Include `is_favorite` in the JSON of `GET /drinks`, `GET /drinks/:id`, `GET /admin/drinks`, and the admin create/update responses
    - _Requirements: 12.5, 12.6_

  - [x] 5.4 Implement `POST /admin/drinks` — create drink with inline or link recipe
    - Validate required fields: name, abv (0–1000), recipe_type, at least one ingredient
    - Accept and persist the `is_favorite` flag (default false when omitted)
    - Return 400 with descriptive error on missing/invalid fields
    - _Requirements: 6.2, 7.2, 10.1, 10.2, 10.4, 12.6_

  - [x] 5.5 Write property test for inline drink creation round-trip
    - **Property 12: Inline drink creation round-trip**
    - **Validates: Requirements 6.2**

  - [x]* 5.6 Write property test for link drink creation round-trip
    - **Property 14: Link drink creation round-trip**
    - **Validates: Requirements 7.2**

  - [x] 5.7 Write property test for API required field enforcement
    - **Property 20: API required field enforcement**
    - **Validates: Requirements 10.1, 10.2**

  - [x] 5.8 Write property test for ABV storage and range validation
    - **Property 21: ABV storage and display transformation**
    - **Validates: Requirements 10.3, 10.4**

  - [x] 5.9 Implement `PUT /admin/drinks/:id` — update drink and recipe
    - Same validation as POST; accept and persist `is_favorite` toggles; return 404 if drink not found
    - _Requirements: 8.3, 12.5, 12.6_

  - [x] 5.10 Write property test for edit drink round-trip
    - **Property 17: Edit drink round-trip**
    - **Validates: Requirements 8.3**

  - [x] 5.11 Implement `DELETE /admin/drinks/:id` — delete drink and associated recipe
    - Return 404 if drink not found; cascade deletes handled by FK constraints
    - _Requirements: 8.4_

  - [x] 5.12 Write uncovered unit tests for admin drink endpoints
    - Edit non-existent drink returns 404
    - Delete non-existent drink returns 404
    - Missing required field on create returns 400 with error message
    - ABV out of range returns 400
    - _Requirements: 8.3, 8.4, 10.1, 10.2, 10.4_

  - [x] 5.13 Write property test for delete drink removes record
    - **Property 18: Delete drink removes record**
    - **Validates: Requirements 8.4**

  - [x] 5.14 Write property test for image URL round-trip
    - **Property 19: Image URL round-trip**
    - **Validates: Requirements 9.2**

  - [x] 5.15 Write property test for favorite flag round-trip
    - **Property 23: Favorite flag round-trip**
    - **Validates: Requirements 12.5, 12.6**

- [x] 6. Backend checkpoint — Ensure all tests pass
  - Ensure all pytest unit tests and Hypothesis property tests pass, ask the user if questions arise.

- [x] 7. Set up Angular v21 project structure, environments, and mock backend
  - [x] 7.1 Scaffold Angular v21 app with routing module
    - Configure `provideHttpClient()` with an interceptor list (standalone configuration) instead of `HttpClientModule`
    - Add the FontAwesome 7 Free stylesheet and webfonts (`@fortawesome/fontawesome-free`) to the build as the sole icon source
    - Set up Jest for unit tests and fast-check for property-based tests
    - Create shared `ErrorNotificationComponent` for surfacing API errors
    - _Requirements: 4.4, 13.1, 13.3_

  - [x] 7.2 Add environment files with the mock backend flag
    - `environment.ts` (local development) with `apiBaseUrl`, `mockBackend: true`, and `mockAdmin: { username, password }`
    - `environment.production.ts` with a placeholder URL and `mockBackend: false`, and no mock credentials
    - Add `fileReplacements` to the production build configuration so the production file replaces `environment.ts`
    - _Requirements: 14.1, 14.9_

  - [x] 7.3 Implement Mock_Interceptor, Mock_Backend router, and mock store
    - Interceptor factory returns no interceptor when `mockBackend` is `false`; when `true`, it dynamically imports the mock modules and routes requests whose URL starts with `apiBaseUrl`
    - Router matches method and path patterns with `:id` parameters; requests with no matching handler are forwarded to the network unchanged
    - Mock store holds data in the API JSON shapes, persisted as one document under a single localStorage key; when the key is absent, it creates an empty, valid store
    - Admin login checks the `mockAdmin` credentials from the environment file; admin paths return 401 without a mock session token
    - _Requirements: 14.2, 14.3, 14.5, 14.6, 14.7_

- [x] 8. Implement Angular services, auth guard, and their Mock_Handlers
  - [x] 8.1 Implement `AuthService` — `POST /auth/login`, `POST /auth/logout`, token storage in `localStorage`
    - Store/retrieve token as `Authorization: Bearer <token>` header
    - Mock_Handler in `auth/auth.service.mock.ts`: login succeeds for the `mockAdmin` credentials from the environment file and returns a mock token, returns 401 otherwise; logout removes the mock session
    - Example tests check status codes and JSON shapes against the API contract
    - _Requirements: 4.2, 4.5, 14.4, 14.8_

  - [x] 8.2 Implement `AuthGuard` — redirect to `/admin/login` if no valid token in storage
    - _Requirements: 4.4_

  - [x] 8.3 Write unit tests for AuthService and AuthGuard
    - `AuthGuard` redirects to `/admin/login` when no token is present
    - _Requirements: 4.2, 4.3, 4.4_

  - [x] 8.4 Write property test for auth guard covers all admin routes
    - **Property 7: Auth guard covers all admin routes**
    - **Validates: Requirements 4.4**

  - [x] 8.5 Implement `DrinkService` — `GET /drinks`, `GET /drinks/:id`
    - Mock_Handler in `drinks/drink.service.mock.ts`: `GET /drinks` returns only drinks whose ingredients are all in the mock cabinet; `GET /drinks/:id` returns the detail or 404
    - Example tests check status codes and JSON shapes against the API contract
    - _Requirements: 1.1, 3.1, 14.4, 14.8_

  - [x] 8.6 Implement `IngredientService` — `GET /ingredients`
    - Mock_Handler in `ingredients/ingredient.service.mock.ts` returns cabinet ingredients from the mock store
    - Example tests check status codes and JSON shapes against the API contract
    - _Requirements: 2.2, 14.4, 14.8_

  - [x] 8.7 Implement `IngredientAdminService` — `GET /admin/ingredients`, `POST /admin/ingredients`, `PATCH /admin/ingredients/:id`
    - Attach auth header on all calls; handle 401 by triggering logout
    - Mock_Handler in `admin/ingredient-admin.service.mock.ts` covers all three endpoints, returns 409 on a duplicate name and 404 on an unknown id, and writes to the mock store
    - _Requirements: 5.1, 5.2, 5.3, 14.4, 14.8_

  - [x] 8.8 Implement `RecipeAdminService` — `GET /admin/drinks`, `POST /admin/drinks`, `PUT /admin/drinks/:id`, `DELETE /admin/drinks/:id`
    - Attach auth header; handle 401 by triggering logout
    - Mock_Handler in `admin/recipe-admin.service.mock.ts` covers all four endpoints, returns 400 for missing fields and 404 for unknown ids, and writes to the mock store
    - _Requirements: 8.1, 8.3, 8.4, 14.4, 14.8_

- [x] 9. Implement public-facing Angular components
  - [x] 9.1 Implement `DrinkCardComponent` — display drink name, image (or placeholder), ABV (abv / 10), and the Favorite icon rendered from the Theme's `--icon-favorite` FontAwesome 7 Free identifier when `is_favorite` is true
    - _Requirements: 1.3, 1.4, 10.3, 12.3, 12.4, 13.1_

  - [x] 9.2 Write property test for drink card renders required fields
    - **Property 2: Drink card renders required fields**
    - **Validates: Requirements 1.3, 1.4**

  - [x] 9.3 Implement `DrinkMenuComponent` — load drinks on init, render grid of `DrinkCardComponent`
    - Client-side sort by ABV ascending/descending
    - Partition the displayed list into Favorite and non-Favorite groups, sort each group by the active sort, and render the Favorite group first (favorites stay pinned under every sort order)
    - Client-side filter by selected ingredients (only cabinet ingredients shown as filter options)
    - Show "no drinks available" message when filtered list is empty
    - On drink card click, check `recipe_type` from the already-loaded drink list: navigate to `/drink/:id` for `inline` type; redirect browser directly to the stored URL for `link` type (no additional API call needed)
    - _Requirements: 1.1, 2.1, 2.2, 2.3, 2.4, 3.3, 12.1, 12.2_

  - [x] 9.4 Write property test for ingredient filter correctness
    - **Property 3: Ingredient filter correctness**
    - **Validates: Requirements 2.2**

  - [x] 9.5 Implement `RecipeDetailComponent` — display drink name, image, ABV, ingredient list, and instructions
    - Render `\n` in instructions as visual line breaks (use `white-space: pre-line` or `<br>` substitution)
    - Navigate back to menu on 404
    - _Requirements: 3.1, 3.2_

  - [x] 9.6 Write property test for inline recipe detail renders all fields
    - **Property 4: Inline recipe detail renders all fields**
    - **Validates: Requirements 3.1**

  - [x] 9.7 Write property test for newline rendering in instructions
    - **Property 5: Newline rendering in instructions**
    - **Validates: Requirements 3.2**

  - [x] 9.8 Write unit tests for public-facing components
    - `DrinkMenuComponent` loads drinks on init and renders empty state when list is empty
    - `DrinkMenuComponent` redirects browser for link-type drinks on card click
    - `DrinkCardComponent` renders the star icon for favorite drinks and omits it for non-favorites
    - `RecipeDetailComponent` navigates back to menu on 404
    - _Requirements: 1.1, 2.4, 3.3, 12.3_

  - [x] 9.9 Write property test for favorite pinning and group sorting
    - **Property 22: Favorite pinning and group sorting**
    - **Validates: Requirements 12.1, 12.2**

- [x] 10. Implement admin Angular components
  - [x] 10.1 Implement `LoginComponent` — admin login form, store token on success, show error on 401
    - _Requirements: 4.1, 4.2, 4.3_

  - [x] 10.2 Implement `IngredientManagerComponent` — list all ingredients with cabinet toggle and add-ingredient form
    - Show inline error if duplicate ingredient name returned (409)
    - _Requirements: 5.1, 5.2, 5.3, 5.4_

  - [x] 10.3 Write property test for ingredient list renders with cabinet status
    - **Property 9: Ingredient list renders with cabinet status**
    - **Validates: Requirements 5.1**

  - [x] 10.4 Implement `RecipeFormComponent` — shared form for add/edit (inline and link types)
    - Fields: name, image URL, ABV, ingredient multi-select, recipe type toggle, instructions/URL, Favorite toggle
    - Client-side validation: all required fields, URL format for link type, multi-line text input for inline types
    - Do not submit if form is invalid; show inline validation errors
    - Pre-populate all fields (including the Favorite toggle) when editing an existing drink
    - _Requirements: 6.1, 6.3, 6.4, 6.5, 7.1, 7.3, 7.4, 7.5, 8.2, 12.5_

  - [x] 10.5 Write property test for required field validation on recipe forms
    - **Property 13: Required field validation on recipe forms**
    - **Validates: Requirements 6.3, 7.3**

  - [x] 10.6 Write property test for edit form pre-population
    - **Property 16: Edit form pre-population**
    - **Validates: Requirements 8.2**

  - [x] 10.7 Implement `RecipeManagerComponent` — list all drinks, link to edit form, confirm-then-delete
    - Show error notification on API error during edit or delete
    - _Requirements: 8.1, 8.4, 8.5_

  - [x] 10.8 Write unit tests for admin components
    - `RecipeFormComponent` does not call API when form is invalid
    - `RecipeDetailComponent` navigates to external URL for link-type drinks
    - `LoginComponent` stores token on successful login
    - _Requirements: 4.2, 4.3, 4.4, 6.3, 7.3_

- [x] 11. Wire Angular routes, Theme tokens, and mobile-first styles
  - [x] 11.1 Implement Routing
    - Register all routes: `/`, `/drink/:id`, `/admin/login`, `/admin/ingredients`, `/admin/recipes`, `/admin/recipes/new`, `/admin/recipes/:id/edit`
    - Apply `AuthGuard` to all `/admin/*` routes except `/admin/login`
    - _Requirements: 4.4_

  - [x] 11.2 Implement ViewportService
    - Implement `ViewportService` that classifies the viewport as Phone_Portrait (portrait, width < 576 px), Phone_Landscape (landscape, width < 768 px, or portrait 576–767 px), or Tablet (width ≥ 768 px) using `matchMedia` change events
    - Write the `ViewportService` boundary unit tests and the Playwright viewport tests described in the Testing Strategy (390 by 700 portrait, 700 by 390 landscape, 1024 by 1366 iPad, and the rotation test)
    - _Requirements: 15.1_

  - [x] 11.3 Apply Responsive CSS to Public_Pages
    - Apply responsive CSS to Public_Pages: `styles/layout.css` holds the 576 px and 768 px media queries, and column counts come from the `--grid-columns-*` Theme tokens (1 for Phone_Portrait, 2 for Phone_Landscape, 3 for Tablet)
    - Apply a shared control style with a minimum 44 by 44 CSS px touch target to sort, filter, and navigation controls on Public_Pages, and prevent horizontal scrollin
    - Make `DrinkMenuComponent` use the column count for the current classification, and keep sort and filter state when the layout reflows on rotation
    - Make the recipe detail page show the ingredient list and instructions in one column at Phone_Portrait
    - Keep Admin_Pages on the iPad and laptop layout; they do not use the viewport classification
  - _Requirements: 15.2, 15.3, 15.4, 15.5, 15.6, 15.7, 15.8, 15.9_

  - [x] 11.4 Ensure all Playwright tests pass
    - Ensure all Playwright tests pass, ask the user if questions arise.

- [x] 12. Implement the token-based Theme system for event retheming
  - [x] 12.1 Create the canonical Theme file defining CSS custom properties on `:root` for colors, typography, spacing, decorative imagery, and icons; icon tokens such as `--icon-favorite` hold FontAwesome 7 Free identifiers (Favorite defaulting to `fa-regular fa-star`); wire the file as the single active Theme import in the global stylesheet
    - _Requirements: 11.1, 13.2_

  - [x] 12.2 Create the New Year's Eve event Theme that redefines every canonical token with event-specific values (including an event-specific `--icon-favorite` such as `fa-solid fa-champagne-glasses`), and write the retheming runbook documenting the duplicate-override-build-deploy steps
    - _Requirements: 11.2, 11.3_

  - [x] 12.3 Write example-based theming tests: every shipped Theme file defines a value for every canonical token; icon tokens resolve to valid FontAwesome 7 Free identifiers; and a static check fails when component style files contain hard-coded color, font, or spacing literals
    - _Requirements: 11.1, 11.3, 11.5, 13.1, 13.2, 13.3_

  - [x] 12.4 Run the full frontend unit and property test suites with only the Theme import switched to the New Year's Eve Theme, confirming all functional tests still pass and the overridden Favorite icon renders
    - _Requirements: 11.2, 11.4, 12.4, 13.4_

  - [x] 12.5 Add the `--controls-background` token: define it as `transparent` in `theme-default.css` and as the same color as `--color-surface` in `theme-new-years-eve.css`; apply `background: var(--controls-background)` with `--spacing-card` padding to `.drink-menu__controls` so the Ingredients filter and ABV sort share one panel; add the token to the runbook's token list
    - _Requirements: 11.2, 11.3, 11.5, 11.6, 11.7_

  - [x] 12.6 Extend the theming tests: the Theme completeness check covers `--controls-background`; the default Theme value is `transparent`; the New Year's Eve value equals its `--color-surface`
    - _Requirements: 11.6, 11.7_

- [x] 13. Final checkpoint — Ensure all tests pass
  - Ensure all Jest unit tests, fast-check property tests, pytest unit tests, and Hypothesis property tests pass, ask the user if questions arise.

- [ ] 14. Add a WSGI wrapper for the FastAPI API (cPanel Python Application hosting)
  - [x] 14.1 Create `backend/wsgi.py` exposing a module-level callable named `application`
    - Wrap the existing FastAPI `app` from `backend/app.py` with the `a2wsgi` ASGI-to-WSGI adapter (`application = ASGIMiddleware(app)`), without modifying `app.py`
    - Add `a2wsgi` as a pinned dependency in `backend/requirements.txt`
    - Add a short comment or README note stating that the cPanel Python Application is configured with startup file `wsgi.py` and entry point `application`
    - _Requirements: none (deployment infrastructure; see Requirements Introduction on cPanel hosting)_

  - [ ] 14.2 Write example-based tests for the WSGI wrapper
    - `wsgi.application` is importable and callable as a WSGI app (`environ`, `start_response`)
    - A WSGI `GET /drinks` request through `application` returns the same status code and JSON shape as the same request through the ASGI `app` (use `wsgiref` or `werkzeug`-style test client, with the database access stubbed as in the existing tests)
    - A WSGI request to an unknown path returns 404
    - _Requirements: none (deployment infrastructure)_

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation at the end of each major phase
- Property tests validate universal correctness; unit tests cover specific examples and error conditions
- ABV is always stored as an integer (0–1000) in the DB and divided by 10 for display
- All icons are rendered from FontAwesome 7 Free (`@fortawesome/fontawesome-free`); Theme icon tokens hold FontAwesome identifiers so event retheming can swap any free icon with token-only changes
- The mock backend is for local testing only. Every service's Mock_Handlers live in the same module as the service (Requirement 14.8). The production build disables the mock through its environment flag (Requirement 14.9). Mock admin credentials exist only in the local environment file.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1", "2.2", "2.3", "2.4", "2.5"] },
    { "id": 2, "tasks": ["3.1", "3.2", "3.3", "3.4", "3.5"] },
    { "id": 3, "tasks": ["4.1", "4.2", "4.3", "4.4", "4.5", "4.6"] },
    { "id": 4, "tasks": ["5.1", "5.2", "5.3", "5.4", "5.5", "5.6", "5.7", "5.8", "5.9", "5.10", "5.11", "5.12", "5.13", "5.14", "5.15"] },
    { "id": 5, "tasks": ["6"] },
    { "id": 6, "tasks": ["7.1"] },
    { "id": 7, "tasks": ["7.2"] },
    { "id": 8, "tasks": ["7.3"] },
    { "id": 9, "tasks": ["8.1", "8.2", "8.3", "8.4", "8.5", "8.6", "8.7", "8.8"] },
    { "id": 11, "tasks": ["9.1", "9.2", "9.3", "9.4", "9.5", "9.6", "9.7", "9.8", "9.9"] },
    { "id": 12, "tasks": ["10.1", "10.2", "10.3", "10.4", "10.5", "10.6", "10.7", "10.8"] },
    { "id": 13, "tasks": ["11.1", "11.2", "11.3", "11.4"] },
    { "id": 14, "tasks": ["12.1", "12.2", "12.3", "12.4", "12.5", "12.6"] },
    { "id": 15, "tasks": ["13"] },
    { "id": 16, "tasks": ["14.1"] },
    { "id": 17, "tasks": ["14.2"] }
  ]
}
```
