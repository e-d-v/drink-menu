"""Drink Menu & Recipe Book — FastAPI application."""

import os
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from db import get_connection

# Session lifetime in hours
SESSION_HOURS = int(os.environ.get("SESSION_HOURS", "24"))

app = FastAPI(title="Drink Menu & Recipe Book API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def _get_admin_by_username(cursor, username: str):
    """Return the admin row for *username*, or None if not found."""
    cursor.execute(
        "SELECT id, username, password_hash FROM admins WHERE username = %s",
        (username,),
    )
    return cursor.fetchone()


def _create_session(cursor, admin_id: int) -> tuple[str, datetime]:
    """Insert a new session row and return (token, expires_at)."""
    token = secrets.token_hex(32)
    now = datetime.now(timezone.utc).replace(tzinfo=None)  # store as naive UTC
    expires_at = now + timedelta(hours=SESSION_HOURS)
    cursor.execute(
        """
        INSERT INTO sessions (token, admin_id, created_at, expires_at)
        VALUES (%s, %s, %s, %s)
        """,
        (token, admin_id, now, expires_at),
    )
    return token, expires_at


def _require_auth(request: Request):
    """Validate the Authorization: Bearer <token> header against the sessions table.

    Returns None on success (valid, non-expired token).
    Returns a 401 JSONResponse if the header is missing, malformed, token not
    found, or the session has expired.

    Requirements: 4.6
    """
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})

    token = auth_header[len("Bearer "):]
    if not token:
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})

    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT token, expires_at FROM sessions WHERE token = %s",
            (token,),
        )
        session = cursor.fetchone()
        cursor.close()
    finally:
        conn.close()

    if session is None:
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if session["expires_at"] < now:
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})

    return None


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Auth endpoints
# ---------------------------------------------------------------------------

@app.post("/auth/login")
async def login(request: Request):
    """Authenticate an admin and return a session token.

    Accepts JSON body: {"username": "...", "password": "..."}
    Returns {"token": "..."} on success, 401 on invalid credentials.

    Requirements 4.1, 4.2, 4.3
    """
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"error": "Invalid request"})

    username = body.get("username", "")
    password = body.get("password", "")

    if not username or not password:
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})

    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        admin = _get_admin_by_username(cursor, username)

        if admin is None:
            return JSONResponse(status_code=401, content={"error": "Unauthorized"})

        # Verify password against stored bcrypt hash
        password_matches = bcrypt.checkpw(
            password.encode("utf-8"),
            admin["password_hash"].encode("utf-8"),
        )
        if not password_matches:
            return JSONResponse(status_code=401, content={"error": "Unauthorized"})

        # Credentials valid — create a session
        token, _ = _create_session(cursor, admin["id"])
        conn.commit()
        cursor.close()
    finally:
        conn.close()

    return {"token": token}


@app.post("/auth/logout")
async def logout(request: Request):
    """Invalidate the current session token.

    Expects an ``Authorization: Bearer <token>`` header.
    Deletes the matching row from the ``sessions`` table and returns 200.
    Returns 401 if the header is missing or the token is not found.

    Requirements 4.5
    """
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})

    token = auth_header[len("Bearer "):]
    if not token:
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})

    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("DELETE FROM sessions WHERE token = %s", (token,))
        conn.commit()
        cursor.close()
    finally:
        conn.close()

    return JSONResponse(status_code=200, content={"message": "Logged out"})


@app.get("/ingredients")
def list_ingredients():
    """Return all ingredients where in_cabinet = true.

    Requirements 2.2
    """
    query = """
        SELECT id, name, in_cabinet
        FROM ingredients
        WHERE in_cabinet = TRUE
        ORDER BY name
    """
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query)
        rows = cursor.fetchall()
        cursor.close()
    finally:
        conn.close()

    # Ensure in_cabinet is a proper boolean in the response
    for row in rows:
        row["in_cabinet"] = bool(row["in_cabinet"])

    return rows


