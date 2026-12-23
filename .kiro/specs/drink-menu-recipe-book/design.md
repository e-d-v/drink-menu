# Design Document: Drink Menu & Recipe Book

## Overview

A web application that serves as both a drink menu and recipe book. Visitors browse drinks that are currently makeable given the ingredients in the cabinet. Each drink links to either inline recipe instructions or an external URL. An admin interface (login-protected) manages ingredients and recipes.

**Tech Stack:**
- Frontend: Angular v21, compiled to static HTML/CSS/JS, served via cPanel
- Backend: Python 3.11.14, REST API running as a Python Application on cPanel
- Database: MariaDB 10.6.24
- Public_Pages: responsive for iPad and smartphone, portrait and landscape
- Admin_Pages: responsive for iPad and laptop only (no smartphone layout)

The frontend communicates with the backend exclusively via a JSON REST API. The backend enforces all data integrity rules. The frontend handles display logic, client-side filtering/sorting, and form validation.

---

## Architecture

```mermaid
graph TD
    Visitor["Visitor (iPad or smartphone browser)"]
    Admin["Admin (iPad or laptop browser)"]
    Angular["Angular v21 SPA\n(Static HTML/CSS/JS on cPanel)"]
    Interceptor["Mock_Interceptor\n(HTTP interceptor)"]
    Mock["Mock_Backend\n(localStorage-backed, local testing only)"]
    API["Python 3.11.14 REST API\n(cPanel Python Application)"]
    DB["MariaDB 10.6.24"]

    Visitor --> Angular
    Admin --> Angular
    Angular -->|"API_Request"| Interceptor
    Interceptor -->|"mock flag enabled"| Mock
    Interceptor -->|"mock flag disabled (production)"| API
    API --> DB
```

**Key architectural decisions:**

- Sorting and ingredient-based filtering of the drink list (not the ingredient list) are performed client-side on the already-filtered API response (API filters to cabinet-available drinks/ingredients only).
- The user can only filter on ingredients that are currently in the cabinet.
- Session tokens are stored in the browser's `localStorage` and sent as `Authorization: Bearer <token>` headers on admin requests.
- Alcohol percentage is stored as an integer (0–1000) in the database and divided by 10 for display in the Frontend (e.g., 150 → 15.0%).
- Images are stored as URL strings only; no file upload is supported.
- Public_Pages adapt their layout to the Viewport classification (Phone_Portrait, Phone_Landscape, Tablet) computed in the browser from width and orientation. Column counts are chosen per classification (see Responsive Layout). The API is unaffected because layout is purely presentational.
- All visual styling is driven by a token-based theming system: a single Theme file defines CSS custom properties on `:root`, and components consume only those variables. Publishing an event theme means duplicating the Theme file, adjusting token values (and optionally decorative asset URLs), rebuilding, and redeploying — with no component, service, or API changes. This keeps the retheming effort within an hour.
- Favorites are pinned client-side: the API returns an `is_favorite` flag on every drink, and the drink menu partitions the list into Favorite and non-Favorite groups, sorts each group by the active sort, and concatenates the Favorite group first. Sorting therefore never displaces a Favorite Drink from the pinned top section, and no server-side ordering logic is needed.
- Local testing uses a Mock_Backend inside the Frontend. A single `mockBackend` boolean in the Environment_File decides whether the Mock_Interceptor routes API requests to the mock or forwards them to the real API. The production Environment_File sets it to `false`, and a `fileReplacements` entry in the production build configuration swaps the file in. Mock handler modules are loaded lazily, only when the flag is enabled.
- Each Mock_Handler lives in the same module as the service that calls its endpoint (for example `drink.service.mock.ts` beside `drink.service.ts`). The mock store, which holds the drinks, ingredients, and sessions persisted in localStorage, is shared, so cabinet toggles affect the mock drink list the same way they affect the real API.
- The Favorite icon (default star) and every other icon in the Frontend are rendered from FontAwesome 7 Free (`@fortawesome/fontawesome-free`), whose CSS/webfont ships inside the static bundle. Theme icon tokens hold FontAwesome 7 Free icon identifiers (for example `fa-regular fa-star`), so any free icon — such as the New Year's Eve Theme's `fa-solid fa-champagne-glasses` — can be selected by editing token values alone, with no additional icon assets or component changes.

