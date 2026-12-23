# Requirements Document

## Introduction

An online drink menu and recipe book web application. The system allows any visitor to browse drinks that can currently be made with the ingredients available in the cabinet, with filtering and sorting capabilities. Each drink links to either inline recipe instructions or an external URL. An admin interface (login-protected) allows management of ingredients and recipes.

The frontend is built with Angular v21 compiled to static HTML/CSS/JS, served via cPanel. The backend is a Python 3.11.14 application running as a Python Application on cPanel, backed by a MariaDB 10.6.24 database. The Public_Pages (the drink menu and recipe detail pages) are designed for iPad and smartphone use in both portrait and landscape orientation. The Admin_Pages are designed for iPad and laptop use and do not need smartphone layouts.

The Frontend's visual styling is centralized in theme tokens so the UI can be rethemed for specific events (for example, a Christmas or New Year's Eve menu) by editing token values only, allowing a themed update to be published in under one hour of work without backend or component-logic changes. The first shipped event Theme is a New Year's Eve Theme, matching the first event after deployment.

All icons rendered by the Frontend, including the Favorite star icon, come from the FontAwesome 7 Free icon set, so event Themes can select any available icon through token changes alone.

For local testing without the real API, the Frontend includes a Mock_Backend that answers API requests from data persisted in browser localStorage. A feature flag and mock admin credentials in the local environment configuration control it. The flag is disabled in production builds.

## Glossary

- **System**: The drink menu and recipe book web application as a whole
- **Frontend**: The Angular v21 static web application
- **API**: The Python 3.11.14 backend REST API
- **Database**: The MariaDB 10.6.24 relational database
- **Drink**: A named beverage with associated metadata (name, image URL, alcohol percentage, ingredients, recipe)
- **Recipe**: The instructions or external link associated with a Drink
- **Inline_Recipe**: A recipe stored as text instructions within the system
- **Link_Recipe**: A recipe stored as an external URL that redirects the user
- **Ingredient**: A named item that may be present in the cabinet
- **Cabinet**: The current collection of Ingredients available for making drinks
- **Admin**: An authenticated user with permission to manage Drinks and the Cabinet
- **Visitor**: An unauthenticated user browsing the drink menu
- **Theme**: A named collection of visual styling tokens (colors, typography, spacing, decorative imagery) applied to the Frontend, swappable without changes to component or service code
- **Favorite**: A Drink flagged by an Admin to highlight it for the current event Theme; Favorite Drinks are pinned to the top of the drink list and rendered with a star icon
- **FontAwesome_7_Free**: The free tier of the Font Awesome 7 icon library (npm package `@fortawesome/fontawesome-free`), the sole icon source for the Frontend
- **API_Request**: An HTTP request from the Frontend addressed to the API base URL
- **Environment_File**: An Angular environment configuration file (for example `environment.ts` or the production environment file) that holds build-time settings, including the Mock_Backend flag
- **Mock_Backend**: A local-only stand-in for the API that answers API_Requests inside the Frontend from data persisted in browser localStorage, used for local testing and never enabled in production
- **Mock_Interceptor**: The Angular HTTP interceptor that routes API_Requests to the Mock_Backend when the Mock_Backend flag is enabled
- **Mock_Handler**: A single Mock_Backend route that answers one HTTP method and path combination
- **Public_Page**: A Visitor-facing route: the drink menu at `/` and the inline recipe detail at `/drink/:id`
- **Admin_Page**: Any route under `/admin/*`
- **Phone_Portrait**: A viewport in portrait orientation with a width less than 576 CSS pixels
- **Phone_Landscape**: A viewport in landscape orientation with a width less than 768 CSS pixels. A portrait viewport with a width from 576 to 767 CSS pixels also uses the Phone_Landscape column count (two columns).
- **Tablet**: A viewport with a width of 768 CSS pixels or more

---

## Requirements

### Requirement 1: Browse Available Drinks

**User Story:** As a Visitor, I want to see all drinks I can currently make, so that I know what is available with the ingredients on hand.

#### Acceptance Criteria

1. WHEN the Visitor loads the drink menu page, THE Frontend SHALL request the list of Drinks from the API filtered to only those whose required Ingredients are all present in the Cabinet.
2. THE API SHALL return only Drinks for which every associated Ingredient exists in the Cabinet.
3. WHEN the drink list is returned, THE Frontend SHALL display each Drink with its name, image preview, and alcohol percentage.
4. IF a Drink has no image URL, THEN THE Frontend SHALL display a placeholder image in place of the drink image.