@app.get("/drinks")
def list_drinks():
    """Return drinks whose every ingredient is in the cabinet.

    A drink with no ingredients is excluded (Requirements 1.1, 1.2).
    """
    query = """
        SELECT
            d.id,
            d.name,
            d.image_url,
            d.abv,
            d.is_favorite,
            d.recipe_type
        FROM drinks d
        JOIN drink_ingredients di ON di.drink_id = d.id
        JOIN ingredients i ON i.id = di.ingredient_id
        GROUP BY d.id, d.name, d.image_url, d.abv, d.is_favorite, d.recipe_type
        HAVING
            COUNT(i.id) > 0
            AND COUNT(i.id) = SUM(CASE WHEN i.in_cabinet = TRUE THEN 1 ELSE 0 END)
        ORDER BY d.name
    """
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query)
        rows = cursor.fetchall()
        # Ingredient names and the stored link URL let the client filter and
        # redirect without a second request (Requirements 2.2, 3.3).
        cursor.execute(
            """
            SELECT di.drink_id, i.name
            FROM drink_ingredients di
            JOIN ingredients i ON i.id = di.ingredient_id
            ORDER BY i.name
            """
        )
        names_by_drink: dict = {}
        for link in cursor.fetchall():
            names_by_drink.setdefault(link["drink_id"], []).append(link["name"])
        cursor.execute("SELECT drink_id, url FROM recipes")
        url_by_drink = {r["drink_id"]: r["url"] for r in cursor.fetchall()}
        cursor.close()
    finally:
        conn.close()

    # Ensure is_favorite is a proper boolean in the response
    for row in rows:
        row["is_favorite"] = bool(row["is_favorite"])
        row["ingredients"] = names_by_drink.get(row["id"], [])
        row["url"] = url_by_drink.get(row["id"])

    return rows


@app.get("/drinks/{drink_id}")
def get_drink(drink_id: int):
    """Return a single drink with full recipe detail.

    Includes ingredients list, instructions, and url fields.
    Returns 404 if the drink is not found (Requirements 3.4).
    """
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)

        # Fetch the drink row
        cursor.execute(
            """
            SELECT
                d.id,
                d.name,
                d.image_url,
                d.abv,
                d.is_favorite,
                d.recipe_type,
                r.instructions,
                r.url
            FROM drinks d
            LEFT JOIN recipes r ON r.drink_id = d.id
            WHERE d.id = %s
            """,
            (drink_id,),
        )
        drink = cursor.fetchone()

        if drink is None:
            return JSONResponse(status_code=404, content={"error": "Not found"})

        # Fetch the ingredient names for this drink
        cursor.execute(
            """
            SELECT i.name
            FROM drink_ingredients di
            JOIN ingredients i ON i.id = di.ingredient_id
            WHERE di.drink_id = %s
            ORDER BY i.name
            """,
            (drink_id,),
        )
        ingredient_rows = cursor.fetchall()
        cursor.close()
    finally:
        conn.close()

    drink["ingredients"] = [row["name"] for row in ingredient_rows]
    drink["is_favorite"] = bool(drink["is_favorite"])
    return drink


# ---------------------------------------------------------------------------
# Admin — ingredients
# ---------------------------------------------------------------------------

@app.get("/admin/ingredients")
async def admin_list_ingredients(request: Request):
    """List all ingredients with cabinet status.

    Returns ALL ingredients (regardless of cabinet state) so the admin page
    can display and manage every ingredient in the system.

    Requirements: 5.1
    """
    err = _require_auth(request)
    if err:
        return err

    query = """
        SELECT id, name, in_cabinet
        FROM ingredients
        ORDER BY name
    """
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query)
        rows = cursor.fetchall()
        cursor.close()
    finally:
        conn.close()

    for row in rows:
        row["in_cabinet"] = bool(row["in_cabinet"])

    return rows