---

## Responsive Layout (Requirement 15)

Public_Pages choose one of three viewport classifications. The classification is computed in the browser from the viewport width and orientation.

| Classification | Condition | Drink list columns | Recipe detail (`/drink/:id`) |
|----------------|-----------|--------------------|------------------------------|
| Phone_Portrait | portrait, width < 576 CSS px | 1 | single column (15.9) |
| Phone_Landscape | landscape, width < 768 CSS px; or portrait, width 576–767 CSS px | 2 | default layout |
| Tablet | width ≥ 768 CSS px | 3 | default layout |

**Implementation approach:**
- `ViewportService` (`layout/viewport.service.ts`) exposes a signal with the current classification. It listens to `matchMedia` change events for the three conditions, which fire on both resize and orientation change. It does not poll.
- Column counts are Theme tokens (`--grid-columns-phone-portrait: 1`, `--grid-columns-phone-landscape: 2`, `--grid-columns-tablet: 3`), so the column plan can be tuned by token edits alone. The user chose these counts "for now", so they are expected to change.
- Breakpoints (576 px and 768 px) are literal values inside `styles/layout.css` media queries. Media query literals are not color, font, or spacing values, so the hard-coded styling check (Requirement 11.5) allows them only in `layout.css`.
- `DrinkMenuComponent` reads the signal to choose its column count. Sort and filter state lives in the component and is not reset when the layout reflows (15.6).
- Touch targets: sort, filter, and navigation controls on Public_Pages get a minimum size of 44 by 44 CSS px through a shared control style that uses spacing tokens (15.8).
- Horizontal overflow is prevented by the grid and by wrapping long drink names within the card (15.7).
- Admin_Pages do not use the classification and keep the iPad and laptop layout.

Layout is visual and configuration-driven, so Requirement 15 is verified with example-based browser viewport tests (see Testing Strategy), not property-based tests.

---

## Components and Interfaces

### Frontend (Angular v21)

**Routes:**
- `/` — Drink menu (public)
- `/drink/:id` — Inline recipe detail (public)
- `/admin/login` — Admin login page
- `/admin/ingredients` — Ingredient management (auth-guarded)
- `/admin/recipes` — Recipe list management (auth-guarded)
- `/admin/recipes/new` — Add new recipe (auth-guarded)
- `/admin/recipes/:id/edit` — Edit recipe (auth-guarded)

**Components:**
- `DrinkMenuComponent` — Displays the filterable/sortable drink grid, pinned Favorite section first
- `DrinkCardComponent` — Single drink card (name, image, ABV, icon for Favorite Drinks)
- `RecipeDetailComponent` — Inline recipe detail view
- `LoginComponent` — Admin login form
- `IngredientManagerComponent` — Toggle cabinet status, add ingredients
- `RecipeManagerComponent` — List all drinks, edit/delete
- `RecipeFormComponent` — Shared form for add/edit (inline or link type), including the Favorite toggle

**Services:**
- `DrinkService` — `GET /drinks`, `GET /drinks/:id`
- `IngredientService` — `GET /ingredients`
- `IngredientAdminService` - `GET /admin/ingredients`, `POST /admin/ingredients`, `PATCH /admin/ingredients/:id`
- `RecipeAdminService` — `GET /admin/drinks`, `POST /admin/drinks`, `PUT /admin/drinks/:id`, `DELETE /admin/drinks/:id`
- `AuthService` — `POST /auth/login`, `POST /auth/logout`, token storage
- `AuthGuard` — Redirects unauthenticated users to `/admin/login`
- `ViewportService` — Exposes the current viewport classification (Phone_Portrait, Phone_Landscape, Tablet) from `matchMedia` conditions (Requirement 15.1)

**Component file convention:**
- Every component uses a separate `.html` template file referenced with `templateUrl`. Inline `template:` in component `.ts` files is not allowed.
- Each component's template lives beside its `.ts` file with the same base name (for example `app.ts` uses `app.html`, and `error-notification.component.ts` uses `error-notification.component.html`).
- Every component keeps its styles in a separate `.scss` file referenced with `styleUrl`. Inline `styles:` in component `.ts` files is not allowed.
- Each component's stylesheet lives beside its `.ts` file with the same base name (for example `error-notification.component.ts` uses `error-notification.component.scss`).