---

### Requirement 2: Sort and Filter Drinks

**User Story:** As a Visitor, I want to sort and filter the drink list, so that I can find drinks that match my preferences.

#### Acceptance Criteria

1. THE Frontend SHALL provide a control to sort the displayed Drink list by alcohol percentage in ascending or descending order.
2. THE Frontend SHALL provide a control to filter the displayed Drink list by one or more Ingredients, showing only Drinks that contain all selected Ingredients.
3. WHEN a sort or filter control is changed, THE Frontend SHALL update the displayed Drink list without a full page reload.
4. WHEN no Drinks match the active filter, THE Frontend SHALL display a message indicating no drinks are available for the selected criteria.

---

### Requirement 3: View Drink Recipe

**User Story:** As a Visitor, I want to view the recipe for a drink, so that I know how to make it.

#### Acceptance Criteria

1. WHEN a Visitor selects a Drink with an Inline_Recipe, THE Frontend SHALL navigate to a recipe detail page displaying the drink name, image, alcohol percentage, ingredient list, and text instructions.
2. THE Frontend SHALL render newline characters in Inline_Recipe instructions as visual line breaks.
3. WHEN a Visitor selects a Drink with a Link_Recipe, THE Frontend SHALL redirect the Visitor's browser to the URL stored for that recipe.
4. THE API SHALL store and return the recipe type (inline or link) for each Drink so the Frontend can determine the correct behavior.

---

### Requirement 4: Admin Authentication

**User Story:** As an Admin, I want to log in to a protected admin area, so that only authorized users can manage drinks and ingredients.

#### Acceptance Criteria

1. THE System SHALL provide a login page accessible at a dedicated admin login route.
2. WHEN an Admin submits valid credentials, THE API SHALL return a session token and THE Frontend SHALL store it for subsequent authenticated requests.
3. WHEN an Admin submits invalid credentials, THE API SHALL return an error response and THE Frontend SHALL display an error message.
4. WHILE an Admin is not authenticated, THE Frontend SHALL redirect any request to admin routes to the login page.
5. WHEN an Admin logs out, THE Frontend SHALL discard the session token and redirect to the login page.
6. THE API SHALL reject any request to admin endpoints that does not include a valid session token with a 401 response.

---

### Requirement 5: Manage Cabinet Ingredients

**User Story:** As an Admin, I want to manage the ingredients currently in my cabinet, so that the drink list reflects what I can actually make.

#### Acceptance Criteria

1. WHEN an authenticated Admin loads the ingredient management page, THE Frontend SHALL display the current list of all Ingredients and their cabinet status.
2. WHEN an authenticated Admin toggles an Ingredient's cabinet status, THE API SHALL update the Cabinet to reflect the change.
3. WHEN an authenticated Admin submits a new Ingredient name, THE API SHALL add the Ingredient to the system and THE Frontend SHALL display it in the ingredient list.
4. IF an Admin submits a new Ingredient with a name that already exists, THEN THE API SHALL return an error and THE Frontend SHALL display a message indicating the Ingredient already exists.

---

### Requirement 6: Add New Recipe — Inline Type

**User Story:** As an Admin, I want to add a new drink with inline instructions, so that Visitors can read the recipe directly on the site.

#### Acceptance Criteria

1. WHEN an authenticated Admin selects the option to add a new recipe with inline instructions, THE Frontend SHALL present a form with fields for drink name, image URL, alcohol percentage, ingredients selection, and text instructions.
2. WHEN the Admin submits the inline recipe form with all required fields populated, THE API SHALL store the new Drink and its Inline_Recipe in the Database.
3. IF the Admin submits the inline recipe form with any required field missing, THEN THE Frontend SHALL display a validation error and SHALL NOT submit the form to the API.
4. THE Frontend SHALL allow the Admin to enter multi-line text instructions using the Enter key to insert newlines.
5. THE Frontend SHALL provide the list of ingredients for the Admin to select from.

---

### Requirement 7: Add New Recipe — Link Type

**User Story:** As an Admin, I want to add a new drink that links to an external recipe, so that I can reference existing recipes without duplicating content.

#### Acceptance Criteria