@app.post("/admin/ingredients")
async def admin_add_ingredient(request: Request):
    """Add a new ingredient.

    Accepts JSON body: {"name": "...", "in_cabinet": <optional bool>}
    Returns 201 with the created ingredient object on success.
    Returns 400 if the body is malformed or the name is missing/invalid.
    Returns 409 if an ingredient with the same name already exists.

    Requirements: 5.3, 5.4
    """
    err = _require_auth(request)
    if err:
        return err

    try:
        body = await request.json()
        if not isinstance(body, dict):
            return JSONResponse(status_code=400, content={"error": "Invalid request"})
    except Exception:
        return JSONResponse(status_code=400, content={"error": "Invalid request"})

    name = body.get("name")
    if not isinstance(name, str) or not name.strip():
        return JSONResponse(status_code=400, content={"error": "name is required"})
    name = name.strip()
    if len(name) > 255:
        return JSONResponse(
            status_code=400,
            content={"error": "name must be at most 255 characters"},
        )

    in_cabinet = body.get("in_cabinet", False)
    if not isinstance(in_cabinet, bool):
        return JSONResponse(status_code=400, content={"error": "in_cabinet must be a boolean"})

    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT id FROM ingredients WHERE name = %s", (name,))
        if cursor.fetchone() is not None:
            cursor.close()
            return JSONResponse(
                status_code=409,
                content={"error": "Ingredient already exists"},
            )

        cursor.execute(
            "INSERT INTO ingredients (name, in_cabinet) VALUES (%s, %s)",
            (name, in_cabinet),
        )
        ingredient_id = cursor.lastrowid
        conn.commit()
        cursor.close()
    finally:
        conn.close()

    return JSONResponse(
        status_code=201,
        content={"id": ingredient_id, "name": name, "in_cabinet": in_cabinet},
    )

@app.patch("/admin/ingredients/{ingredient_id}")
async def admin_toggle_ingredient(ingredient_id: int, request: Request):
    """Toggle an ingredient's cabinet status.

    Flips ``in_cabinet`` to its logical opposite and returns the updated
    ingredient object: {"id": ..., "name": ..., "in_cabinet": ...}.
    Returns 404 if the ingredient id does not exist.

    Requirements: 5.2
    """
    err = _require_auth(request)
    if err:
        return err

    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, name, in_cabinet FROM ingredients WHERE id = %s",
            (ingredient_id,),
        )
        ingredient = cursor.fetchone()

        if ingredient is None:
            cursor.close()
            return JSONResponse(status_code=404, content={"error": "Not found"})

        cursor.execute(
            "UPDATE ingredients SET in_cabinet = NOT in_cabinet WHERE id = %s",
            (ingredient_id,),
        )
        conn.commit()
        cursor.close()
    finally:
        conn.close()

    return JSONResponse(
        status_code=200,
        content={
            "id": ingredient["id"],
            "name": ingredient["name"],
            "in_cabinet": not bool(ingredient["in_cabinet"]),
        },
    )

# ---------------------------------------------------------------------------
# Admin — drinks
# ---------------------------------------------------------------------------

@app.get("/admin/drinks")
async def admin_list_drinks(request: Request):
    """List all drinks regardless of cabinet state.

    Returns every drink in the system with its list-item fields
    (id, name, image_url, abv, is_favorite, recipe_type), unlike GET /drinks
    which filters to cabinet-available drinks only.

    Requirements: 8.1, 12.6
    """
    err = _require_auth(request)
    if err:
        return err

    query = """
        SELECT id, name, image_url, abv, is_favorite, recipe_type
        FROM drinks
        ORDER BY name
    """
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query)
        rows = cursor.fetchall()
        cursor.close()
    finally:
        conn.close()

    # Ensure is_favorite is a proper boolean in the response
    for row in rows:
        row["is_favorite"] = bool(row["is_favorite"])

    return rows

def _resolve_ingredient_ids(cursor, ingredients) -> list[int] | None:
    """Resolve a request's ``ingredients`` list to database ids.

    Accepts a non-empty list whose entries are ingredient ids (ints),
    ingredient names (strings), or dicts carrying ``id`` or ``name`` keys.
    Returns the resolved list of unique ingredient ids, or None when the
    payload is invalid or references an unknown ingredient.
    """
    if not isinstance(ingredients, list) or not ingredients:
        return None

    resolved: list[int] = []
    seen: set[int] = set()
    for entry in ingredients:
        ingredient_id = None
        name = None
        if isinstance(entry, bool):
            return None
        if isinstance(entry, int):
            ingredient_id = entry
        elif isinstance(entry, str):
            name = entry.strip()
            if not name:
                return None
        elif isinstance(entry, dict):
            raw_id = entry.get("id")
            raw_name = entry.get("name")
            if raw_id is not None:
                if isinstance(raw_id, bool) or not isinstance(raw_id, int):
                    return None
                ingredient_id = raw_id
            elif isinstance(raw_name, str) and raw_name.strip():
                name = raw_name.strip()
            else:
                return None
        else:
            return None

        if ingredient_id is not None:
            cursor.execute(
                "SELECT id FROM ingredients WHERE id = %s", (ingredient_id,)
            )
        else:
            cursor.execute(
                "SELECT id FROM ingredients WHERE name = %s", (name,)
            )
        row = cursor.fetchone()
        if row is None:
            return None
        if row["id"] not in seen:
            seen.add(row["id"])
            resolved.append(row["id"])

    return resolved