**Model file convention:**
- Every data model (interface or type describing an API payload or stored shape) lives in its own `.ts` file under a `models/` folder beside the feature that uses it. Declaring models inside service, component, or store `.ts` files is not allowed.
- Each model file is named in kebab-case after the model, and the file exports exactly that model (for example `auth/models/login-response.ts` exports `LoginResponse`, and `core/mock-backend/models/mock-data.ts` exports `MockData`).
- Consumers import models with `import type` (or a regular import) from the `models/` file.

**Theming:**
- `styles/themes/theme-default.css` — canonical Theme defining the full set of CSS custom properties on `:root` (colors, typography, spacing, decorative imagery, and icons), for example `--color-primary`, `--color-background`, `--color-surface`, `--font-display`, `--spacing-card`, `--decor-background-image`, and `--icon-favorite` whose value is a FontAwesome 7 Free icon identifier defaulting to `fa-regular fa-star`.
- `styles/themes/theme-new-years-eve.css` — the New Year's Eve event Theme that redefines every token in the canonical set with event-specific values, including an event-specific `--icon-favorite` (`fa-solid fa-champagne-glasses`).
- Controls panel token: `--controls-background` (color). `DrinkMenuComponent` wraps the Ingredients filter and the ABV sort inside the existing `.drink-menu__controls` element, which is the one shared panel and uses `background: var(--controls-background)` with `--spacing-card` padding. The default Theme sets `transparent` (panel looks unchanged, no toggle needed); the New Year's Eve Theme sets the same value as its `--color-surface`, the Drink card color. A Theme turns the background off by setting `transparent`. No markup structure or component logic changes (Requirement 11.6, 11.7).
- The active Theme is selected by a single import in the global stylesheet; component styles reference tokens only (`color: var(--color-primary)`) and never hard-code color, font, or spacing values.
- Icon tokens are consumed by a small icon directive/component that maps the token's FontAwesome 7 Free identifier to the corresponding `fa-solid` markup, so component templates reference only the token and any free icon can be swapped by Theme edits.
- Retheming runbook (kept in the repository alongside the themes): duplicate the canonical Theme file, override token values, optionally point `--decor-*` tokens at event asset URLs, build, and deploy the static bundle.

### Backend (Python REST API)