1. WHEN an authenticated Admin selects the option to add a new recipe via URL import, THE Frontend SHALL present a form with fields for drink name, image URL, alcohol percentage, ingredients selection, and recipe URL.
2. WHEN the Admin submits the link recipe form with all required fields populated, THE API SHALL store the new Drink and its Link_Recipe URL in the Database.
3. IF the Admin submits the link recipe form with any required field missing, THEN THE Frontend SHALL display a validation error and SHALL NOT submit the form to the API.
4. IF the Admin submits the link recipe form with a malformed URL, THEN THE Frontend SHALL display a validation error and SHALL NOT submit the form to the API.
5. THE Frontend SHALL provide the list of ingredients for the Admin to select from.

---

### Requirement 8: Edit and Delete Recipes

**User Story:** As an Admin, I want to edit or delete existing recipes, so that I can keep the drink menu accurate and up to date.

#### Acceptance Criteria

1. WHEN an authenticated Admin loads the recipe management page, THE Frontend SHALL display a list of all Drinks in the system regardless of Cabinet status.
2. WHEN an authenticated Admin selects a Drink to edit, THE Frontend SHALL present a pre-populated form with the Drink's current data.
3. WHEN an authenticated Admin submits an edited Drink form with all required fields populated, THE API SHALL update the Drink record in the Database.
4. WHEN an authenticated Admin confirms deletion of a Drink, THE API SHALL remove the Drink and its associated Recipe from the Database.
5. IF the API returns an error during edit or delete, THEN THE Frontend SHALL display an error message to the Admin.

---

### Requirement 9: Image Handling

**User Story:** As an Admin, I want to associate an image URL with each drink, so that Visitors see a visual preview without the system needing to store image files.

#### Acceptance Criteria

1. THE System SHALL store drink images as URLs only and SHALL NOT provide file upload functionality.
2. WHEN an Admin provides an image URL for a Drink, THE API SHALL store the URL string in the Database.
3. WHEN THE Frontend renders a Drink image, THE Frontend SHALL use the stored URL as the image source.

---

### Requirement 10: API Data Integrity

**User Story:** As a developer, I want the API to enforce data integrity, so that the Database remains consistent.

#### Acceptance Criteria

1. THE API SHALL require drink name, alcohol percentage, recipe type, and at least one Ingredient for every Drink record.
2. IF a request to create or update a Drink omits a required field, THEN THE API SHALL return a 400 response with a descriptive error message.
3. THE API SHALL store alcohol percentage as a numeric value between 0 and 1000 inclusive, and the Frontend SHALL display this value divided by 10.
4. IF a request provides an alcohol percentage outside the range 0 to 1000, THEN THE API SHALL return a 400 response.

---

### Requirement 11: Event-Themed UI Retheming

**User Story:** As an Admin, I want to retheme the entire UI for a specific event by editing Theme tokens only, so that a themed menu update can be published in under one hour of work.

#### Acceptance Criteria

1. THE Frontend SHALL define all visual styling for colors, typography, spacing, and decorative imagery through a centralized Theme consisting of theme tokens, kept separate from component markup, component logic, services, and the API.
2. WHEN Theme token values are modified or a new Theme is defined, THE Frontend SHALL apply the updated visual styling across all public and admin pages without changes to component code, service code, or the API.
3. THE Frontend SHALL ship with a default Theme and a New Year's Eve event Theme that differ only in Theme token values.
4. WHEN a Theme change is deployed, THE Frontend SHALL preserve all existing functional behavior for browsing, sorting, filtering, recipe viewing, and admin management.
5. WHERE component styling is authored, THE Frontend SHALL source all color, font, and spacing values from Theme tokens rather than hard-coded values.
6. THE Frontend SHALL render the Ingredients filter and the ABV sort control together inside one shared panel whose background color is set by a single Theme token, so a Theme can show or hide the panel background by token value alone.
7. WHEN the panel background token is `transparent`, THE Frontend SHALL render the shared panel with no visible background. THE default Theme SHALL set the token to `transparent`, and THE New Year's Eve Theme SHALL set it to the same color as the Drink cards.

---

### Requirement 12: Favorite Drinks for Event Highlighting

**User Story:** As an Admin, I want to favorite certain Drinks so that they appear at the top of the drink list with a star icon, marking them as featured for the current event Theme.

#### Acceptance Criteria