def _parse_drink_payload(body) -> tuple[dict | None, JSONResponse | None]:
    """Validate a create/update drink payload.

    Returns (parsed, None) on success, where *parsed* carries the normalized
    fields (name, image_url, abv, recipe_type, is_favorite, instructions, url),
    or (None, error_response) describing the first validation failure. Shared
    by POST /admin/drinks and PUT /admin/drinks/:id so both endpoints enforce
    identical rules (Requirements 10.1, 10.2, 10.4).
    """
    # --- name -------------------------------------------------------------
    name = body.get("name")
    if not isinstance(name, str) or not name.strip():
        return None, JSONResponse(status_code=400, content={"error": "name is required"})
    name = name.strip()
    if len(name) > 255:
        return None, JSONResponse(
            status_code=400,
            content={"error": "name must be at most 255 characters"},
        )

    # --- image_url (optional) ----------------------------------------------
    image_url = body.get("image_url")
    if image_url is not None and not isinstance(image_url, str):
        return None, JSONResponse(
            status_code=400, content={"error": "image_url must be a string"}
        )
    if image_url is not None and len(image_url) > 2048:
        return None, JSONResponse(
            status_code=400,
            content={"error": "image_url must be at most 2048 characters"},
        )

    # --- abv ----------------------------------------------------------------
    abv = body.get("abv")
    if abv is None or isinstance(abv, bool) or not isinstance(abv, (int, float)):
        return None, JSONResponse(status_code=400, content={"error": "abv is required"})
    if isinstance(abv, float):
        if not abv.is_integer():
            return None, JSONResponse(
                status_code=400, content={"error": "abv must be an integer"}
            )
        abv = int(abv)
    if abv < 0 or abv > 1000:
        return None, JSONResponse(
            status_code=400, content={"error": "abv must be between 0 and 1000"}
        )

    # --- recipe_type ---------------------------------------------------------
    recipe_type = body.get("recipe_type")
    if recipe_type not in ("inline", "link"):
        return None, JSONResponse(
            status_code=400,
            content={"error": "recipe_type must be 'inline' or 'link'"},
        )

    # --- is_favorite (optional) ----------------------------------------------
    is_favorite = body.get("is_favorite", False)
    if not isinstance(is_favorite, bool):
        return None, JSONResponse(
            status_code=400, content={"error": "is_favorite must be a boolean"}
        )

    # --- type-specific recipe content -----------------------------------------
    instructions = None
    url = None
    if recipe_type == "inline":
        instructions = body.get("instructions")
        if not isinstance(instructions, str) or not instructions.strip():
            return None, JSONResponse(
                status_code=400, content={"error": "instructions is required"}
            )
    else:
        url = body.get("url")
        if not isinstance(url, str) or not url.strip():
            return None, JSONResponse(status_code=400, content={"error": "url is required"})
        url = url.strip()
        if len(url) > 2048:
            return None, JSONResponse(
                status_code=400,
                content={"error": "url must be at most 2048 characters"},
            )

    return (
        {
            "name": name,
            "image_url": image_url,
            "abv": abv,
            "recipe_type": recipe_type,
            "is_favorite": is_favorite,
            "instructions": instructions,
            "url": url,
        },
        None,
    )


async def _read_json_body(request: Request):
    """Return (body_dict, None) or (None, 400 Invalid request response)."""
    try:
        body = await request.json()
        if not isinstance(body, dict):
            return None, JSONResponse(
                status_code=400, content={"error": "Invalid request"}
            )
    except Exception:
        return None, JSONResponse(status_code=400, content={"error": "Invalid request"})
    return body, None