**Endpoints:**

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/drinks` | No | List drinks available from cabinet, including favorite status |
| GET | `/drinks/:id` | No | Get single drink with recipe |
| GET | `/ingredients` | No | List all ingredients currently in cabinet |
| POST | `/auth/login` | No | Authenticate admin |
| POST | `/auth/logout` | Yes | Invalidate session token |
| GET | `/admin/ingredients` | Yes | List all ingredients with cabinet status |
| POST | `/admin/ingredients` | Yes | Add new ingredient |
| PATCH | `/admin/ingredients/:id` | Yes | Toggle cabinet status |
| GET | `/admin/drinks` | Yes | List all drinks regardless of ingredient availability |
| POST | `/admin/drinks` | Yes | Create drink + recipe (accepts `is_favorite`) |
| PUT | `/admin/drinks/:id` | Yes | Update drink + recipe (accepts `is_favorite`) |
| DELETE | `/admin/drinks/:id` | Yes | Delete drink + recipe |

**Middleware:**
- Auth middleware validates `Authorization: Bearer <token>` on all `/admin/*` routes and returns 401 if missing or invalid.

### Mock Backend (Local Testing Only)

**Environment configuration:**
- `src/environments/environment.ts` (local development): `apiBaseUrl`, `mockBackend: true`, and `mockAdmin: { username, password }`. The local file is never exposed publicly, so plain values are acceptable here.
- `src/environments/environment.production.ts` (production): `apiBaseUrl` set to the cPanel API URL and `mockBackend: false`. It contains no mock credentials. Production admin credentials stay with the API, as they are today.
- `angular.json` production configuration uses `fileReplacements` to swap `environment.ts` for `environment.production.ts`.

**Mock_Interceptor** (`mock-backend/mock-backend.interceptor.ts`):
- Registered with `provideHttpClient(withInterceptors([...]))`. The interceptor factory returns an empty interceptor list when `mockBackend` is `false`, so production requests are never altered (Requirement 14.3).
- When `mockBackend` is `true`, it checks each request whose URL starts with `apiBaseUrl`. If the method and path (with the base URL removed) match a Mock_Handler, it passes the request to the Mock_Backend router. Otherwise it forwards the request to the network unchanged (Requirement 14.5). Requests to other origins, such as the FontAwesome webfonts, are also passed through unchanged.

**Mock_Backend router** (`mock-backend/mock-backend.router.ts`):
- Holds an ordered list of Mock_Handlers. Each entry is `{ method, pattern, handler }`, where `pattern` supports `:id` path parameters (for example `/admin/drinks/:id`).
- Returns an `HttpResponse` built by the matched handler. It never calls `next.handle()` for a matched request (Requirement 14.2).
- Unmatched API requests never reach the router; the interceptor forwards them to the network (Requirement 14.5).

**Mock store** (`mock-backend/mock-store.ts`):
- Arrays of drinks, ingredients (with `in_cabinet`), drink ingredient links, recipes, and sessions in the same JSON shapes as the API (see API JSON Shapes).
- Persisted as one JSON document under a single localStorage key. Writes update the stored document, so data survives page reloads (Requirement 14.6). When the key is absent, the store creates a usable blank object. Clearing the key in browser storage resets the mock.
- Admin login checks the username and password against `mockAdmin` from the environment file. A successful login creates a static mock session token `mock-session`, which is checked against in every admin mock handler.

**Mock_Handler placement (Requirement 14.8):**

| Service (module) | Mock_Handler module | Endpoints mocked |
|------------------|---------------------|------------------|
| `AuthService` (`auth/auth.service.ts`) | `auth/auth.service.mock.ts` | `POST /auth/login`, `POST /auth/logout` |
| `DrinkService` (`drinks/drink.service.ts`) | `drinks/drink.service.mock.ts` | `GET /drinks`, `GET /drinks/:id` |
| `IngredientService` (`ingredients/ingredient.service.ts`) | `ingredients/ingredient.service.mock.ts` | `GET /ingredients` |
| `IngredientAdminService` (`admin/ingredient-admin.service.ts`) | `admin/ingredient-admin.service.mock.ts` | `GET`, `POST /admin/ingredients`, `PATCH /admin/ingredients/:id` |
| `RecipeAdminService` (`admin/recipe-admin.service.ts`) | `admin/recipe-admin.service.mock.ts` | `GET /admin/drinks`, `POST /admin/drinks`, `PUT /admin/drinks/:id`, `DELETE /admin/drinks/:id` |

Each service module exports its `mockHandlers` array. The router collects these arrays only inside the mock-enabled branch, so production builds never reference them.

**Production behavior:** Production behavior depends only on the `mockBackend` flag (Requirements 14.3 and 14.9). The mock code may remain in the production bundle, but it is never invoked while the flag is `false`.

---

## Data Models

### Database Schema

```sql
CREATE TABLE ingredients (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(255) NOT NULL UNIQUE,
    in_cabinet  BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE drinks (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    name            VARCHAR(255) NOT NULL,
    image_url       VARCHAR(2048),
    abv             INT NOT NULL,          -- stored as 0-1000 (divide by 10 for display)
    is_favorite     BOOLEAN NOT NULL DEFAULT FALSE,  -- admin-flagged event highlight
    recipe_type     ENUM('inline','link') NOT NULL
);

CREATE TABLE drink_ingredients (
    drink_id        INT NOT NULL,
    ingredient_id   INT NOT NULL,
    PRIMARY KEY (drink_id, ingredient_id),
    FOREIGN KEY (drink_id) REFERENCES drinks(id) ON DELETE CASCADE,
    FOREIGN KEY (ingredient_id) REFERENCES ingredients(id) ON DELETE CASCADE
);

CREATE TABLE recipes (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    drink_id        INT NOT NULL UNIQUE,
    instructions    TEXT,                  -- populated for inline type
    url             VARCHAR(2048),         -- populated for link type
    FOREIGN KEY (drink_id) REFERENCES drinks(id) ON DELETE CASCADE
);

CREATE TABLE admins (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    username        VARCHAR(255) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL  -- bcrypt hash
);

CREATE TABLE sessions (
    token       VARCHAR(255) PRIMARY KEY,
    admin_id    INT NOT NULL,
    created_at  DATETIME NOT NULL,
    expires_at  DATETIME NOT NULL,
    FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE CASCADE
);
```

### API JSON Shapes

**Drink (list item):**
```json
{
  "id": 1,
  "name": "Margarita",
  "image_url": "https://example.com/margarita.jpg",
  "abv": 150,
  "is_favorite": true,
  "recipe_type": "inline",
  "ingredients": ["Tequila", "Triple Sec", "Lime Juice"],
  "url": null
}
```

**Drink (detail):**
```json
{
  "id": 1,
  "name": "Margarita",
  "image_url": "https://example.com/margarita.jpg",
  "abv": 150,
  "is_favorite": true,
  "recipe_type": "inline",
  "ingredients": ["Tequila", "Triple Sec", "Lime Juice"],
  "instructions": "Combine ingredients...\nShake well.",
  "url": null
}
```

**Ingredient:**
```json
{
  "id": 1,
  "name": "Tequila",
  "in_cabinet": true
}
```

**Session token response:**
```json
{
  "token": "abc123..."
}
```

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Cabinet filtering correctness

*For any* set of drinks in the database and any cabinet configuration, the `GET /drinks` endpoint should return only drinks for which every associated ingredient has `in_cabinet = true`.

**Validates: Requirements 1.2**

---

### Property 2: Drink card renders required fields

*For any* drink object returned by the API, the rendered drink card component should display the drink's name, an image element (either the stored URL or a placeholder), and the alcohol percentage.

**Validates: Requirements 1.3, 1.4**

---

### Property 3: Ingredient filter correctness

*For any* list of drinks and any non-empty selection of filter ingredients, the client-side filter function should return only drinks whose ingredient list contains every selected ingredient.

**Validates: Requirements 2.2**

---

### Property 4: Inline recipe detail renders all fields

*For any* drink with an inline recipe, the recipe detail page component should display the drink name, image, alcohol percentage, ingredient list, and text instructions.

**Validates: Requirements 3.1**

---

### Property 5: Newline rendering in instructions

*For any* instructions string containing one or more `\n` characters, the rendered output in the recipe detail component should present visual line breaks at each newline position.

**Validates: Requirements 3.2**

---

### Property 6: Recipe type round-trip

*For any* drink created with a given recipe type (`inline` or `link`), the `GET /drinks/:id` response should include a `recipe_type` field whose value matches the type used at creation.

**Validates: Requirements 3.4**

---

### Property 7: Auth guard covers all admin routes

*For any* admin route in the application, if no valid session token is present in storage, the Angular AuthGuard should redirect the user to `/admin/login` rather than rendering the admin component.

**Validates: Requirements 4.4**

---

### Property 8: API rejects unauthenticated admin requests

*For any* admin API endpoint (`/admin/*`), a request that omits a valid `Authorization: Bearer <token>` header should receive a 401 response regardless of the request body or method.

**Validates: Requirements 4.6**

---

### Property 9: Ingredient list renders with cabinet status

*For any* list of ingredients returned by the admin API, the ingredient management component should render every ingredient with its correct `in_cabinet` status displayed.

**Validates: Requirements 5.1**

---

### Property 10: Cabinet toggle round-trip

*For any* ingredient, calling `PATCH /admin/ingredients/:id` to toggle its `in_cabinet` status should result in the stored value being the logical opposite of its previous value.

**Validates: Requirements 5.2**

---

### Property 11: Add ingredient round-trip

*For any* valid unique ingredient name, after `POST /admin/ingredients` succeeds, the ingredient should appear in the list returned by `GET /admin/ingredients`.

**Validates: Requirements 5.3**

---

### Property 12: Inline drink creation round-trip

*For any* valid inline drink payload (name, ABV, at least one ingredient, instructions), after `POST /admin/drinks` succeeds, `GET /drinks/:id` should return a drink with matching name, ABV, recipe type `inline`, and instructions.

**Validates: Requirements 6.2**

---

### Property 13: Required field validation on recipe forms

*For any* recipe form submission (inline or link type) that omits at least one required field (name, ABV, ingredients, or type-specific content), the Angular form should be in an invalid state and no HTTP request should be dispatched to the API.

**Validates: Requirements 6.3, 7.3**

---

### Property 14: Link drink creation round-trip

*For any* valid link drink payload (name, ABV, at least one ingredient, URL), after `POST /admin/drinks` succeeds, `GET /drinks/:id` should return a drink with matching name, ABV, recipe type `link`, and URL, regardless of cabinet status of its ingredients.

**Validates: Requirements 7.2**

---

### Property 15: Admin recipe list shows all drinks

*For any* set of drinks in the database regardless of cabinet ingredient availability, the `GET /admin/drinks` endpoint (or equivalent) should return all drinks, and the recipe management component should render all of them.

**Validates: Requirements 8.1**

---

### Property 16: Edit form pre-population

*For any* existing drink, loading the edit form for that drink should result in every form field being pre-populated with the drink's current stored values.

**Validates: Requirements 8.2**

---

### Property 17: Edit drink round-trip

*For any* valid edit payload for an existing drink, after `PUT /admin/drinks/:id` succeeds, `GET /drinks/:id` should return the updated values.

**Validates: Requirements 8.3**

---

### Property 18: Delete drink removes record

*For any* existing drink, after `DELETE /admin/drinks/:id` succeeds, `GET /drinks/:id` should return a 404 response, and the drink should not appear in any drink listing.

**Validates: Requirements 8.4**

---

### Property 19: Image URL round-trip

*For any* image URL string provided when creating or editing a drink, the API should return that exact URL string in the drink's `image_url` field.

**Validates: Requirements 9.2**

---

### Property 20: API required field enforcement

*For any* request to create or update a drink that omits drink name, alcohol percentage, recipe type, or all ingredients, the API should return a 400 response with a non-empty error message.

**Validates: Requirements 10.1, 10.2**

---

### Property 21: ABV storage and display transformation

*For any* integer ABV value N in the range [0, 1000], a drink created with that value should be returned by the API with `abv` equal to N (raw), and any value outside [0, 1000] should result in a 400 response.

**Validates: Requirements 10.3, 10.4**

---

### Property 22: Favorite pinning and group sorting

*For any* list of drinks with arbitrary favorite flags and any active sort (default order, ABV ascending, or ABV descending), the ordered list produced by the drink menu's ordering function should contain every Favorite Drink before any non-Favorite Drink, and within the Favorite group and within the non-Favorite group the drinks should appear in the selected sort order.

**Validates: Requirements 12.1, 12.2**

---

### Property 23: Favorite flag round-trip

*For any* drink created or updated with a given favorite status through `POST /admin/drinks` or `PUT /admin/drinks/:id`, the responses of `GET /drinks` and `GET /drinks/:id` should include an `is_favorite` value matching the stored status, and toggling the status through an update should invert the previously stored value.

**Validates: Requirements 12.5, 12.6**

---

### Property 24: Mock routing intercepts every mocked API request

*For any* API request that has a path that matches a registered Mock_Handler (with any HTTP method or body) issued while the Mock_Backend flag is enabled, the Mock_Interceptor should answer the request through the Mock_Backend and should not forward it to the FastAPI backend.

**Validates: Requirements 14.2**

---

### Property 25: Disabled mock passes requests through unchanged

*For any* HTTP request (API or non-API, any method, any body) issued while the Mock_Backend flag is disabled, the Mock_Interceptor should forward the request to the next handler with its method, URL, headers, and body unchanged, and no Mock_Handler should be invoked.

**Validates: Requirements 14.3**

---

### Property 26: Mock write-then-read consistency

*For any* valid drink create or update payload, or any ingredient cabinet toggle, sent to the Mock_Backend, a subsequent read of the affected resource (`GET /drinks/:id`, `GET /admin/drinks`, or `GET /admin/ingredients`) should return the written values, including after the page is reloaded.

**Validates: Requirements 14.6**

---

### Property 27: Mock admin routes require a Bearer token

*For any* request to an `/admin/*` path with a method and body, and with no `Authorization: Bearer` header or with a token not present in the mock sessions, the Mock_Backend should return a 401 response and should not change any mock data.

**Validates: Requirements 14.7**

---

Requirement 11 (Event-Themed UI Retheming), Requirement 13 (Standardized Icon Set), and the rendering criteria of Requirement 12 (12.3 star icon display, 12.4 Theme-token Favorite icon) are intentionally excluded from the property list above. Theming and icon rendering are configuration-driven UI styling, so they are covered by the example-based and static theming tests described in the Testing Strategy section (theme completeness, no hard-coded styling, FontAwesome-only icon compliance, icon token semantics, theme swap isolation, and star-icon component rendering).

---

## Error Handling

### API Error Responses

| Scenario | HTTP Status | Response Body |
|----------|-------------|---------------|
| Missing required field on create/update | 400 | `{"error": "<field> is required"}` |
| ABV out of range | 400 | `{"error": "abv must be between 0 and 1000"}` |
| Duplicate ingredient name | 409 | `{"error": "Ingredient already exists"}` |
| Invalid/missing auth token | 401 | `{"error": "Unauthorized"}` |
| Resource not found | 404 | `{"error": "Not found"}` |
| Malformed request body | 400 | `{"error": "Invalid request"}` |

### Frontend Error Handling

- Form validation errors are shown inline next to the relevant field before submission.
- API errors (4xx/5xx) are caught in Angular services and surfaced via a shared error notification component.
- If the drink list API call fails on page load, the frontend displays a generic "Unable to load drinks" message.
- If a drink detail API call fails (e.g., 404), the frontend navigates back to the menu with an error toast.
- Auth errors (401) from any admin API call trigger automatic logout and redirect to `/admin/login`.

### Session Expiry

- Sessions have a server-side expiry. The API returns 401 for expired tokens.
- The frontend treats any 401 on an admin request as a session expiry and redirects to login.

---

## Testing Strategy

### Dual Testing Approach

Both unit tests and property-based tests are required. They are complementary:
- Unit tests cover specific examples, integration points, and error conditions.
- Property-based tests verify universal correctness across randomized inputs.

### Frontend Testing (Angular)

**Unit tests** (Jest):
- `DrinkMenuComponent`: loads drinks on init, renders empty state message when list is empty.
- `LoginComponent`: shows error message on 401 response, stores token on success.
- `AuthGuard`: redirects to `/admin/login` when no token present.
- `RecipeDetailComponent`: navigates to external URL for link-type drinks.
- `RecipeFormComponent`: does not call API when form is invalid, pre-populates and submits the Favorite toggle.
- `DrinkCardComponent`: renders the star icon from the Theme's FontAwesome 7 Free icon token when `is_favorite` is true and omits it otherwise.
- Theming (Requirement 11 is validated with example-based and static tests rather than property-based tests, because Theme switching is configuration-driven UI styling):
  - Theme completeness: each shipped Theme file (`theme-default.css`, `theme-new-years-eve.css`) defines a value for every token in the canonical token list, so swapping Themes never leaves a token unresolved.
  - No hard-coded styling: a static check over all component style files fails if it finds literal color, font, or spacing values outside the Theme files (Requirement 11.5).
  - Icon token semantics: each shipped Theme's icon tokens resolve to valid FontAwesome 7 Free icon identifiers, and overriding `--icon-favorite` in the event Theme changes the rendered icon with no component changes (Requirement 13.2, 13.4).
  - Theme swap isolation: changing only the Theme import leaves all component/service unit tests passing, demonstrating unchanged functional behavior (Requirement 11.4).
- Mock backend (Requirement 14):
  - Interceptor unit tests: each mocked service's example tests check status codes and JSON shapes against the API contract (14.4).
  - Admin auth example: `/admin/*` with no token (or a token other than `mock-session`) returns 401 (covered by Property 27 for generated cases).
  - Co-location static check: each service that calls an endpoint has a sibling `*.mock.ts` exporting its Mock_Handlers, and the router references only those exports (14.8).
  - Environment check: the production Environment_File sets `mockBackend` to `false` and the production build configuration uses the `fileReplacements` entry (14.1, 14.9).
  - Persistence: writes survive re-initializing the store from localStorage, and clearing the stored key creates a valid blank object (14.6). Admin login accepts only the `mockAdmin` credentials from the environment file (14.7).

- Responsive layout (Requirement 15), example-based:
  - `ViewportService` unit tests at boundary widths: 575 and 576 px in portrait, 767 and 768 px in landscape, plus portrait 767 px and 768 px. Each case checks the classification.
  - Browser viewport tests (Playwright) run at a Phone_Portrait size (390 by 700), a Phone_Landscape size (700 by 390), and an iPad size (1024 by 1366, Tablet). Each test checks the drink list column count, the absence of horizontal scrolling (`document.documentElement.scrollWidth` ≤ `clientWidth`), and that every control has a bounding box of at least 44 by 44 px.
  - Rotation test: change the viewport from 390 by 700 to 700 by 390 with a sort and a filter applied. The test checks the column count changes to 2 and the sort and filter selections remain.
  - Recipe detail test: at 390 by 700, the ingredient list and instructions stack in one column.

**Property-based tests** (fast-check):
- Minimum 100 iterations per property test.
- Each test is tagged with a comment: `// Feature: drink-menu-recipe-book, Property <N>: <property_text>`

| Property | Test Description |
|----------|-----------------|
| Property 2 | For any generated drink object, DrinkCardComponent renders name, image element, and ABV |
| Property 3 | For any drink list and ingredient filter selection, client-side filter returns only drinks containing all selected ingredients |
| Property 4 | For any inline drink, RecipeDetailComponent renders all required fields |
| Property 5 | For any instructions string with `\n`, rendered output contains visual line breaks |
| Property 7 | For any admin route, AuthGuard redirects to login when token is absent |
| Property 9 | For any ingredient list, IngredientManagerComponent renders all items with correct cabinet status |
| Property 13 | For any recipe form with a missing required field, form is invalid and no HTTP call is made |
| Property 16 | For any drink, edit form fields are pre-populated with current drink values |
| Property 22 | For any drink list, favorite flags, and sort selection, favorites come first and each group is sorted internally by the selected order |
| Property 24 | For any API request with mock enabled and the path mocked, the interceptor answers via the Mock_Backend and never calls the HTTP backend |
| Property 25 | For any HTTP request with mock disabled, the interceptor forwards it unchanged and invokes no Mock_Handler |
| Property 26 | For any valid drink or cabinet write sent to the mock, the following read, including after a page reload, returns the written values |
| Property 27 | For any `/admin/*` request without a valid mock session token, the mock returns 401 and leaves mock data unchanged |

### Backend Testing (Python — pytest + hypothesis)

**Unit tests** (pytest):
- Login endpoint returns token on valid credentials, 401 on invalid.
- Logout endpoint invalidates token.
- Duplicate ingredient name returns 409.
- Missing auth header returns 401 on all `/admin/*` routes.
- Edit/delete non-existent drink returns 404.

**Property-based tests** (Hypothesis):
- Minimum 100 iterations per property test (configured via `@settings(max_examples=100)`).
- Each test is tagged: `# Feature: drink-menu-recipe-book, Property <N>: <property_text>`

| Property | Test Description |
|----------|-----------------|
| Property 1 | For any drinks/cabinet state, GET /drinks returns only fully-available drinks |
| Property 6 | For any drink, recipe_type round-trips through create → retrieve |
| Property 8 | For any admin endpoint, request without valid token returns 401 |
| Property 10 | For any ingredient, PATCH toggle results in opposite in_cabinet value |
| Property 11 | For any unique ingredient name, POST then GET includes the new ingredient |
| Property 12 | For any valid inline drink, POST then GET returns matching fields |
| Property 14 | For any valid link drink, POST then GET returns matching fields |
| Property 15 | For any drinks in DB, admin drink list returns all regardless of cabinet state |
| Property 17 | For any valid edit payload, PUT then GET returns updated values |
| Property 18 | For any drink, DELETE then GET returns 404 |
| Property 19 | For any image URL string, stored URL round-trips through create → retrieve |
| Property 20 | For any request missing a required field, API returns 400 with error message |
| Property 21 | For any ABV in [0,1000], stored as N, returned as N; outside range returns 400 |
| Property 23 | For any favorite status on create or update, GET returns the matching `is_favorite`; toggling inverts the stored value |