1. WHEN the Visitor loads or interacts with the drink menu page, THE Frontend SHALL display every Favorite Drink before every non-Favorite Drink, regardless of the active sort order.
2. WHEN a sort control is applied, THE Frontend SHALL order Favorite Drinks among themselves and non-Favorite Drinks among themselves according to the selected sort.
3. WHEN a Favorite Drink is displayed in the drink list, THE Frontend SHALL render a star icon adjacent to the Drink's name.
4. WHEN the Theme's Favorite icon token is changed, THE Frontend SHALL display the new icon for Favorite Drinks without changes to component code.
5. WHEN an authenticated Admin toggles a Drink's Favorite status, THE API SHALL update the stored Favorite status and THE Frontend SHALL reflect the updated status in the drink list.
6. THE API SHALL store and return the Favorite status for each Drink so the Frontend can determine icon display and list ordering.

---

### Requirement 13: Standardized Icon Set (FontAwesome 7 Free)

**User Story:** As a Theme author, I want every icon in the Frontend drawn from the FontAwesome 7 Free set, so that retheming can select any event-appropriate icon (such as replacing the Favorite star) through token changes alone.

#### Acceptance Criteria

1. THE Frontend SHALL render every displayed icon, including the Favorite star icon, from the FontAwesome_7_Free icon set.
2. WHERE an icon token is defined in a Theme, THE Frontend SHALL express the token value as a FontAwesome_7_Free icon identifier.
3. THE Frontend SHALL NOT bundle or reference icon assets from any source other than FontAwesome_7_Free.
4. WHEN a Theme changes an icon token value to another FontAwesome_7_Free icon identifier, THE Frontend SHALL render the new icon without changes to component code.

---

### Requirement 14: Local Mock Backend

**User Story:** As a developer, I want the Frontend to run against a mock backend during local testing, so that I can exercise every screen without a running API or database.

#### Acceptance Criteria

1. THE Frontend SHALL read the Mock_Backend enable flag and the mock admin credentials from an Environment_File.
2. WHERE the Mock_Backend flag is enabled, THE Mock_Interceptor SHALL intercept every API_Request whose method and path match a Mock_Handler and route it to the Mock_Backend instead of the network.
3. WHERE the Mock_Backend flag is disabled, THE Mock_Interceptor SHALL pass every HTTP request to the network unchanged.
4. WHEN the Mock_Backend answers an API_Request, THE Mock_Backend SHALL return the status codes and JSON shapes defined for the corresponding API endpoint.
5. IF an API_Request has no Mock_Handler for its method and path, THEN THE Mock_Interceptor SHALL pass the request to the network unchanged.
6. WHILE the Mock_Backend flag is enabled, THE Mock_Backend SHALL persist its data in browser localStorage so that create, update, and cabinet toggle requests are reflected in subsequent reads, including after a page reload, and SHALL create an empty, valid data store when no stored data exists.
7. WHILE the Mock_Backend flag is enabled, THE Mock_Backend SHALL return a 401 response for any `/admin/*` request that does not include a Bearer token issued by logging in with the mock admin credentials from the Environment_File.
8. THE Frontend SHALL implement the Mock_Handler for each API endpoint in the same source module as the service that calls that endpoint.
9. WHEN a production build is created, THE Frontend SHALL use the production Environment_File in which the Mock_Backend flag is disabled.

---

### Requirement 15: Responsive Public Layout

**User Story:** As a Visitor, I want the drink menu and recipe pages to work on my smartphone in portrait or landscape orientation as well as on my iPad, so that I can browse drinks on whatever device I have.

#### Acceptance Criteria

1. THE Frontend SHALL classify the current viewport as Phone_Portrait, Phone_Landscape, or Tablet using the width and orientation thresholds defined in the Glossary.
2. WHILE the viewport is Phone_Portrait, THE Frontend SHALL display the drink list on the Public_Page in one column.
3. WHILE the viewport is Phone_Landscape, THE Frontend SHALL display the drink list on the Public_Page in two columns.
4. WHILE the viewport is Tablet, THE Frontend SHALL display the drink list on the Public_Page in three columns.
5. WHEN the viewport changes orientation or width, THE Frontend SHALL reflow the Public_Page to the column count for the new viewport classification.
6. WHEN the viewport changes orientation or width, THE Frontend SHALL retain the active sort and filter selections.
7. THE Frontend SHALL render every Public_Page without horizontal scrolling in every viewport classification.
8. THE Frontend SHALL render every sort, filter, and navigation control on Public_Pages as a touch target at least 44 by 44 CSS pixels.
9. WHILE the viewport is Phone_Portrait, THE Frontend SHALL display the ingredient list and text instructions of the recipe detail page in a single column.

---