def _ingredient_names_for_ids(cursor, ingredient_ids) -> list[str]:
    """Return the ingredient names for *ingredient_ids*, in the same order."""
    names = []
    for ingredient_id in ingredient_ids:
        cursor.execute("SELECT name FROM ingredients WHERE id = %s", (ingredient_id,))
        names.append(cursor.fetchone()["name"])
    return names


@app.post("/admin/drinks")
async def admin_create_drink(request: Request):
    """Create a drink together with its inline or link recipe.

    Accepts a JSON body:
    {
        "name": "...",                       # required
        "image_url": "...",                   # optional
        "abv": 0-1000,                       # required integer
        "recipe_type": "inline" | "link",    # required
        "is_favorite": true|false,           # optional, defaults to false
        "ingredients": [...],                # required, non-empty
        "instructions": "...",               # required for inline type
        "url": "..."                         # required for link type
    }

    Ingredient entries may be ids, names, or {"id": ...}/{"name": ...} dicts;
    any entry that does not resolve to a known ingredient is rejected.

    Returns 201 with the created drink JSON (including ``is_favorite``) on
    success, and 400 with a descriptive error for missing/invalid fields.

    Requirements: 6.2, 7.2, 10.1, 10.2, 10.4, 12.5, 12.6
    """
    err = _require_auth(request)
    if err:
        return err

    body, bad_request = await _read_json_body(request)
    if bad_request:
        return bad_request

    parsed, validation_error = _parse_drink_payload(body)
    if validation_error:
        return validation_error

    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)

        # --- ingredients (required, at least one, must all resolve) ---------
        ingredient_ids = _resolve_ingredient_ids(cursor, body.get("ingredients"))
        if not ingredient_ids:
            cursor.close()
            return JSONResponse(
                status_code=400,
                content={"error": "at least one valid ingredient is required"},
            )

        # --- persist the drink row --------------------------------------------
        cursor.execute(
            """
            INSERT INTO drinks (name, image_url, abv, is_favorite, recipe_type)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                parsed["name"],
                parsed["image_url"],
                parsed["abv"],
                parsed["is_favorite"],
                parsed["recipe_type"],
            ),
        )
        drink_id = cursor.lastrowid

        # --- persist the ingredient links ---------------------------------------
        for ingredient_id in ingredient_ids:
            cursor.execute(
                """
                INSERT INTO drink_ingredients (drink_id, ingredient_id)
                VALUES (%s, %s)
                """,
                (drink_id, ingredient_id),
            )

        # --- persist the recipe row ----------------------------------------------
        cursor.execute(
            """
            INSERT INTO recipes (drink_id, instructions, url)
            VALUES (%s, %s, %s)
            """,
            (drink_id, parsed["instructions"], parsed["url"]),
        )

        # --- gather resolved ingredient names for the response ---------------------
        ingredient_names = _ingredient_names_for_ids(cursor, ingredient_ids)

        conn.commit()
        cursor.close()
    finally:
        conn.close()

    return JSONResponse(
        status_code=201,
        content={
            "id": drink_id,
            "name": parsed["name"],
            "image_url": parsed["image_url"],
            "abv": parsed["abv"],
            "is_favorite": parsed["is_favorite"],
            "recipe_type": parsed["recipe_type"],
            "ingredients": ingredient_names,
            "instructions": parsed["instructions"],
            "url": parsed["url"],
        },
    )

@app.put("/admin/drinks/{drink_id}")
async def admin_update_drink(drink_id: int, request: Request):
    """Update an existing drink together with its recipe.

    Accepts the same JSON body as POST /admin/drinks and enforces the same
    validation rules (name required; image_url optional; abv integer 0-1000;
    recipe_type 'inline' or 'link'; optional boolean is_favorite; a non-empty
    ingredients list whose entries all resolve to known ingredients; inline
    recipes require instructions, link recipes require a url).

    On success the drinks row is updated, the drink's ingredient links are
    fully replaced, and the recipes row is updated so the recipe type may
    switch between inline and link (the unused column is set to NULL). The
    drink's id never changes.

    Returns 200 with the updated drink JSON (including ``is_favorite``),
    404 when the drink id does not exist, and 400 with a descriptive error
    for missing/invalid fields.

    Requirements: 8.3, 12.5, 12.6, 10.1, 10.2, 10.4
    """
    err = _require_auth(request)
    if err:
        return err

    body, bad_request = await _read_json_body(request)
    if bad_request:
        return bad_request

    parsed, validation_error = _parse_drink_payload(body)
    if validation_error:
        return validation_error

    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)

        # --- the drink must exist --------------------------------------------
        cursor.execute("SELECT id FROM drinks WHERE id = %s", (drink_id,))
        if cursor.fetchone() is None:
            cursor.close()
            return JSONResponse(status_code=404, content={"error": "Not found"})

        # --- ingredients (required, at least one, must all resolve) ---------
        ingredient_ids = _resolve_ingredient_ids(cursor, body.get("ingredients"))
        if not ingredient_ids:
            cursor.close()
            return JSONResponse(
                status_code=400,
                content={"error": "at least one valid ingredient is required"},
            )

        # --- update the drink row ----------------------------------------------
        cursor.execute(
            """
            UPDATE drinks
            SET name = %s, image_url = %s, abv = %s,
                is_favorite = %s, recipe_type = %s
            WHERE id = %s
            """,
            (
                parsed["name"],
                parsed["image_url"],
                parsed["abv"],
                parsed["is_favorite"],
                parsed["recipe_type"],
                drink_id,
            ),
        )

        # --- fully replace the ingredient links ----------------------------------
        cursor.execute(
            "DELETE FROM drink_ingredients WHERE drink_id = %s",
            (drink_id,),
        )
        for ingredient_id in ingredient_ids:
            cursor.execute(
                """
                INSERT INTO drink_ingredients (drink_id, ingredient_id)
                VALUES (%s, %s)
                """,
                (drink_id, ingredient_id),
            )

        # --- upsert the recipe row ----------------------------------------------
        # Both columns are written so a type switch inline <-> link leaves the
        # unused column NULL instead of stale data.
        cursor.execute(
            "SELECT drink_id FROM recipes WHERE drink_id = %s",
            (drink_id,),
        )
        if cursor.fetchone() is None:
            cursor.execute(
                """
                INSERT INTO recipes (drink_id, instructions, url)
                VALUES (%s, %s, %s)
                """,
                (drink_id, parsed["instructions"], parsed["url"]),
            )
        else:
            cursor.execute(
                """
                UPDATE recipes
                SET instructions = %s, url = %s
                WHERE drink_id = %s
                """,
                (parsed["instructions"], parsed["url"], drink_id),
            )

        # --- gather resolved ingredient names for the response ---------------------
        ingredient_names = _ingredient_names_for_ids(cursor, ingredient_ids)

        conn.commit()
        cursor.close()
    finally:
        conn.close()

    return JSONResponse(
        status_code=200,
        content={
            "id": drink_id,
            "name": parsed["name"],
            "image_url": parsed["image_url"],
            "abv": parsed["abv"],
            "is_favorite": parsed["is_favorite"],
            "recipe_type": parsed["recipe_type"],
            "ingredients": ingredient_names,
            "instructions": parsed["instructions"],
            "url": parsed["url"],
        },
    )

@app.delete("/admin/drinks/{drink_id}")
async def admin_delete_drink(drink_id: int, request: Request):
    """Delete a drink together with its associated recipe.

    Requires a valid Bearer token like every /admin/* endpoint; returns 401
    otherwise. Returns 404 when the drink id does not exist. On success the
    drinks row is deleted; the matching recipes and drink_ingredients rows
    are removed automatically by the ON DELETE CASCADE foreign keys defined
    in the schema, so the associated recipe disappears with the drink.

    Requirements: 8.4
    """
    err = _require_auth(request)
    if err:
        return err

    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)

        # --- the drink must exist --------------------------------------------
        cursor.execute("SELECT id FROM drinks WHERE id = %s", (drink_id,))
        if cursor.fetchone() is None:
            cursor.close()
            return JSONResponse(status_code=404, content={"error": "Not found"})

        # Deleting the drink row cascades to the recipes row and the
        # drink_ingredient links (FK ON DELETE CASCADE).
        cursor.execute("DELETE FROM drinks WHERE id = %s", (drink_id,))
        conn.commit()
        cursor.close()
    finally:
        conn.close()

    return JSONResponse(status_code=200, content={"message": "Deleted"})
