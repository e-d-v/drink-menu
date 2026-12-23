"""Property-based tests for the Drink Menu & Recipe Book API.

# Feature: drink-menu-recipe-book, Property 1: Cabinet filtering correctness
# Feature: drink-menu-recipe-book, Property 6: Recipe type round-trip
# Feature: drink-menu-recipe-book, Property 12: Inline drink creation round-trip
# Feature: drink-menu-recipe-book, Property 14: Link drink creation round-trip
# Feature: drink-menu-recipe-book, Property 15: Admin recipe list shows all drinks
# Feature: drink-menu-recipe-book, Property 17: Edit drink round-trip
# Feature: drink-menu-recipe-book, Property 21: ABV storage and display transformation
# Feature: drink-menu-recipe-book, Property 18: For any drink, DELETE then GET returns 404
# Feature: drink-menu-recipe-book, Property 23: Favorite flag round-trip
# Feature: drink-menu-recipe-book, Property 19: Image URL round-trip
# Feature: drink-menu-recipe-book, Property 20: For any request to create or update a drink that omits drink name, alcohol percentage, recipe type, or all ingredients, the API should return a 400 response with a non-empty error message.
"""

import sqlite3
import sys
import os
from datetime import datetime, timedelta
from unittest.mock import patch

import bcrypt
import pytest
from fastapi.testclient import TestClient
from hypothesis import assume, given, settings
from hypothesis import strategies as st

# ---------------------------------------------------------------------------
# Make the backend package importable when running from the backend/ directory
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import app as app_module  # noqa: E402
from app import app  # noqa: E402


# ===========================================================================
# Database infrastructure
# ===========================================================================

_SCHEMA = """
CREATE TABLE IF NOT EXISTS ingredients (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL UNIQUE,
    in_cabinet INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS drinks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    image_url   TEXT,
    abv         INTEGER NOT NULL,
    is_favorite INTEGER NOT NULL DEFAULT 0,
    recipe_type TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS drink_ingredients (
    drink_id      INTEGER NOT NULL,
    ingredient_id INTEGER NOT NULL,
    PRIMARY KEY (drink_id, ingredient_id),
    FOREIGN KEY (drink_id)      REFERENCES drinks(id)      ON DELETE CASCADE,
    FOREIGN KEY (ingredient_id) REFERENCES ingredients(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS recipes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    drink_id     INTEGER NOT NULL UNIQUE,
    instructions TEXT,
    url          TEXT,
    FOREIGN KEY (drink_id) REFERENCES drinks(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS admins (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token      TEXT PRIMARY KEY,
    admin_id   INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE CASCADE
);
"""


def _make_db() -> sqlite3.Connection:
    """Return a fresh in-memory SQLite connection with the full schema applied."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(_SCHEMA)
    conn.commit()
    return conn


class _FakeConnection:
    """Makes a sqlite3.Connection look like a mysql-connector connection."""

    def __init__(self, sqlite_conn: sqlite3.Connection) -> None:
        self._conn = sqlite_conn

    def cursor(self, dictionary: bool = False):
        cur = self._conn.cursor()
        return _DictCursor(cur) if dictionary else cur

    def close(self):
        pass  # keep the underlying connection alive across calls

    def commit(self):
        self._conn.commit()


class _DictCursor:
    """Wraps sqlite3.Cursor so fetchall/fetchone return dicts, like mysql-connector."""

    def __init__(self, cursor: sqlite3.Cursor) -> None:
        self._cur = cursor

    def execute(self, query: str, params=None):
        # Translate MySQL placeholders and boolean literals to SQLite equivalents
        q = query.replace("%s", "?").replace("= TRUE", "= 1").replace("= FALSE", "= 0")
        self._cur.execute(q, params) if params is not None else self._cur.execute(q)

    def fetchall(self):
        cols = [d[0] for d in self._cur.description]
        return [dict(zip(cols, self._coerce_row(row))) for row in self._cur.fetchall()]

    def fetchone(self):
        row = self._cur.fetchone()
        if row is None:
            return None
        cols = [d[0] for d in self._cur.description]
        return dict(zip(cols, self._coerce_row(row)))

    @staticmethod
    def _coerce_row(row):
        """Convert ISO datetime strings to datetime objects (mimics MySQL driver)."""
        result = []
        for val in row:
            if isinstance(val, str):
                try:
                    val = datetime.fromisoformat(val)
                except ValueError:
                    pass
            result.append(val)
        return result

    def close(self):
        self._cur.close()

    @property
    def lastrowid(self):
        return self._cur.lastrowid


# ===========================================================================
# Test client factory
# ===========================================================================

def make_client(sqlite_conn: sqlite3.Connection) -> TestClient:
    """Return a TestClient whose get_connection is patched to use sqlite_conn."""
    fake = _FakeConnection(sqlite_conn)
    # The patch is entered here and left open for the duration of the test.
    # Tests that need the patch active only during the request can use the
    # context-manager form directly; this helper covers the common case.
    patcher = patch.object(app_module, "get_connection", return_value=fake)
    patcher.start()
    # Attach the patcher so callers can stop it if needed (pytest fixtures handle cleanup)
    client = TestClient(app)
    client._kiro_patcher = patcher  # type: ignore[attr-defined]
    return client


@pytest.fixture
def db():
    """Pytest fixture: fresh in-memory DB, auto-closed after each test."""
    conn = _make_db()
    yield conn
    conn.close()


@pytest.fixture
def client(db):
    """Pytest fixture: TestClient patched against the `db` fixture connection."""
    c = make_client(db)
    yield c
    c._kiro_patcher.stop()


# ===========================================================================
# Seed helpers
# ===========================================================================

def seed_ingredients(conn, *items):
    """Insert ingredients. Each item is (name, in_cabinet: bool).
    Returns list of inserted IDs in the same order."""
    ids = []
    for name, in_cabinet in items:
        cur = conn.execute(
            "INSERT INTO ingredients (name, in_cabinet) VALUES (?, ?)",
            (name, 1 if in_cabinet else 0),
        )
        ids.append(cur.lastrowid)
    conn.commit()
    return ids


def seed_drink(conn, *, name="Margarita", abv=150, recipe_type="inline",
               image_url=None, instructions="Shake well.", url=None,
               is_favorite=False,
               ingredient_names=("Tequila", "Lime Juice")):
    """Insert a drink + recipe + ingredients; return the new drink_id."""
    cur = conn.execute(
        "INSERT INTO drinks (name, image_url, abv, is_favorite, recipe_type) "
        "VALUES (?, ?, ?, ?, ?)",
        (name, image_url, abv, 1 if is_favorite else 0, recipe_type),
    )
    drink_id = cur.lastrowid
    conn.execute(
        "INSERT INTO recipes (drink_id, instructions, url) VALUES (?, ?, ?)",
        (drink_id, instructions, url),
    )
    for ing_name in ingredient_names:
        conn.execute(
            "INSERT OR IGNORE INTO ingredients (name, in_cabinet) VALUES (?, 1)", (ing_name,)
        )
        row = conn.execute(
            "SELECT id FROM ingredients WHERE name = ?", (ing_name,)
        ).fetchone()
        conn.execute(
            "INSERT INTO drink_ingredients (drink_id, ingredient_id) VALUES (?, ?)",
            (drink_id, row[0]),
        )
    conn.commit()
    return drink_id


def seed_admin(conn, username: str = "admin", password: str = "secret") -> int:
    """Insert an admin with a bcrypt-hashed password; return the admin id."""
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    cur = conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        (username, password_hash),
    )
    conn.commit()
    return cur.lastrowid

_name_st = st.text(
    alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd"), min_codepoint=32),
    min_size=1,
    max_size=40,
)

_ingredient_st = st.fixed_dictionaries({"name": _name_st, "in_cabinet": st.booleans()})


def _drink_st(num_ingredients: int):
    if num_ingredients == 0:
        return st.nothing()
    return st.fixed_dictionaries({
        "name": _name_st,
        "abv": st.integers(min_value=0, max_value=1000),
        "recipe_type": st.sampled_from(["inline", "link"]),
        "is_favorite": st.booleans(),
        "ingredient_indices": st.lists(
            st.integers(min_value=0, max_value=num_ingredients - 1),
            min_size=1,
            max_size=min(4, num_ingredients),
            unique=True,
        ),
    })


# ===========================================================================
# Property 1: Cabinet filtering correctness
# ===========================================================================

@settings(max_examples=100)
@given(
    ingredients=st.lists(_ingredient_st, min_size=1, max_size=8).filter(
        lambda lst: len({i["name"] for i in lst}) == len(lst)
    ),
    drinks_seed=st.data(),
)
def test_property_1_cabinet_filtering_correctness(ingredients, drinks_seed):
    """Property 1: Cabinet filtering correctness.

    GET /drinks returns ONLY drinks whose every ingredient is in the cabinet,
    and ALL such drinks.

    # Feature: drink-menu-recipe-book, Property 1: Cabinet filtering correctness
    Validates: Requirements 1.2
    """
    num_ingredients = len(ingredients)
    drinks = drinks_seed.draw(st.lists(_drink_st(num_ingredients), min_size=0, max_size=6))

    conn = _make_db()

    ingredient_ids = []
    for ing in ingredients:
        cur = conn.execute(
            "INSERT INTO ingredients (name, in_cabinet) VALUES (?, ?)",
            (ing["name"], 1 if ing["in_cabinet"] else 0),
        )
        ingredient_ids.append(cur.lastrowid)
    conn.commit()

    drink_ids = []
    for drink in drinks:
        cur = conn.execute(
            "INSERT INTO drinks (name, image_url, abv, is_favorite, recipe_type) "
            "VALUES (?, ?, ?, ?, ?)",
            (drink["name"], None, drink["abv"],
             1 if drink["is_favorite"] else 0, drink["recipe_type"]),
        )
        drink_id = cur.lastrowid
        drink_ids.append(drink_id)
        for idx in drink["ingredient_indices"]:
            conn.execute(
                "INSERT INTO drink_ingredients (drink_id, ingredient_id) VALUES (?, ?)",
                (drink_id, ingredient_ids[idx]),
            )
    conn.commit()

    # Oracle: drinks where every ingredient is in the cabinet
    cabinet_set = {ingredient_ids[i] for i, ing in enumerate(ingredients) if ing["in_cabinet"]}
    expected_ids = {
        drink_id
        for drink, drink_id in zip(drinks, drink_ids)
        if {ingredient_ids[idx] for idx in drink["ingredient_indices"]}.issubset(cabinet_set)
    }

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        response = TestClient(app).get("/drinks")

    assert response.status_code == 200
    returned_ids = {d["id"] for d in response.json()}

    for drink_item in response.json():
        assert drink_item["id"] in expected_ids, (
            f"Drink id={drink_item['id']} ({drink_item['name']!r}) returned but not all "
            f"ingredients are in cabinet."
        )
    for expected_id in expected_ids:
        assert expected_id in returned_ids, (
            f"Drink id={expected_id} has all ingredients in cabinet but was NOT returned."
        )

    # Requirement 12.6: every returned drink carries its stored favorite status
    for drink, drink_id in zip(drinks, drink_ids):
        if drink_id in returned_ids:
            item = next(d for d in response.json() if d["id"] == drink_id)
            assert item["is_favorite"] is drink["is_favorite"], (
                f"Drink id={drink_id} returned is_favorite="
                f"{item['is_favorite']!r}, expected {drink['is_favorite']!r}"
            )

    conn.close()


# ===========================================================================
# Property 6: Recipe type round-trip
# ===========================================================================

@settings(max_examples=100)
@given(
    name=_name_st,
    abv=st.integers(min_value=0, max_value=1000),
    recipe_type=st.sampled_from(["inline", "link"]),
)
def test_property_6_recipe_type_round_trip(name, abv, recipe_type):
    """Property 6: Recipe type round-trip.

    GET /drinks/:id returns a recipe_type that matches the value used at creation.

    # Feature: drink-menu-recipe-book, Property 6: Recipe type round-trip
    Validates: Requirements 3.4
    """
    conn = _make_db()
    drink_id = seed_drink(
        conn,
        name=name,
        abv=abv,
        recipe_type=recipe_type,
        instructions="Shake well." if recipe_type == "inline" else None,
        url="https://example.com/recipe" if recipe_type == "link" else None,
    )

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        response = TestClient(app).get(f"/drinks/{drink_id}")

    assert response.status_code == 200
    assert response.json()["recipe_type"] == recipe_type
    # Requirement 12.6: the stored favorite status is exposed on the detail JSON
    assert response.json()["is_favorite"] is False
    conn.close()


# ===========================================================================
# Unit tests: GET /drinks/:id
# ===========================================================================

class TestGetDrinkById:
    """Unit tests for GET /drinks/{drink_id}. Requirements 3.4"""

    def test_returns_drink_with_all_fields(self, db, client):
        drink_id = seed_drink(
            db,
            name="Margarita", abv=150, recipe_type="inline",
            image_url="https://example.com/margarita.jpg",
            instructions="Combine ingredients.\nShake well.",
            ingredient_names=["Tequila", "Triple Sec", "Lime Juice"],
        )
        data = client.get(f"/drinks/{drink_id}").json()
        assert data["id"] == drink_id
        assert data["name"] == "Margarita"
        assert data["image_url"] == "https://example.com/margarita.jpg"
        assert data["abv"] == 150
        assert data["is_favorite"] is False
        assert data["recipe_type"] == "inline"
        assert data["instructions"] == "Combine ingredients.\nShake well."
        assert data["url"] is None
        assert sorted(data["ingredients"]) == ["Lime Juice", "Tequila", "Triple Sec"]

    def test_returns_404_for_nonexistent_drink(self, client):
        response = client.get("/drinks/9999")
        assert response.status_code == 404
        assert response.json() == {"error": "Not found"}

    def test_link_type_drink_returns_url_and_null_instructions(self, db, client):
        drink_id = seed_drink(
            db, name="Mojito", abv=80, recipe_type="link",
            instructions=None, url="https://example.com/mojito-recipe",
            ingredient_names=["Rum", "Mint"],
        )
        data = client.get(f"/drinks/{drink_id}").json()
        assert data["recipe_type"] == "link"
        assert data["url"] == "https://example.com/mojito-recipe"
        assert data["instructions"] is None

    def test_ingredients_list_is_present(self, db, client):
        drink_id = seed_drink(db, ingredient_names=["Vodka", "Orange Juice", "Grenadine"])
        data = client.get(f"/drinks/{drink_id}").json()
        assert isinstance(data["ingredients"], list)
        assert sorted(data["ingredients"]) == sorted(["Vodka", "Orange Juice", "Grenadine"])

    def test_drink_with_no_image_url_returns_null(self, db, client):
        drink_id = seed_drink(db, image_url=None)
        assert client.get(f"/drinks/{drink_id}").json()["image_url"] is None


# ===========================================================================
# Unit tests: Favorite flag exposure (Requirements 12.5, 12.6)
# ===========================================================================

class TestFavoriteFlagExposure:
    """The stored favorite status is exposed on every drink JSON response."""

    def test_public_drinks_list_includes_is_favorite(self, db, client):
        """GET /drinks items carry is_favorite with the stored value. Requirements 12.6"""
        seed_drink(db, name="Margarita", is_favorite=True, ingredient_names=("Tequila",))
        seed_drink(db, name="Mojito", is_favorite=False, ingredient_names=("Tequila",))
        data = client.get("/drinks").json()
        flags = {item["name"]: item["is_favorite"] for item in data}
        assert flags["Margarita"] is True
        assert flags["Mojito"] is False

    def test_public_drinks_list_item_shape_includes_is_favorite(self, db, client):
        """List items contain is_favorite between abv and recipe_type. Requirements 12.6"""
        seed_drink(db, name="Margarita", ingredient_names=("Tequila",))
        data = client.get("/drinks").json()
        assert len(data) == 1
        assert set(data[0].keys()) == {
            "id", "name", "image_url", "abv", "is_favorite", "recipe_type",
            "ingredients", "url",
        }
        assert list(data[0].keys()) == [
            "id", "name", "image_url", "abv", "is_favorite", "recipe_type",
            "ingredients", "url",
        ]

    def test_public_drink_detail_includes_is_favorite_true(self, db, client):
        """GET /drinks/:id exposes a stored favorite as true. Requirements 12.6"""
        drink_id = seed_drink(db, name="Margarita", is_favorite=True)
        data = client.get(f"/drinks/{drink_id}").json()
        assert data["is_favorite"] is True

    def test_favorite_flag_does_not_affect_cabinet_availability(self, db, client):
        """Favorite status alone never changes which drinks GET /drinks returns."""
        favorite_id = seed_drink(db, name="Favorite Drink", is_favorite=True,
                                 ingredient_names=("Tequila",))
        plain_id = seed_drink(db, name="Plain Drink", is_favorite=False,
                               ingredient_names=("Tequila",))
        returned_ids = {item["id"] for item in client.get("/drinks").json()}
        assert returned_ids == {favorite_id, plain_id}


# ===========================================================================
# Unit tests: GET /ingredients
# ===========================================================================

class TestGetIngredients:
    """Unit tests for GET /ingredients. Requirements 2.2"""

    def test_returns_only_in_cabinet_ingredients(self, db, client):
        seed_ingredients(db, ("Tequila", True), ("Vodka", False), ("Rum", True))
        data = client.get("/ingredients").json()
        names = {item["name"] for item in data}
        assert names == {"Tequila", "Rum"}

    def test_returns_correct_json_shape(self, db, client):
        seed_ingredients(db, ("Gin", True))
        data = client.get("/ingredients").json()
        assert len(data) == 1
        assert {"id", "name", "in_cabinet"} <= data[0].keys()
        assert data[0]["name"] == "Gin"
        assert data[0]["in_cabinet"] is True

    def test_returns_empty_list_when_none_in_cabinet(self, db, client):
        seed_ingredients(db, ("Whiskey", False))
        assert client.get("/ingredients").json() == []

    def test_returns_empty_list_when_table_is_empty(self, client):
        assert client.get("/ingredients").json() == []

    def test_in_cabinet_field_is_boolean(self, db, client):
        seed_ingredients(db, ("Lime Juice", True))
        data = client.get("/ingredients").json()
        assert data[0]["in_cabinet"] is True  # bool, not int 1


# ===========================================================================
# Unit tests: POST /auth/login
# ===========================================================================

class TestLogin:
    """Unit tests for POST /auth/login. Requirements 4.1, 4.2, 4.3"""

    def test_valid_credentials_return_token(self, db, client):
        """Valid username + password returns 200 with a token string."""
        seed_admin(db, username="admin", password="secret")
        response = client.post("/auth/login", json={"username": "admin", "password": "secret"})
        assert response.status_code == 200
        data = response.json()
        assert "token" in data
        assert isinstance(data["token"], str)
        assert len(data["token"]) > 0

    def test_token_is_stored_in_sessions_table(self, db, client):
        """After a successful login the token must exist in the sessions table."""
        seed_admin(db, username="admin", password="secret")
        response = client.post("/auth/login", json={"username": "admin", "password": "secret"})
        assert response.status_code == 200
        token = response.json()["token"]
        row = db.execute("SELECT token FROM sessions WHERE token = ?", (token,)).fetchone()
        assert row is not None, "Token was not persisted in the sessions table"

    def test_session_has_future_expiry(self, db, client):
        """The stored session must have an expires_at in the future."""
        seed_admin(db, username="admin", password="secret")
        client.post("/auth/login", json={"username": "admin", "password": "secret"})
        row = db.execute("SELECT expires_at FROM sessions").fetchone()
        assert row is not None
        # expires_at is stored as an ISO-format string by SQLite
        from datetime import datetime
        expires_at = datetime.fromisoformat(str(row[0]))
        assert expires_at > datetime.utcnow(), "Session expiry should be in the future"

    def test_wrong_password_returns_401(self, db, client):
        """Wrong password returns 401 Unauthorized."""
        seed_admin(db, username="admin", password="secret")
        response = client.post("/auth/login", json={"username": "admin", "password": "wrong"})
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}

    def test_unknown_username_returns_401(self, db, client):
        """Unknown username returns 401 Unauthorized."""
        response = client.post("/auth/login", json={"username": "nobody", "password": "secret"})
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}

    def test_missing_username_returns_401(self, db, client):
        """Missing username field returns 401."""
        response = client.post("/auth/login", json={"password": "secret"})
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}

    def test_missing_password_returns_401(self, db, client):
        """Missing password field returns 401."""
        response = client.post("/auth/login", json={"username": "admin"})
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}

    def test_each_login_creates_a_new_token(self, db, client):
        """Two successful logins produce two distinct tokens."""
        seed_admin(db, username="admin", password="secret")
        r1 = client.post("/auth/login", json={"username": "admin", "password": "secret"})
        r2 = client.post("/auth/login", json={"username": "admin", "password": "secret"})
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r1.json()["token"] != r2.json()["token"]


# ===========================================================================
# Unit tests: POST /auth/logout
# ===========================================================================

class TestLogout:
    """Unit tests for POST /auth/logout. Requirements 4.5"""

    def _login(self, client, db):
        """Helper: seed an admin, log in, and return the token."""
        seed_admin(db, username="admin", password="secret")
        response = client.post("/auth/login", json={"username": "admin", "password": "secret"})
        assert response.status_code == 200
        return response.json()["token"]

    def test_logout_returns_200(self, db, client):
        """Valid token in Authorization header returns 200."""
        token = self._login(client, db)
        response = client.post(
            "/auth/logout",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200

    def test_logout_deletes_session_row(self, db, client):
        """After logout the session row is removed from the sessions table."""
        token = self._login(client, db)
        client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
        row = db.execute("SELECT token FROM sessions WHERE token = ?", (token,)).fetchone()
        assert row is None, "Session row should have been deleted after logout"

    def test_logout_without_auth_header_returns_401(self, client):
        """Request with no Authorization header returns 401."""
        response = client.post("/auth/logout")
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}

    def test_logout_with_invalid_token_returns_200(self, db, client):
        """Logout with a token that doesn't exist in the DB still returns 200 (idempotent)."""
        seed_admin(db, username="admin", password="secret")
        response = client.post(
            "/auth/logout",
            headers={"Authorization": "Bearer nonexistenttoken"},
        )
        # Deleting a non-existent row is a no-op; endpoint returns 200
        assert response.status_code == 200

    def test_logout_with_malformed_auth_header_returns_401(self, client):
        """Authorization header without 'Bearer ' prefix returns 401."""
        response = client.post(
            "/auth/logout",
            headers={"Authorization": "Token sometoken"},
        )
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}

    def test_logout_invalidates_token_for_admin_routes(self, db, client):
        """After logout, using the same token on an admin route returns 401."""
        token = self._login(client, db)
        # Confirm the token works before logout
        response_before = client.get(
            "/admin/ingredients",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response_before.status_code != 401, "Token should be valid before logout"
        # Logout
        client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
        # Now the same token must be rejected
        response_after = client.get(
            "/admin/ingredients",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response_after.status_code == 401
        assert response_after.json() == {"error": "Unauthorized"}


# ===========================================================================
# Unit tests: Admin route authentication (Requirements 4.6)
# ===========================================================================

class TestAdminAuth:
    """Every /admin/* endpoint must return 401 when no valid token is provided.

    Requirements 4.6
    """

    ADMIN_ROUTES = [
        ("GET",    "/admin/ingredients"),
        ("POST",   "/admin/ingredients"),
        ("PATCH",  "/admin/ingredients/1"),
        ("GET",    "/admin/drinks"),
        ("POST",   "/admin/drinks"),
        ("PUT",    "/admin/drinks/1"),
        ("DELETE", "/admin/drinks/1"),
    ]

    @pytest.mark.parametrize("method,path", ADMIN_ROUTES)
    def test_missing_auth_header_returns_401(self, client, method, path):
        """Request with no Authorization header returns 401."""
        response = client.request(method, path)
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}

    @pytest.mark.parametrize("method,path", ADMIN_ROUTES)
    def test_malformed_auth_header_returns_401(self, client, method, path):
        """Request with malformed Authorization header returns 401."""
        response = client.request(method, path, headers={"Authorization": "Token badtoken"})
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}

    @pytest.mark.parametrize("method,path", ADMIN_ROUTES)
    def test_invalid_token_returns_401(self, client, method, path):
        """Request with a token not in the sessions table returns 401."""
        response = client.request(
            method, path,
            headers={"Authorization": "Bearer thisisnotavalidtoken"},
        )
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}


# ===========================================================================
# Property 8: API rejects unauthenticated admin requests
# ===========================================================================

_ADMIN_ENDPOINTS = [
    ("GET",    "/admin/ingredients"),
    ("POST",   "/admin/ingredients"),
    ("PATCH",  "/admin/ingredients/1"),
    ("GET",    "/admin/drinks"),
    ("POST",   "/admin/drinks"),
    ("PUT",    "/admin/drinks/1"),
    ("DELETE", "/admin/drinks/1"),
]

_token_st = st.text(
    alphabet=st.characters(
        whitelist_categories=("Lu", "Ll", "Nd"),
        max_codepoint=127,  # ASCII only — HTTP headers cannot carry non-ASCII bytes
    ),
    min_size=1,
    max_size=64,
)

_auth_header_st = st.one_of(
    # No Authorization header at all
    st.just({}),
    # Wrong scheme
    st.builds(lambda t: {"Authorization": f"Token {t}"}, _token_st),
    # Bearer with a random token that is never inserted into the sessions table
    st.builds(lambda t: {"Authorization": f"Bearer {t}"}, _token_st),
    # Empty Bearer value
    st.just({"Authorization": "Bearer "}),
    # Completely random header value
    st.builds(lambda t: {"Authorization": t}, _token_st),
)


@settings(max_examples=100)
@given(
    endpoint=st.sampled_from(_ADMIN_ENDPOINTS),
    headers=_auth_header_st,
)
def test_property_8_api_rejects_unauthenticated_admin_requests(endpoint, headers):
    """Property 8: API rejects unauthenticated admin requests.

    For any admin endpoint and any request that does not carry a valid session
    token, the API must return 401 with {"error": "Unauthorized"}.

    # Feature: drink-menu-recipe-book, Property 8: API rejects unauthenticated admin requests
    Validates: Requirements 4.6
    """
    method, path = endpoint
    conn = _make_db()

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        response = TestClient(app).request(method, path, headers=headers)

    assert response.status_code == 401, (
        f"{method} {path} with headers={headers!r} returned {response.status_code}, expected 401"
    )
    assert response.json() == {"error": "Unauthorized"}, (
        f"{method} {path} returned unexpected body: {response.json()!r}"
    )

    conn.close()


# ===========================================================================
# Unit tests: GET /admin/ingredients  (Requirements 5.1)
# ===========================================================================

class TestAdminListIngredients:
    """Unit tests for GET /admin/ingredients. Requirements 5.1"""

    def _auth_headers(self, client, db) -> dict:
        """Seed an admin, log in, and return auth headers."""
        seed_admin(db, username="admin", password="secret")
        token = client.post(
            "/auth/login", json={"username": "admin", "password": "secret"}
        ).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    def test_returns_all_ingredients_including_not_in_cabinet(self, db, client):
        """All ingredients are returned regardless of cabinet status. Requirements 5.1"""
        seed_ingredients(db, ("Tequila", True), ("Vodka", False), ("Rum", True))
        headers = self._auth_headers(client, db)
        data = client.get("/admin/ingredients", headers=headers).json()
        names = {item["name"] for item in data}
        assert names == {"Tequila", "Vodka", "Rum"}

    def test_returns_correct_json_shape(self, db, client):
        """Each ingredient has id, name, and in_cabinet fields. Requirements 5.1"""
        seed_ingredients(db, ("Gin", True))
        headers = self._auth_headers(client, db)
        data = client.get("/admin/ingredients", headers=headers).json()
        assert len(data) == 1
        assert {"id", "name", "in_cabinet"} <= data[0].keys()
        assert data[0]["name"] == "Gin"
        assert data[0]["in_cabinet"] is True

    def test_in_cabinet_false_is_boolean(self, db, client):
        """in_cabinet is a proper Python bool (False), not an integer 0. Requirements 5.1"""
        seed_ingredients(db, ("Whiskey", False))
        headers = self._auth_headers(client, db)
        data = client.get("/admin/ingredients", headers=headers).json()
        assert len(data) == 1
        assert data[0]["in_cabinet"] is False

    def test_returns_empty_list_when_no_ingredients(self, db, client):
        """Returns empty list when there are no ingredients. Requirements 5.1"""
        headers = self._auth_headers(client, db)
        assert client.get("/admin/ingredients", headers=headers).json() == []

    def test_returns_ingredients_ordered_by_name(self, db, client):
        """Results are ordered alphabetically by name. Requirements 5.1"""
        seed_ingredients(db, ("Rum", True), ("Gin", False), ("Absinthe", True))
        headers = self._auth_headers(client, db)
        data = client.get("/admin/ingredients", headers=headers).json()
        names = [item["name"] for item in data]
        assert names == sorted(names)


# ===========================================================================
# Unit tests: POST /admin/ingredients  (Requirements 5.3, 5.4)
# ===========================================================================

class TestAdminAddIngredient:
    """Unit tests for POST /admin/ingredients. Requirements 5.3, 5.4"""

    def _auth_headers(self, client, db) -> dict:
        """Seed an admin, log in, and return auth headers."""
        seed_admin(db, username="admin", password="secret")
        token = client.post(
            "/auth/login", json={"username": "admin", "password": "secret"}
        ).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    def test_creates_ingredient_and_returns_201_with_object(self, db, client):
        """Successful creation returns 201 with the new ingredient object. Requirements 5.3"""
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/ingredients", json={"name": "Cointreau"}, headers=headers
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Cointreau"
        assert data["in_cabinet"] is False
        assert isinstance(data["id"], int)

    def test_created_ingredient_is_persisted(self, db, client):
        """The new ingredient row exists in the database after creation. Requirements 5.3"""
        headers = self._auth_headers(client, db)
        client.post("/admin/ingredients", json={"name": "Cointreau"}, headers=headers)
        row = db.execute(
            "SELECT name, in_cabinet FROM ingredients WHERE name = ?", ("Cointreau",)
        ).fetchone()
        assert row is not None, "Ingredient was not persisted in the ingredients table"
        assert row[1] == 0  # in_cabinet defaults to false

    def test_created_ingredient_appears_in_admin_list(self, db, client):
        """After a successful POST, GET /admin/ingredients includes the new name. Requirements 5.3"""
        headers = self._auth_headers(client, db)
        client.post("/admin/ingredients", json={"name": "Cointreau"}, headers=headers)
        names = {item["name"] for item in client.get("/admin/ingredients", headers=headers).json()}
        assert "Cointreau" in names

    def test_created_ingredient_with_in_cabinet_true(self, db, client):
        """Passing in_cabinet: true stores and returns true. Requirements 5.3"""
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/ingredients",
            json={"name": "Grenadine", "in_cabinet": True},
            headers=headers,
        )
        assert response.status_code == 201
        assert response.json()["in_cabinet"] is True

    def test_duplicate_name_returns_409_with_error_body(self, db, client):
        """Submitting an existing name returns 409 with the duplicate error. Requirements 5.4"""
        seed_ingredients(db, ("Tequila", True))
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/ingredients", json={"name": "Tequila"}, headers=headers
        )
        assert response.status_code == 409
        assert response.json() == {"error": "Ingredient already exists"}

    def test_duplicate_name_is_case_and_space_sensitive(self, db, client):
        """A name differing only by case/whitespace is a distinct name (not a 409)."""
        seed_ingredients(db, ("Tequila", True))
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/ingredients", json={"name": "tequila"}, headers=headers
        )
        assert response.status_code == 201

    def test_surrounding_whitespace_is_trimmed_from_name(self, db, client):
        """A name with surrounding whitespace is stored trimmed. Requirements 5.3"""
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/ingredients", json={"name": "  Triple Sec  "}, headers=headers
        )
        assert response.status_code == 201
        assert response.json()["name"] == "Triple Sec"

    def test_missing_name_returns_400(self, db, client):
        """Omitting the name field returns 400 with a descriptive error. Requirements 5.3"""
        headers = self._auth_headers(client, db)
        response = client.post("/admin/ingredients", json={}, headers=headers)
        assert response.status_code == 400
        assert response.json() == {"error": "name is required"}

    def test_empty_name_returns_400(self, db, client):
        """An empty or whitespace-only name returns 400. Requirements 5.3"""
        headers = self._auth_headers(client, db)
        response = client.post("/admin/ingredients", json={"name": "   "}, headers=headers)
        assert response.status_code == 400
        assert response.json() == {"error": "name is required"}

    def test_non_string_name_returns_400(self, db, client):
        """A non-string name value returns 400. Requirements 5.3"""
        headers = self._auth_headers(client, db)
        response = client.post("/admin/ingredients", json={"name": 42}, headers=headers)
        assert response.status_code == 400
        assert response.json() == {"error": "name is required"}

    def test_non_boolean_in_cabinet_returns_400(self, db, client):
        """A non-boolean in_cabinet value returns 400. Requirements 5.3"""
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/ingredients",
            json={"name": "Cointreau", "in_cabinet": "yes"},
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "in_cabinet must be a boolean"}

    def test_malformed_json_body_returns_400(self, db, client):
        """A non-JSON body returns 400 Invalid request. Requirements 5.3"""
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/ingredients",
            content="not-json",
            headers={**headers, "Content-Type": "application/json"},
        )
        assert response.status_code == 400
        assert response.json() == {"error": "Invalid request"}

    def test_non_object_json_body_returns_400(self, db, client):
        """A JSON body that is not an object returns 400. Requirements 5.3"""
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/ingredients", json=["Cointreau"], headers=headers
        )
        assert response.status_code == 400
        assert response.json() == {"error": "Invalid request"}

    def test_duplicate_submission_does_not_add_second_row(self, db, client):
        """A rejected duplicate POST leaves exactly one row for that name. Requirements 5.4"""
        headers = self._auth_headers(client, db)
        client.post("/admin/ingredients", json={"name": "Cointreau"}, headers=headers)
        client.post("/admin/ingredients", json={"name": "Cointreau"}, headers=headers)
        count = db.execute(
            "SELECT COUNT(*) FROM ingredients WHERE name = ?", ("Cointreau",)
        ).fetchone()[0]
        assert count == 1

    def test_whitespace_padded_duplicate_name_returns_409(self, db, client):
        """A name equal to an existing name after trimming is still a duplicate. Requirements 5.4"""
        seed_ingredients(db, ("Tequila", True))
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/ingredients", json={"name": "  Tequila  "}, headers=headers
        )
        assert response.status_code == 409
        assert response.json() == {"error": "Ingredient already exists"}

    def test_duplicate_name_returns_non_empty_error_message(self, db, client):
        """The 409 body carries a non-empty error message the frontend can surface. Requirements 5.4"""
        seed_ingredients(db, ("Tequila", True))
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/ingredients", json={"name": "Tequila"}, headers=headers
        )
        assert response.status_code == 409
        assert response.json().get("error", "")


# ===========================================================================
# Unit tests: PATCH /admin/ingredients/:id  (Requirements 5.2)
# ===========================================================================

class TestAdminToggleIngredient:
    """Unit tests for PATCH /admin/ingredients/{ingredient_id}. Requirements 5.2"""

    def _auth_headers(self, client, db) -> dict:
        """Seed an admin, log in, and return auth headers."""
        seed_admin(db, username="admin", password="secret")
        token = client.post(
            "/auth/login", json={"username": "admin", "password": "secret"}
        ).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    def test_toggle_flips_in_cabinet_false_to_true(self, db, client):
        """Toggling an out-of-cabinet ingredient puts it in the cabinet. Requirements 5.2"""
        (ingredient_id,) = seed_ingredients(db, ("Vodka", False))
        headers = self._auth_headers(client, db)
        response = client.patch(f"/admin/ingredients/{ingredient_id}", headers=headers)
        assert response.status_code == 200
        assert response.json() == {"id": ingredient_id, "name": "Vodka", "in_cabinet": True}

    def test_toggle_flips_in_cabinet_true_to_false(self, db, client):
        """Toggling an in-cabinet ingredient removes it from the cabinet. Requirements 5.2"""
        (ingredient_id,) = seed_ingredients(db, ("Tequila", True))
        headers = self._auth_headers(client, db)
        response = client.patch(f"/admin/ingredients/{ingredient_id}", headers=headers)
        assert response.status_code == 200
        assert response.json() == {"id": ingredient_id, "name": "Tequila", "in_cabinet": False}

    def test_toggled_value_is_persisted(self, db, client):
        """The flipped cabinet status is stored in the database. Requirements 5.2"""
        (ingredient_id,) = seed_ingredients(db, ("Rum", True))
        headers = self._auth_headers(client, db)
        client.patch(f"/admin/ingredients/{ingredient_id}", headers=headers)
        row = db.execute(
            "SELECT in_cabinet FROM ingredients WHERE id = ?", (ingredient_id,)
        ).fetchone()
        assert row[0] == 0

    def test_toggle_twice_restores_original_status(self, db, client):
        """Two toggles return the ingredient to its original cabinet status. Requirements 5.2"""
        (ingredient_id,) = seed_ingredients(db, ("Gin", False))
        headers = self._auth_headers(client, db)
        client.patch(f"/admin/ingredients/{ingredient_id}", headers=headers)
        second = client.patch(f"/admin/ingredients/{ingredient_id}", headers=headers)
        assert second.status_code == 200
        assert second.json()["in_cabinet"] is False

    def test_toggle_nonexistent_ingredient_returns_404(self, db, client):
        """Patching an unknown ingredient id returns 404 Not found."""
        headers = self._auth_headers(client, db)
        response = client.patch("/admin/ingredients/9999", headers=headers)
        assert response.status_code == 404
        assert response.json() == {"error": "Not found"}

    def test_toggle_404_does_not_create_or_modify_rows(self, db, client):
        """A 404 PATCH leaves the ingredients table untouched."""
        headers = self._auth_headers(client, db)
        client.patch("/admin/ingredients/9999", headers=headers)
        count = db.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0]
        assert count == 0

    def test_toggle_only_changes_target_ingredient(self, db, client):
        """Toggling one ingredient leaves other ingredients' cabinet status intact."""
        vodka_id, tequila_id = seed_ingredients(db, ("Vodka", False), ("Tequila", True))
        headers = self._auth_headers(client, db)
        client.patch(f"/admin/ingredients/{vodka_id}", headers=headers)
        row = db.execute(
            "SELECT in_cabinet FROM ingredients WHERE id = ?", (tequila_id,)
        ).fetchone()
        assert row[0] == 1


# ===========================================================================
# Unit tests: GET /admin/drinks  (Requirements 8.1)
# ===========================================================================

class TestAdminListDrinks:
    """Unit tests for GET /admin/drinks. Requirements 8.1"""

    def _auth_headers(self, client, db) -> dict:
        """Seed an admin, log in, and return auth headers."""
        seed_admin(db, username="admin", password="secret")
        token = client.post(
            "/auth/login", json={"username": "admin", "password": "secret"}
        ).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    def test_returns_all_drinks_including_non_cabinet_ones(self, db, client):
        """Drinks whose ingredients are not all in the cabinet are still listed. Requirements 8.1"""
        seed_ingredients(db, ("Tequila", True), ("Vodka", False))
        margarita_id = seed_drink(db, name="Margarita", ingredient_names=("Tequila",))
        screwdriver_id = seed_drink(db, name="Screwdriver", ingredient_names=("Vodka",))
        both_id = seed_drink(db, name="Cosmopolitan", ingredient_names=("Tequila", "Vodka"))
        headers = self._auth_headers(client, db)
        data = client.get("/admin/drinks", headers=headers).json()
        returned_ids = {item["id"] for item in data}
        assert returned_ids == {margarita_id, screwdriver_id, both_id}

    def test_drink_with_no_ingredients_is_still_listed(self, db, client):
        """A drink row with no ingredient links still appears in the admin list. Requirements 8.1"""
        drink_id = seed_drink(db, name="Bottle Of Wine", ingredient_names=("Tequila",))
        conn = db
        conn.execute("DELETE FROM drink_ingredients WHERE drink_id = ?", (drink_id,))
        conn.commit()
        headers = self._auth_headers(client, db)
        data = client.get("/admin/drinks", headers=headers).json()
        assert {item["id"] for item in data} == {drink_id}

    def test_returns_correct_json_shape(self, db, client):
        """Each drink has exactly the list-item fields id, name, image_url, abv, is_favorite, recipe_type."""
        seed_drink(
            db, name="Margarita", abv=150, recipe_type="inline",
            image_url="https://example.com/margarita.jpg",
        )
        headers = self._auth_headers(client, db)
        data = client.get("/admin/drinks", headers=headers).json()
        assert len(data) == 1
        assert set(data[0].keys()) == {
            "id", "name", "image_url", "abv", "is_favorite", "recipe_type"
        }
        assert data[0]["name"] == "Margarita"
        assert data[0]["image_url"] == "https://example.com/margarita.jpg"
        assert data[0]["abv"] == 150
        assert data[0]["is_favorite"] is False
        assert data[0]["recipe_type"] == "inline"

    def test_is_favorite_flag_reflects_stored_value(self, db, client):
        """Stored favorite statuses are exposed as booleans on the admin list. Requirements 12.6"""
        seed_drink(db, name="Margarita", is_favorite=True)
        seed_drink(db, name="Mojito", is_favorite=False)
        headers = self._auth_headers(client, db)
        data = client.get("/admin/drinks", headers=headers).json()
        flags = {item["name"]: item["is_favorite"] for item in data}
        assert flags["Margarita"] is True
        assert flags["Mojito"] is False

    def test_abv_is_returned_raw_without_rescaling(self, db, client):
        """ABV is returned as the stored integer, not divided by 10. Requirements 8.1"""
        seed_drink(db, name="Beer", abv=50)
        headers = self._auth_headers(client, db)
        data = client.get("/admin/drinks", headers=headers).json()
        assert data[0]["abv"] == 50

    def test_returns_drinks_of_both_recipe_types(self, db, client):
        """Both inline and link drinks appear in the listing. Requirements 8.1"""
        seed_drink(db, name="Mojito", recipe_type="inline")
        seed_drink(db, name="Negroni", recipe_type="link", instructions=None,
                   url="https://example.com/negroni")
        headers = self._auth_headers(client, db)
        data = client.get("/admin/drinks", headers=headers).json()
        types = {item["recipe_type"] for item in data}
        assert types == {"inline", "link"}

    def test_returns_empty_list_when_no_drinks(self, db, client):
        """Returns an empty list when the drinks table is empty. Requirements 8.1"""
        headers = self._auth_headers(client, db)
        assert client.get("/admin/drinks", headers=headers).json() == []

    def test_returns_drinks_ordered_by_name(self, db, client):
        """Results are ordered alphabetically by name. Requirements 8.1"""
        seed_drink(db, name="Rum Punch")
        seed_drink(db, name="Gin Fizz")
        seed_drink(db, name="Absinthe Frappe")
        headers = self._auth_headers(client, db)
        data = client.get("/admin/drinks", headers=headers).json()
        names = [item["name"] for item in data]
        assert names == sorted(names)

    def test_missing_auth_header_returns_401(self, db, client):
        """Request without an Authorization header returns 401. Requirements 8.1"""
        seed_drink(db, name="Margarita")
        response = client.get("/admin/drinks")
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}


# ===========================================================================
# Property 10: Cabinet toggle round-trip
# ===========================================================================

@settings(max_examples=100, deadline=None)
@given(
    name=_name_st,
    in_cabinet=st.booleans(),
)
def test_property_10_cabinet_toggle_round_trip(name, in_cabinet):
    """Property 10: Cabinet toggle round-trip.

    For any ingredient, calling PATCH /admin/ingredients/:id to toggle its
    in_cabinet status results in the stored value being the logical opposite
    of its previous value — in the PATCH response, in the admin ingredient
    listing, and in the underlying database row.

    # Feature: drink-menu-recipe-book, Property 10: Cabinet toggle round-trip
    Validates: Requirements 5.2
    """
    conn = _make_db()
    # Seed an admin plus a pre-issued session token (bcrypt login per example
    # is too slow for Hypothesis's per-example deadline; the real session
    # validation in _require_auth still runs against this row).
    admin_id = conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        ("admin", "unused-hash"),
    ).lastrowid
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    conn.execute(
        "INSERT INTO sessions (token, admin_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        ("prop10-session-token", admin_id, datetime.utcnow().isoformat(), expires),
    )
    conn.commit()

    # Seed the ingredient under test with the generated cabinet status
    cur = conn.execute(
        "INSERT INTO ingredients (name, in_cabinet) VALUES (?, ?)",
        (name, 1 if in_cabinet else 0),
    )
    ingredient_id = cur.lastrowid
    conn.commit()

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)
        headers = {"Authorization": "Bearer prop10-session-token"}


        # Toggle the ingredient's cabinet status
        response = client.patch(f"/admin/ingredients/{ingredient_id}", headers=headers)
        assert response.status_code == 200, (
            f"PATCH /admin/ingredients/{ingredient_id} returned {response.status_code}"
        )
        expected = not in_cabinet
        assert response.json()["in_cabinet"] is expected, (
            f"PATCH response in_cabinet={response.json()['in_cabinet']!r}, "
            f"expected {expected}"
        )

        # The stored value must be the logical opposite of the previous value,
        # as observed through the admin ingredient listing.
        listing = client.get("/admin/ingredients", headers=headers).json()
        matches = [item for item in listing if item["id"] == ingredient_id]
        assert len(matches) == 1, (
            f"Ingredient id={ingredient_id} should appear exactly once in "
            f"GET /admin/ingredients"
        )
        assert matches[0]["in_cabinet"] is expected, (
            f"GET /admin/ingredients shows in_cabinet="
            f"{matches[0]['in_cabinet']!r}, expected {expected}"
        )

        # And as observed in the underlying database row.
        row = conn.execute(
            "SELECT in_cabinet FROM ingredients WHERE id = ?", (ingredient_id,)
        ).fetchone()
        assert bool(row[0]) is expected, (
            f"Stored in_cabinet={row[0]!r}, expected the opposite of {in_cabinet}"
        )

    conn.close()


# ===========================================================================
# Property 11: Add ingredient round-trip
# ===========================================================================

_existing_names_st = st.lists(
    _name_st, min_size=0, max_size=5
).filter(lambda lst: len(set(lst)) == len(lst))

_padding_st = st.text(alphabet=" \t", min_size=0, max_size=3)


@settings(max_examples=100, deadline=None)
@given(
    existing=_existing_names_st,
    name=_name_st,
    pad_left=_padding_st,
    pad_right=_padding_st,
    in_cabinet=st.booleans(),
)
def test_property_11_add_ingredient_round_trip(
    existing, name, pad_left, pad_right, in_cabinet
):
    """Property 11: Add ingredient round-trip.

    For any valid unique ingredient name, after POST /admin/ingredients
    succeeds, the ingredient should appear in the list returned by
    GET /admin/ingredients — exactly once, with the submitted (trimmed)
    name and the submitted cabinet status — alongside every ingredient
    that already existed.

    # Feature: drink-menu-recipe-book, Property 11: Add ingredient round-trip
    Validates: Requirements 5.3
    """
    # "Unique" means distinct from every name already stored in the system.
    assume(name not in existing)

    conn = _make_db()
    # Seed an admin plus a pre-issued session token (bcrypt login per example
    # is too slow for Hypothesis's per-example deadline; the real session
    # validation in _require_auth still runs against this row).
    admin_id = conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        ("admin", "unused-hash"),
    ).lastrowid
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    conn.execute(
        "INSERT INTO sessions (token, admin_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        ("prop11-session-token", admin_id, datetime.utcnow().isoformat(), expires),
    )
    conn.commit()

    # Pre-seeded ingredients the new name must not collide with
    for existing_name in existing:
        conn.execute(
            "INSERT INTO ingredients (name, in_cabinet) VALUES (?, ?)",
            (existing_name, 1),
        )
    conn.commit()

    submitted_name = f"{pad_left}{name}{pad_right}"

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)
        headers = {"Authorization": "Bearer prop11-session-token"}

        response = client.post(
            "/admin/ingredients",
            json={"name": submitted_name, "in_cabinet": in_cabinet},
            headers=headers,
        )
        assert response.status_code == 201, (
            f"POST /admin/ingredients with name={submitted_name!r} returned "
            f"{response.status_code}: {response.json()!r}"
        )
        created = response.json()
        assert created["name"] == name, (
            f"POST response name={created['name']!r}, expected trimmed {name!r}"
        )
        assert created["in_cabinet"] is in_cabinet

        # Round-trip: the new ingredient must appear in the admin listing.
        listing = client.get("/admin/ingredients", headers=headers)
        assert listing.status_code == 200
        items = listing.json()
        matches = [item for item in items if item["name"] == name]
        assert len(matches) == 1, (
            f"Ingredient name={name!r} appears {len(matches)} times in "
            f"GET /admin/ingredients, expected exactly once"
        )
        assert matches[0]["id"] == created["id"], (
            f"Listed ingredient id={matches[0]['id']!r} does not match the "
            f"created ingredient id={created['id']!r}"
        )
        assert matches[0]["in_cabinet"] is in_cabinet

        # The listing must still contain every pre-existing ingredient.
        listed_names = {item["name"] for item in items}
        expected_names = set(existing)
        expected_names.add(name)
        assert listed_names == expected_names, (
            f"GET /admin/ingredients returned names {listed_names!r}, expected "
            f"{expected_names!r}"
        )

    conn.close()


# ===========================================================================
# Property 15: Admin recipe list shows all drinks
# ===========================================================================

@settings(max_examples=100, deadline=None)
@given(
    ingredients=st.lists(_ingredient_st, min_size=1, max_size=8).filter(
        lambda lst: len({i["name"] for i in lst}) == len(lst)
    ),
    drinks_seed=st.data(),
)
def test_property_15_admin_recipe_list_shows_all_drinks(ingredients, drinks_seed):
    """Property 15: Admin recipe list shows all drinks.

    For any set of drinks in the database regardless of cabinet ingredient
    availability, an authenticated GET /admin/drinks returns every drink —
    no more, no less — with each drink's list-item fields intact.

    # Feature: drink-menu-recipe-book, Property 15: Admin recipe list shows all drinks
    Validates: Requirements 8.1
    """
    num_ingredients = len(ingredients)
    drinks = drinks_seed.draw(st.lists(_drink_st(num_ingredients), min_size=0, max_size=6))

    conn = _make_db()
    # Seed an admin plus a pre-issued session token (bcrypt login per example
    # is too slow for Hypothesis's per-example deadline; the real session
    # validation in _require_auth still runs against this row).
    admin_id = conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        ("admin", "unused-hash"),
    ).lastrowid
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    conn.execute(
        "INSERT INTO sessions (token, admin_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        ("prop15-session-token", admin_id, datetime.utcnow().isoformat(), expires),
    )
    conn.commit()

    ingredient_ids = []
    for ing in ingredients:
        cur = conn.execute(
            "INSERT INTO ingredients (name, in_cabinet) VALUES (?, ?)",
            (ing["name"], 1 if ing["in_cabinet"] else 0),
        )
        ingredient_ids.append(cur.lastrowid)
    conn.commit()

    drink_ids = []
    for drink in drinks:
        cur = conn.execute(
            "INSERT INTO drinks (name, image_url, abv, is_favorite, recipe_type) "
            "VALUES (?, ?, ?, ?, ?)",
            (drink["name"], None, drink["abv"],
             1 if drink["is_favorite"] else 0, drink["recipe_type"]),
        )
        drink_id = cur.lastrowid
        drink_ids.append(drink_id)
        for idx in drink["ingredient_indices"]:
            conn.execute(
                "INSERT INTO drink_ingredients (drink_id, ingredient_id) VALUES (?, ?)",
                (drink_id, ingredient_ids[idx]),
            )
    conn.commit()

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)
        headers = {"Authorization": "Bearer prop15-session-token"}

        response = client.get("/admin/drinks", headers=headers)
        assert response.status_code == 200, (
            f"GET /admin/drinks returned {response.status_code}: {response.json()!r}"
        )
        items = response.json()

        returned_ids = [item["id"] for item in items]
        assert sorted(returned_ids) == sorted(drink_ids), (
            f"GET /admin/drinks returned ids {sorted(returned_ids)!r}, expected every "
            f"drink id in the system {sorted(drink_ids)!r} regardless of cabinet state"
        )

        # Each returned drink must carry its stored list-item fields intact.
        by_id = {drink_id: drink for drink, drink_id in zip(drinks, drink_ids)}
        for item in items:
            drink = by_id[item["id"]]
            assert item["name"] == drink["name"]
            assert item["abv"] == drink["abv"]
            assert item["recipe_type"] == drink["recipe_type"]
            # Requirement 12.6: favorite status is exposed and matches the stored value
            assert item["is_favorite"] is drink["is_favorite"]

    conn.close()


# ===========================================================================
# Unit tests: POST /admin/drinks  (Requirements 6.2, 7.2, 10.1, 10.2, 10.4, 12.6)
# ===========================================================================

class TestAdminCreateDrink:
    """Unit tests for POST /admin/drinks."""

    def _auth_headers(self, client, db) -> dict:
        """Seed an admin, log in, and return auth headers."""
        seed_admin(db, username="admin", password="secret")
        token = client.post(
            "/auth/login", json={"username": "admin", "password": "secret"}
        ).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    def _seed(self, db):
        return seed_ingredients(db, ("Tequila", True), ("Lime Juice", True))

    def test_creates_inline_drink_and_returns_201(self, db, client):
        """A valid inline payload returns 201 with the created drink JSON. Requirements 6.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita",
                "image_url": "https://example.com/m.jpg",
                "abv": 150,
                "recipe_type": "inline",
                "ingredients": ["Tequila", "Lime Juice"],
                "instructions": "Shake well.\nServe cold.",
            },
            headers=headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Margarita"
        assert data["image_url"] == "https://example.com/m.jpg"
        assert data["abv"] == 150
        assert data["recipe_type"] == "inline"
        assert data["instructions"] == "Shake well.\nServe cold."
        assert sorted(data["ingredients"]) == ["Lime Juice", "Tequila"]
        assert data["is_favorite"] is False

    def test_creates_link_drink_and_returns_201(self, db, client):
        """A valid link payload returns 201 with the created drink JSON. Requirements 7.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Mojito",
                "abv": 80,
                "recipe_type": "link",
                "ingredients": [{"name": "Tequila"}],
                "url": "https://example.com/mojito",
            },
            headers=headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["recipe_type"] == "link"
        assert data["url"] == "https://example.com/mojito"
        assert data["instructions"] is None
        assert data["ingredients"] == ["Tequila"]

    def test_created_drink_is_persisted_with_recipe_and_links(self, db, client):
        """Drink, recipe, and ingredient-link rows are stored. Requirements 6.2, 10.1"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": ["Tequila"], "instructions": "Shake.",
            },
            headers=headers,
        )
        drink_row = db.execute(
            "SELECT id, abv, recipe_type FROM drinks WHERE name = ?", ("Margarita",)
        ).fetchone()
        assert drink_row is not None
        assert drink_row[1] == 150
        assert drink_row[2] == "inline"
        recipe_row = db.execute(
            "SELECT instructions, url FROM recipes WHERE drink_id = ?", (drink_row[0],)
        ).fetchone()
        assert recipe_row is not None
        assert recipe_row[0] == "Shake."
        assert recipe_row[1] is None
        link_count = db.execute(
            "SELECT COUNT(*) FROM drink_ingredients WHERE drink_id = ?", (drink_row[0],)
        ).fetchone()[0]
        assert link_count == 1

    def test_created_drink_visible_via_public_detail_endpoint(self, db, client):
        """A created drink can be fetched back via GET /drinks/:id. Requirements 6.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        created = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": ["Tequila", "Lime Juice"],
                "instructions": "Shake.",
            },
            headers=headers,
        ).json()
        detail = client.get(f"/drinks/{created['id']}").json()
        assert detail["name"] == "Margarita"
        assert detail["instructions"] == "Shake."
        assert sorted(detail["ingredients"]) == ["Lime Juice", "Tequila"]

    def test_is_favorite_true_is_persisted_and_returned(self, db, client):
        """Passing is_favorite: true stores and returns true. Requirements 12.6"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": ["Tequila"], "instructions": "Shake.",
                "is_favorite": True,
            },
            headers=headers,
        )
        assert response.status_code == 201
        assert response.json()["is_favorite"] is True
        row = db.execute(
            "SELECT is_favorite FROM drinks WHERE name = ?", ("Margarita",)
        ).fetchone()
        assert row[0] == 1

    def test_is_favorite_defaults_to_false_when_omitted(self, db, client):
        """Omitting is_favorite defaults to false in response and storage. Requirements 12.6"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": ["Tequila"], "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 201
        assert response.json()["is_favorite"] is False
        row = db.execute(
            "SELECT is_favorite FROM drinks WHERE name = ?", ("Margarita",)
        ).fetchone()
        assert row[0] == 0

    # --- validation errors ---------------------------------------------------

    def test_missing_name_returns_400(self, db, client):
        """Omitting name returns 400 with a descriptive error. Requirements 10.1, 10.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "abv": 150, "recipe_type": "inline",
                "ingredients": ["Tequila"], "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "name is required"}

    def test_missing_abv_returns_400(self, db, client):
        """Omitting abv returns 400 with a descriptive error. Requirements 10.1, 10.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "recipe_type": "inline",
                "ingredients": ["Tequila"], "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "abv is required"}

    @pytest.mark.parametrize("abv", [-1, 1001, 5000])
    def test_abv_out_of_range_returns_400(self, db, client, abv):
        """ABV outside 0-1000 returns 400. Requirements 10.4"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": abv, "recipe_type": "inline",
                "ingredients": ["Tequila"], "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "abv must be between 0 and 1000"}

    def test_abv_boundary_values_are_accepted(self, db, client):
        """ABV of exactly 0 and 1000 is accepted. Requirements 10.4"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        for abv in (0, 1000):
            response = client.post(
                "/admin/drinks",
                json={
                    "name": f"Drink {abv}", "abv": abv, "recipe_type": "inline",
                    "ingredients": ["Tequila"], "instructions": "Shake.",
                },
                headers=headers,
            )
            assert response.status_code == 201
            assert response.json()["abv"] == abv

    def test_missing_recipe_type_returns_400(self, db, client):
        """Omitting recipe_type returns 400. Requirements 10.1, 10.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150,
                "ingredients": ["Tequila"], "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "recipe_type must be 'inline' or 'link'"}

    def test_invalid_recipe_type_returns_400(self, db, client):
        """A recipe_type outside the enum returns 400. Requirements 10.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "video",
                "ingredients": ["Tequila"], "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "recipe_type must be 'inline' or 'link'"}

    def test_missing_ingredients_returns_400(self, db, client):
        """Omitting the ingredients list returns 400. Requirements 10.1, 10.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "at least one valid ingredient is required"}

    def test_empty_ingredients_list_returns_400(self, db, client):
        """An empty ingredients list returns 400. Requirements 10.1"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": [], "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "at least one valid ingredient is required"}

    def test_unknown_ingredient_name_returns_400(self, db, client):
        """An ingredient name that does not exist returns 400. Requirements 10.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": ["Tequila", "Nonexistent"], "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "at least one valid ingredient is required"}

    def test_unknown_ingredient_id_returns_400(self, db, client):
        """An ingredient id that does not exist returns 400. Requirements 10.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": [9999], "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "at least one valid ingredient is required"}

    def test_inline_without_instructions_returns_400(self, db, client):
        """Inline recipes must carry instructions text. Requirements 6.2, 10.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": ["Tequila"],
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "instructions is required"}

    def test_link_without_url_returns_400(self, db, client):
        """Link recipes must carry a url. Requirements 7.2, 10.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Mojito", "abv": 80, "recipe_type": "link",
                "ingredients": ["Tequila"], "url": "   ",
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "url is required"}

    def test_rejected_request_creates_no_rows(self, db, client):
        """A rejected POST persists no drink, recipe, or link rows. Requirements 10.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        client.post(
            "/admin/drinks",
            json={"name": "Margarita", "abv": 5000, "recipe_type": "inline",
                  "ingredients": ["Tequila"], "instructions": "Shake."},
            headers=headers,
        )
        assert db.execute("SELECT COUNT(*) FROM drinks").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM drink_ingredients").fetchone()[0] == 0

    def test_non_boolean_is_favorite_returns_400(self, db, client):
        """A non-boolean is_favorite value returns 400. Requirements 10.2"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": ["Tequila"], "instructions": "Shake.",
                "is_favorite": "yes",
            },
            headers=headers,
        )
        assert response.status_code == 400
        assert response.json() == {"error": "is_favorite must be a boolean"}

    def test_malformed_json_body_returns_400(self, db, client):
        """A non-JSON body returns 400 Invalid request. Requirements 10.2"""
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            content="not-json",
            headers={**headers, "Content-Type": "application/json"},
        )
        assert response.status_code == 400
        assert response.json() == {"error": "Invalid request"}

    def test_ingredient_ids_are_accepted_as_entries(self, db, client):
        """Ingredient entries may be raw ids as well as names or dicts."""
        tequila_id, lime_id = self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.post(
            "/admin/drinks",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": [tequila_id, {"id": lime_id}],
                "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 201
        assert sorted(response.json()["ingredients"]) == ["Lime Juice", "Tequila"]


# ===========================================================================
# Unit tests: PUT /admin/drinks/{drink_id}  (Requirements 8.3, 12.5, 12.6)
# ===========================================================================

class TestAdminUpdateDrink:
    """Unit tests for PUT /admin/drinks/{drink_id}."""

    def _auth_headers(self, client, db) -> dict:
        """Seed an admin, log in, and return auth headers."""
        seed_admin(db, username="admin", password="secret")
        token = client.post(
            "/auth/login", json={"username": "admin", "password": "secret"}
        ).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    def _seed(self, db):
        return seed_ingredients(db, ("Tequila", True), ("Lime Juice", True), ("Rum", True))

    def test_updates_drink_and_round_trips_via_public_detail(self, db, client):
        """A valid payload returns 200 and GET /drinks/:id reflects the update. Requirements 8.3"""
        self._seed(db)
        drink_id = seed_drink(db, name="Margarita", abv=150, recipe_type="inline",
                              image_url="https://example.com/old.jpg",
                              instructions="Old instructions.",
                              ingredient_names=("Tequila", "Lime Juice"))
        headers = self._auth_headers(client, db)
        response = client.put(
            f"/admin/drinks/{drink_id}",
            json={
                "name": "New Name",
                "image_url": "https://example.com/new.jpg",
                "abv": 420,
                "recipe_type": "inline",
                "ingredients": ["Rum"],
                "instructions": "New instructions.",
            },
            headers=headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == drink_id  # the drink's id never changes
        assert data["name"] == "New Name"
        assert data["image_url"] == "https://example.com/new.jpg"
        assert data["abv"] == 420
        assert data["recipe_type"] == "inline"
        assert data["instructions"] == "New instructions."
        assert data["url"] is None
        assert data["ingredients"] == ["Rum"]
        assert data["is_favorite"] is False

        detail = client.get(f"/drinks/{drink_id}").json()
        assert detail["name"] == "New Name"
        assert detail["abv"] == 420
        assert detail["instructions"] == "New instructions."
        assert detail["ingredients"] == ["Rum"]

    def test_favorite_toggle_persists_and_inverts_stored_value(self, db, client):
        """Passing is_favorite inverts the stored favorite status. Requirements 12.5, 12.6"""
        self._seed(db)
        drink_id = seed_drink(db, name="Margarita", is_favorite=True,
                              ingredient_names=("Tequila",))
        headers = self._auth_headers(client, db)
        response = client.put(
            f"/admin/drinks/{drink_id}",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": ["Tequila"], "instructions": "Shake.",
                "is_favorite": False,
            },
            headers=headers,
        )
        assert response.status_code == 200
        assert response.json()["is_favorite"] is False
        row = db.execute(
            "SELECT is_favorite FROM drinks WHERE id = ?", (drink_id,)
        ).fetchone()
        assert row[0] == 0
        assert client.get(f"/drinks/{drink_id}").json()["is_favorite"] is False

        again = client.put(
            f"/admin/drinks/{drink_id}",
            json={
                "name": "Margarita", "abv": 150, "recipe_type": "inline",
                "ingredients": ["Tequila"], "instructions": "Shake.",
                "is_favorite": True,
            },
            headers=headers,
        )
        assert again.status_code == 200
        assert again.json()["is_favorite"] is True

    def test_recipe_type_switch_nulls_unused_column(self, db, client):
        """Switching inline to link updates url and clears instructions. Requirements 8.3"""
        self._seed(db)
        drink_id = seed_drink(db, recipe_type="inline", instructions="Old steps.",
                              url=None, ingredient_names=("Tequila",))
        headers = self._auth_headers(client, db)
        response = client.put(
            f"/admin/drinks/{drink_id}",
            json={
                "name": "Mojito", "abv": 80, "recipe_type": "link",
                "ingredients": ["Tequila"], "url": "https://example.com/mojito",
            },
            headers=headers,
        )
        assert response.status_code == 200
        assert response.json()["recipe_type"] == "link"
        assert response.json()["url"] == "https://example.com/mojito"
        assert response.json()["instructions"] is None
        recipe_row = db.execute(
            "SELECT instructions, url FROM recipes WHERE drink_id = ?", (drink_id,)
        ).fetchone()
        assert recipe_row[0] is None
        assert recipe_row[1] == "https://example.com/mojito"
        detail = client.get(f"/drinks/{drink_id}").json()
        assert detail["recipe_type"] == "link"
        assert detail["url"] == "https://example.com/mojito"

    def test_ingredient_links_are_fully_replaced(self, db, client):
        """The update replaces the drink's ingredient links wholesale. Requirements 8.3"""
        self._seed(db)
        drink_id = seed_drink(db, ingredient_names=("Tequila", "Lime Juice"))
        headers = self._auth_headers(client, db)
        response = client.put(
            f"/admin/drinks/{drink_id}",
            json={
                "name": "Daiquiri", "abv": 120, "recipe_type": "inline",
                "ingredients": ["Rum"], "instructions": "Blend.",
            },
            headers=headers,
        )
        assert response.status_code == 200
        assert response.json()["ingredients"] == ["Rum"]
        link_rows = db.execute(
            "SELECT ingredient_id FROM drink_ingredients WHERE drink_id = ?",
            (drink_id,),
        ).fetchall()
        assert len(link_rows) == 1

    def test_nonexistent_drink_returns_404(self, db, client):
        """Updating an unknown drink id returns 404 Not found. Requirements 8.3"""
        self._seed(db)
        headers = self._auth_headers(client, db)
        response = client.put(
            "/admin/drinks/9999",
            json={
                "name": "Ghost", "abv": 50, "recipe_type": "inline",
                "ingredients": ["Tequila"], "instructions": "Shake.",
            },
            headers=headers,
        )
        assert response.status_code == 404
        assert response.json() == {"error": "Not found"}

    def test_rejected_update_leaves_stored_drink_unchanged(self, db, client):
        """A 400 update modifies no drink, recipe, or link rows. Requirements 10.2"""
        self._seed(db)
        drink_id = seed_drink(db, name="Margarita", abv=150, recipe_type="inline",
                              instructions="Keep me.",
                              ingredient_names=("Tequila", "Lime Juice"))
        stored_drink = db.execute(
            "SELECT name, abv, recipe_type FROM drinks WHERE id = ?", (drink_id,)
        ).fetchone()
        headers = self._auth_headers(client, db)
        base = {
            "name": "Should Not Persist", "abv": 999, "recipe_type": "inline",
            "ingredients": ["Rum"], "instructions": "Nope.",
        }
        invalid_payloads = [
            {k: v for k, v in base.items() if k != "name"},
            {k: v for k, v in base.items() if k != "abv"},
            {k: v for k, v in base.items() if k != "recipe_type"},
            {k: v for k, v in base.items() if k != "ingredients"},
            {**base, "ingredients": []},
            {**base, "abv": 1001},
            {k: v for k, v in base.items() if k != "instructions"},
        ]
        for payload in invalid_payloads:
            response = client.put(
                f"/admin/drinks/{drink_id}", json=payload, headers=headers
            )
            assert response.status_code == 400, (
                f"PUT with payload={payload!r} returned {response.status_code}"
            )
            assert response.json().get("error")
        row = db.execute(
            "SELECT name, abv, recipe_type FROM drinks WHERE id = ?", (drink_id,)
        ).fetchone()
        assert tuple(row) == tuple(stored_drink)
        link_count = db.execute(
            "SELECT COUNT(*) FROM drink_ingredients WHERE drink_id = ?", (drink_id,)
        ).fetchone()[0]
        assert link_count == 2
        assert db.execute("SELECT COUNT(*) FROM drinks").fetchone()[0] == 1

    def test_malformed_json_body_returns_400(self, db, client):
        """A non-JSON body returns 400 Invalid request. Requirements 10.2"""
        headers = self._auth_headers(client, db)
        response = client.put(
            "/admin/drinks/1",
            content="not-json",
            headers={**headers, "Content-Type": "application/json"},
        )
        assert response.status_code == 400
        assert response.json() == {"error": "Invalid request"}

    def test_update_requires_authentication(self, db, client):
        """PUT without an auth header returns 401. Requirements 4.6"""
        self._seed(db)
        drink_id = seed_drink(db, ingredient_names=("Tequila",))
        response = client.put(
            f"/admin/drinks/{drink_id}",
            json={
                "name": "X", "abv": 10, "recipe_type": "inline",
                "ingredients": ["Tequila"], "instructions": "Shake.",
            },
        )
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}


# ===========================================================================
# Shared strategies for drink creation round-trip properties
# ===========================================================================

_instructions_st = (
    st.text(min_size=1, max_size=200)
    .map(lambda s: s.strip())
    .filter(lambda s: s != "")
)

_image_url_st = st.one_of(
    st.none(),
    st.text(min_size=0, max_size=2048),
)


def _iso_like(value) -> bool:
    """True when the DictCursor shim would coerce *value* to a datetime.

    The shim mimics the MySQL driver by parsing ISO datetime strings; such
    values cannot round-trip as plain strings, so they are excluded from the
    generated input space.
    """
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return False
    return True


# ===========================================================================
# Property 14: Link drink creation round-trip
# ===========================================================================

_url_st = (
    st.text(min_size=1, max_size=2048)
    .map(lambda s: s.strip())
    .filter(lambda s: s != "")
)


@settings(max_examples=100, deadline=None)
@given(
    ingredients=st.lists(_ingredient_st, min_size=1, max_size=6).filter(
        lambda lst: len({i["name"] for i in lst}) == len(lst)
    ),
    name=_name_st,
    abv=st.integers(min_value=0, max_value=1000),
    url=_url_st,
    is_favorite=st.booleans(),
    image_url=_image_url_st,
    chosen_seed=st.data(),
)
def test_property_14_link_drink_creation_round_trip(
    ingredients, name, abv, url, is_favorite, image_url, chosen_seed
):
    """Property 14: Link drink creation round-trip.

    For any valid link drink payload (name, ABV, at least one ingredient, url),
    after POST /admin/drinks succeeds, GET /drinks/:id returns a drink with
    matching name, ABV, recipe type "link", and url — regardless of the cabinet
    status of its ingredients.

    # Feature: drink-menu-recipe-book, Property 14: Link drink creation round-trip
    Validates: Requirements 7.2
    """
    # Exclude values the DictCursor shim would coerce to datetimes, so every
    # generated string round-trips as a string.
    assume(not _iso_like(name))
    assume(not _iso_like(url))
    assume(not _iso_like(image_url))
    assume(all(not _iso_like(ing["name"]) for ing in ingredients))

    num_ingredients = len(ingredients)
    chosen_indices = chosen_seed.draw(
        st.lists(
            st.integers(min_value=0, max_value=num_ingredients - 1),
            min_size=1,
            max_size=min(4, num_ingredients),
            unique=True,
        )
    )
    # Reference each chosen ingredient by id or by name, arbitrarily.
    use_id = chosen_seed.draw(st.lists(st.booleans(), min_size=len(chosen_indices),
                                        max_size=len(chosen_indices)))

    conn = _make_db()
    # Seed an admin plus a pre-issued session token (bcrypt login per example
    # is too slow for Hypothesis's per-example deadline; the real session
    # validation in _require_auth still runs against this row).
    admin_id = conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        ("admin", "unused-hash"),
    ).lastrowid
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    conn.execute(
        "INSERT INTO sessions (token, admin_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        ("prop14-session-token", admin_id, datetime.utcnow().isoformat(), expires),
    )
    conn.commit()

    ingredient_ids = []
    for ing in ingredients:
        cur = conn.execute(
            "INSERT INTO ingredients (name, in_cabinet) VALUES (?, ?)",
            (ing["name"], 1 if ing["in_cabinet"] else 0),
        )
        ingredient_ids.append(cur.lastrowid)
    conn.commit()

    payload = {
        "name": name,
        "image_url": image_url,
        "abv": abv,
        "recipe_type": "link",
        "is_favorite": is_favorite,
        "url": url,
        "ingredients": [
            ingredient_ids[idx] if as_id else ingredients[idx]["name"]
            for idx, as_id in zip(chosen_indices, use_id)
        ],
    }

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)
        headers = {"Authorization": "Bearer prop14-session-token"}

        response = client.post("/admin/drinks", json=payload, headers=headers)
        assert response.status_code == 201, (
            f"POST /admin/drinks with payload={payload!r} returned "
            f"{response.status_code}: {response.json()!r}"
        )
        created = response.json()

        # The POST response itself matches the submitted payload fields.
        assert created["name"] == name
        assert created["image_url"] == image_url
        assert created["abv"] == abv
        assert created["recipe_type"] == "link"
        assert created["is_favorite"] is is_favorite
        assert created["url"] == url
        assert created["instructions"] is None
        expected_names = sorted(ingredients[idx]["name"] for idx in chosen_indices)
        assert sorted(created["ingredients"]) == expected_names

        # Round-trip through the public detail endpoint, regardless of the
        # cabinet status of the drink's ingredients.
        detail_response = client.get(f"/drinks/{created['id']}")
        assert detail_response.status_code == 200, (
            f"GET /drinks/{created['id']} returned {detail_response.status_code}"
        )
        detail = detail_response.json()
        assert detail["id"] == created["id"]
        assert detail["name"] == name
        assert detail["image_url"] == image_url
        assert detail["abv"] == abv
        assert detail["recipe_type"] == "link"
        assert detail["is_favorite"] is is_favorite
        assert detail["url"] == url
        assert detail["instructions"] is None
        assert sorted(detail["ingredients"]) == expected_names

    conn.close()


# ===========================================================================
# Property 12: Inline drink creation round-trip
# ===========================================================================

@settings(max_examples=100, deadline=None)
@given(
    ingredients=st.lists(_ingredient_st, min_size=1, max_size=6).filter(
        lambda lst: len({i["name"] for i in lst}) == len(lst)
    ),
    name=_name_st,
    abv=st.integers(min_value=0, max_value=1000),
    instructions=_instructions_st,
    is_favorite=st.booleans(),
    image_url=_image_url_st,
    chosen_seed=st.data(),
)
def test_property_12_inline_drink_creation_round_trip(
    ingredients, name, abv, instructions, is_favorite, image_url, chosen_seed
):
    """Property 12: Inline drink creation round-trip.

    For any valid inline drink payload (name, ABV, at least one ingredient,
    instructions), after POST /admin/drinks succeeds, GET /drinks/:id returns
    a drink with matching name, ABV, recipe type "inline", instructions,
    favorite status, image URL, and ingredient list.

    # Feature: drink-menu-recipe-book, Property 12: Inline drink creation round-trip
    Validates: Requirements 6.2
    """
    # Exclude values the DictCursor shim would coerce to datetimes, so every
    # generated string round-trips as a string.
    assume(not _iso_like(name))
    assume(not _iso_like(instructions))
    assume(not _iso_like(image_url))
    assume(all(not _iso_like(ing["name"]) for ing in ingredients))

    num_ingredients = len(ingredients)
    chosen_indices = chosen_seed.draw(
        st.lists(
            st.integers(min_value=0, max_value=num_ingredients - 1),
            min_size=1,
            max_size=min(4, num_ingredients),
            unique=True,
        )
    )
    # Reference each chosen ingredient by id or by name, arbitrarily.
    use_id = chosen_seed.draw(st.lists(st.booleans(), min_size=len(chosen_indices),
                                        max_size=len(chosen_indices)))

    conn = _make_db()
    # Seed an admin plus a pre-issued session token (bcrypt login per example
    # is too slow for Hypothesis's per-example deadline; the real session
    # validation in _require_auth still runs against this row).
    admin_id = conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        ("admin", "unused-hash"),
    ).lastrowid
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    conn.execute(
        "INSERT INTO sessions (token, admin_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        ("prop12-session-token", admin_id, datetime.utcnow().isoformat(), expires),
    )
    conn.commit()

    ingredient_ids = []
    for ing in ingredients:
        cur = conn.execute(
            "INSERT INTO ingredients (name, in_cabinet) VALUES (?, ?)",
            (ing["name"], 1 if ing["in_cabinet"] else 0),
        )
        ingredient_ids.append(cur.lastrowid)
    conn.commit()

    payload = {
        "name": name,
        "image_url": image_url,
        "abv": abv,
        "recipe_type": "inline",
        "is_favorite": is_favorite,
        "instructions": instructions,
        "ingredients": [
            ingredient_ids[idx] if as_id else ingredients[idx]["name"]
            for idx, as_id in zip(chosen_indices, use_id)
        ],
    }

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)
        headers = {"Authorization": "Bearer prop12-session-token"}

        response = client.post("/admin/drinks", json=payload, headers=headers)
        assert response.status_code == 201, (
            f"POST /admin/drinks with payload={payload!r} returned "
            f"{response.status_code}: {response.json()!r}"
        )
        created = response.json()

        # The POST response itself matches the submitted payload fields.
        assert created["name"] == name
        assert created["image_url"] == image_url
        assert created["abv"] == abv
        assert created["recipe_type"] == "inline"
        assert created["is_favorite"] is is_favorite
        assert created["instructions"] == instructions
        assert created["url"] is None
        expected_names = sorted(ingredients[idx]["name"] for idx in chosen_indices)
        assert sorted(created["ingredients"]) == expected_names

        # Round-trip through the public detail endpoint.
        detail_response = client.get(f"/drinks/{created['id']}")
        assert detail_response.status_code == 200, (
            f"GET /drinks/{created['id']} returned {detail_response.status_code}"
        )
        detail = detail_response.json()
        assert detail["id"] == created["id"]
        assert detail["name"] == name
        assert detail["image_url"] == image_url
        assert detail["abv"] == abv
        assert detail["recipe_type"] == "inline"
        assert detail["is_favorite"] is is_favorite
        assert detail["instructions"] == instructions
        assert detail["url"] is None
        assert sorted(detail["ingredients"]) == expected_names

    conn.close()


# ===========================================================================
# Property 20: API required field enforcement
# ===========================================================================

_REQUIRED_FIELD_OMISSIONS = [
    ("name",          lambda payload: payload.pop("name")),
    ("abv",           lambda payload: payload.pop("abv")),
    ("recipe_type",   lambda payload: payload.pop("recipe_type")),
    ("ingredients",   lambda payload: payload.pop("ingredients")),
    ("empty ingredients list",
     lambda payload: payload.__setitem__("ingredients", [])),
]


def _prop20_setup(conn, ingredients):
    """Seed an admin, a session token, and the given ingredients.

    Returns (headers, ingredient_ids) where ingredient_ids line up with the
    order of *ingredients*.
    """
    admin_id = conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        ("admin", "unused-hash"),
    ).lastrowid
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    conn.execute(
        "INSERT INTO sessions (token, admin_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        ("prop20-session-token", admin_id, datetime.utcnow().isoformat(), expires),
    )
    ingredient_ids = []
    for ing in ingredients:
        cur = conn.execute(
            "INSERT INTO ingredients (name, in_cabinet) VALUES (?, ?)",
            (ing["name"], 1 if ing["in_cabinet"] else 0),
        )
        ingredient_ids.append(cur.lastrowid)
    conn.commit()
    return {"Authorization": "Bearer prop20-session-token"}, ingredient_ids


@settings(max_examples=100, deadline=None)
@given(
    ingredients=st.lists(_ingredient_st, min_size=1, max_size=6).filter(
        lambda lst: len({i["name"] for i in lst}) == len(lst)
    ),
    name=_name_st,
    abv=st.integers(min_value=0, max_value=1000),
    recipe_type=st.sampled_from(["inline", "link"]),
    instructions=_instructions_st,
    url=_url_st,
    is_favorite=st.booleans(),
    chosen_seed=st.data(),
)
def test_property_20_api_required_field_enforcement_post(
    ingredients, name, abv, recipe_type, instructions, url, is_favorite, chosen_seed
):
    """Property 20: API required field enforcement (POST /admin/drinks).

    For any request to create a drink that omits drink name, alcohol
    percentage, recipe type, or all ingredients, the API returns a 400
    response with a non-empty error message, and persists no drink data.

    # Feature: drink-menu-recipe-book, Property 20: For any request to create or update a drink that omits drink name, alcohol percentage, recipe type, or all ingredients, the API should return a 400 response with a non-empty error message.
    Validates: Requirements 10.1, 10.2
    """
    num_ingredients = len(ingredients)
    chosen_indices = chosen_seed.draw(
        st.lists(
            st.integers(min_value=0, max_value=num_ingredients - 1),
            min_size=1,
            max_size=min(4, num_ingredients),
            unique=True,
        )
    )
    # Reference each chosen ingredient by id or by name, arbitrarily.
    use_id = chosen_seed.draw(st.lists(st.booleans(), min_size=len(chosen_indices),
                                        max_size=len(chosen_indices)))

    conn = _make_db()
    headers, ingredient_ids = _prop20_setup(conn, ingredients)

    payload = {
        "name": name,
        "abv": abv,
        "recipe_type": recipe_type,
        "is_favorite": is_favorite,
        "ingredients": [
            ingredient_ids[idx] if as_id else ingredients[idx]["name"]
            for idx, as_id in zip(chosen_indices, use_id)
        ],
    }
    if recipe_type == "inline":
        payload["instructions"] = instructions
    else:
        payload["url"] = url

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)

        for label, mutate in _REQUIRED_FIELD_OMISSIONS:
            bad_payload = dict(payload)
            bad_payload["ingredients"] = list(payload["ingredients"])
            mutate(bad_payload)

            response = client.post("/admin/drinks", json=bad_payload, headers=headers)
            assert response.status_code == 400, (
                f"POST /admin/drinks omitting {label} with payload={bad_payload!r} "
                f"returned {response.status_code}: {response.json()!r}"
            )
            body = response.json()
            error = body.get("error") if isinstance(body, dict) else None
            assert isinstance(error, str) and error.strip(), (
                f"POST /admin/drinks omitting {label} returned 400 without a "
                f"non-empty error message: {body!r}"
            )

            # Requirement 10.1: a rejected create persists no Drink data at all.
            assert conn.execute("SELECT COUNT(*) FROM drinks").fetchone()[0] == 0, (
                f"POST /admin/drinks omitting {label} persisted a drinks row"
            )
            assert conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] == 0, (
                f"POST /admin/drinks omitting {label} persisted a recipes row"
            )
            assert conn.execute(
                "SELECT COUNT(*) FROM drink_ingredients"
            ).fetchone()[0] == 0, (
                f"POST /admin/drinks omitting {label} persisted an ingredient link"
            )

    conn.close()


# ===========================================================================
# Property 21: ABV storage and display transformation
# ===========================================================================

_out_of_range_abv_st = st.one_of(
    st.integers(min_value=-100000, max_value=-1),
    st.integers(min_value=1001, max_value=100000),
)


@settings(max_examples=100, deadline=None)
@given(
    abv=st.integers(min_value=0, max_value=1000),
    bad_abv=_out_of_range_abv_st,
    name=_name_st,
    recipe_type=st.sampled_from(["inline", "link"]),
)
def test_property_21_abv_storage_and_range_validation(abv, bad_abv, name, recipe_type):
    """Property 21: ABV storage and display transformation.

    For any integer ABV value N in the range [0, 1000], a drink created with
    that value is returned by the API with ``abv`` equal to N (raw, never
    rescaled for display), and any integer value outside [0, 1000] results in
    a 400 response with a non-empty error message and no persisted drink.

    # Feature: drink-menu-recipe-book, Property 21: ABV storage and display transformation
    Validates: Requirements 10.3, 10.4
    """
    assume(not _iso_like(name))

    conn = _make_db()
    headers, _ = _prop20_setup(
        conn,
        [{"name": "Tequila", "in_cabinet": True}],
    )

    payload = {
        "name": name,
        "abv": abv,
        "recipe_type": recipe_type,
        "ingredients": ["Tequila"],
    }
    if recipe_type == "inline":
        payload["instructions"] = "Shake well."
    else:
        payload["url"] = "https://example.com/recipe"

    bad_payload = dict(payload)
    bad_payload["abv"] = bad_abv

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)

        # In-range ABV: creation succeeds and the raw value round-trips.
        response = client.post("/admin/drinks", json=payload, headers=headers)
        assert response.status_code == 201, (
            f"POST /admin/drinks with abv={abv} returned {response.status_code}: "
            f"{response.json()!r}"
        )
        created = response.json()
        assert created["abv"] == abv, (
            f"POST response abv={created['abv']!r}, expected the raw value {abv}"
        )

        detail = client.get(f"/drinks/{created['id']}")
        assert detail.status_code == 200
        assert detail.json()["abv"] == abv, (
            f"GET /drinks/{created['id']} returned abv={detail.json()['abv']!r}, "
            f"expected the raw stored value {abv} (the Frontend, not the API, "
            f"divides by 10 for display)"
        )

        # The raw integer is what lands in the database.
        row = conn.execute(
            "SELECT abv FROM drinks WHERE id = ?", (created["id"],)
        ).fetchone()
        assert row[0] == abv, f"Stored abv={row[0]!r}, expected {abv}"

        # Out-of-range ABV: rejected with 400, a descriptive error, and no
        # additional persisted drink.
        drinks_before = conn.execute("SELECT COUNT(*) FROM drinks").fetchone()[0]
        bad_response = client.post("/admin/drinks", json=bad_payload, headers=headers)
        assert bad_response.status_code == 400, (
            f"POST /admin/drinks with abv={bad_abv} returned "
            f"{bad_response.status_code}: {bad_response.json()!r}"
        )
        body = bad_response.json()
        error = body.get("error") if isinstance(body, dict) else None
        assert isinstance(error, str) and error.strip(), (
            f"POST /admin/drinks with abv={bad_abv} returned 400 without a "
            f"non-empty error message: {body!r}"
        )
        assert error == "abv must be between 0 and 1000", (
            f"Unexpected error message for abv={bad_abv}: {error!r}"
        )
        assert conn.execute("SELECT COUNT(*) FROM drinks").fetchone()[0] == drinks_before, (
            f"POST /admin/drinks with abv={bad_abv} persisted a drinks row"
        )

    conn.close()


@settings(max_examples=100, deadline=None)
@given(
    ingredients=st.lists(_ingredient_st, min_size=1, max_size=6).filter(
        lambda lst: len({i["name"] for i in lst}) == len(lst)
    ),
    name=_name_st,
    abv=st.integers(min_value=0, max_value=1000),
    recipe_type=st.sampled_from(["inline", "link"]),
    instructions=_instructions_st,
    url=_url_st,
    is_favorite=st.booleans(),
    chosen_seed=st.data(),
)
def test_property_20_api_required_field_enforcement_put(
    ingredients, name, abv, recipe_type, instructions, url, is_favorite, chosen_seed
):
    """Property 20: API required field enforcement (PUT /admin/drinks/:id).

    For any request to update a drink that omits drink name, alcohol
    percentage, recipe type, or all ingredients, the API returns a 400
    response with a non-empty error message, and leaves the stored drink
    unchanged.

    # Feature: drink-menu-recipe-book, Property 20: For any request to create or update a drink that omits drink name, alcohol percentage, recipe type, or all ingredients, the API should return a 400 response with a non-empty error message.
    Validates: Requirements 10.1, 10.2
    """
    num_ingredients = len(ingredients)
    chosen_indices = chosen_seed.draw(
        st.lists(
            st.integers(min_value=0, max_value=num_ingredients - 1),
            min_size=1,
            max_size=min(4, num_ingredients),
            unique=True,
        )
    )
    use_id = chosen_seed.draw(st.lists(st.booleans(), min_size=len(chosen_indices),
                                        max_size=len(chosen_indices)))

    conn = _make_db()
    headers, ingredient_ids = _prop20_setup(conn, ingredients)
    drink_id = seed_drink(
        conn,
        name="Existing Drink",
        abv=100,
        recipe_type="inline",
        ingredient_names=(ingredients[0]["name"],),
    )
    stored_drink = conn.execute(
        "SELECT name, abv, recipe_type FROM drinks WHERE id = ?", (drink_id,)
    ).fetchone()

    payload = {
        "name": name,
        "abv": abv,
        "recipe_type": recipe_type,
        "is_favorite": is_favorite,
        "ingredients": [
            ingredient_ids[idx] if as_id else ingredients[idx]["name"]
            for idx, as_id in zip(chosen_indices, use_id)
        ],
    }
    if recipe_type == "inline":
        payload["instructions"] = instructions
    else:
        payload["url"] = url

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)

        for label, mutate in _REQUIRED_FIELD_OMISSIONS:
            bad_payload = dict(payload)
            bad_payload["ingredients"] = list(payload["ingredients"])
            mutate(bad_payload)

            response = client.put(f"/admin/drinks/{drink_id}",
                                 json=bad_payload, headers=headers)
            assert response.status_code == 400, (
                f"PUT /admin/drinks/{drink_id} omitting {label} with "
                f"payload={bad_payload!r} returned {response.status_code}: "
                f"{response.json()!r}"
            )
            body = response.json()
            error = body.get("error") if isinstance(body, dict) else None
            assert isinstance(error, str) and error.strip(), (
                f"PUT /admin/drinks/{drink_id} omitting {label} returned 400 "
                f"without a non-empty error message: {body!r}"
            )

            # Requirement 10.1: a rejected update leaves the stored drink intact.
            row = conn.execute(
                "SELECT name, abv, recipe_type FROM drinks WHERE id = ?", (drink_id,)
            ).fetchone()
            assert tuple(row) == tuple(stored_drink), (
                f"PUT /admin/drinks/{drink_id} omitting {label} modified the "
                f"stored drink row"
            )

    conn.close()


# ===========================================================================
# Property 17: Edit drink round-trip
# ===========================================================================

@settings(max_examples=100, deadline=None)
@given(
    ingredients=st.lists(_ingredient_st, min_size=1, max_size=6).filter(
        lambda lst: len({i["name"] for i in lst}) == len(lst)
    ),
    name=_name_st,
    abv=st.integers(min_value=0, max_value=1000),
    recipe_type=st.sampled_from(["inline", "link"]),
    instructions=_instructions_st,
    url=_url_st,
    is_favorite=st.booleans(),
    image_url=_image_url_st,
    initial_recipe_type=st.sampled_from(["inline", "link"]),
    initial_is_favorite=st.booleans(),
    chosen_seed=st.data(),
)
def test_property_17_edit_drink_round_trip(
    ingredients, name, abv, recipe_type, instructions, url, is_favorite,
    image_url, initial_recipe_type, initial_is_favorite, chosen_seed,
):
    """Property 17: Edit drink round-trip.

    For any valid edit payload for an existing drink, after
    PUT /admin/drinks/:id succeeds, GET /drinks/:id returns the updated
    values — name, image URL, ABV, favorite status, recipe type, the
    type-specific recipe content (instructions for inline, url for link),
    and the fully replaced ingredient list — under the same drink id.

    # Feature: drink-menu-recipe-book, Property 17: Edit drink round-trip
    Validates: Requirements 8.3
    """
    # Exclude values the DictCursor shim would coerce to datetimes, so every
    # generated string round-trips as a string.
    assume(not _iso_like(name))
    assume(not _iso_like(instructions))
    assume(not _iso_like(url))
    assume(not _iso_like(image_url))
    assume(all(not _iso_like(ing["name"]) for ing in ingredients))

    num_ingredients = len(ingredients)
    chosen_indices = chosen_seed.draw(
        st.lists(
            st.integers(min_value=0, max_value=num_ingredients - 1),
            min_size=1,
            max_size=min(4, num_ingredients),
            unique=True,
        )
    )
    # Reference each chosen ingredient by id or by name, arbitrarily.
    use_id = chosen_seed.draw(st.lists(st.booleans(), min_size=len(chosen_indices),
                                        max_size=len(chosen_indices)))

    conn = _make_db()
    # Seed an admin plus a pre-issued session token (bcrypt login per example
    # is too slow for Hypothesis's per-example deadline; the real session
    # validation in _require_auth still runs against this row).
    admin_id = conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        ("admin", "unused-hash"),
    ).lastrowid
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    conn.execute(
        "INSERT INTO sessions (token, admin_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        ("prop17-session-token", admin_id, datetime.utcnow().isoformat(), expires),
    )
    conn.commit()

    ingredient_ids = []
    for ing in ingredients:
        cur = conn.execute(
            "INSERT INTO ingredients (name, in_cabinet) VALUES (?, ?)",
            (ing["name"], 1 if ing["in_cabinet"] else 0),
        )
        ingredient_ids.append(cur.lastrowid)
    conn.commit()

    # The pre-existing drink under edit. Its initial recipe type and favorite
    # status are randomized so edits exercise both type switches and favorite
    # toggles, on top of plain field updates.
    drink_id = seed_drink(
        conn,
        name="Old Drink Name",
        abv=42,
        recipe_type=initial_recipe_type,
        image_url="https://example.com/old.jpg",
        instructions="Old instructions." if initial_recipe_type == "inline" else None,
        url="https://example.com/old-recipe" if initial_recipe_type == "link" else None,
        is_favorite=initial_is_favorite,
        ingredient_names=(ingredients[0]["name"],),
    )

    payload = {
        "name": name,
        "image_url": image_url,
        "abv": abv,
        "recipe_type": recipe_type,
        "is_favorite": is_favorite,
        "ingredients": [
            ingredient_ids[idx] if as_id else ingredients[idx]["name"]
            for idx, as_id in zip(chosen_indices, use_id)
        ],
    }
    if recipe_type == "inline":
        payload["instructions"] = instructions
    else:
        payload["url"] = url
    expected_names = sorted(ingredients[idx]["name"] for idx in chosen_indices)

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)
        headers = {"Authorization": "Bearer prop17-session-token"}

        response = client.put(f"/admin/drinks/{drink_id}", json=payload, headers=headers)
        assert response.status_code == 200, (
            f"PUT /admin/drinks/{drink_id} with payload={payload!r} returned "
            f"{response.status_code}: {response.json()!r}"
        )
        updated = response.json()
        assert updated["id"] == drink_id, "The drink's id must never change on update"
        assert updated["name"] == name
        assert updated["image_url"] == image_url
        assert updated["abv"] == abv
        assert updated["recipe_type"] == recipe_type
        assert updated["is_favorite"] is is_favorite
        assert sorted(updated["ingredients"]) == expected_names
        if recipe_type == "inline":
            assert updated["instructions"] == instructions
            assert updated["url"] is None
        else:
            assert updated["url"] == url
            assert updated["instructions"] is None

        # Round-trip through the public detail endpoint.
        detail_response = client.get(f"/drinks/{drink_id}")
        assert detail_response.status_code == 200, (
            f"GET /drinks/{drink_id} returned {detail_response.status_code}"
        )
        detail = detail_response.json()
        assert detail["id"] == drink_id
        assert detail["name"] == name
        assert detail["image_url"] == image_url
        assert detail["abv"] == abv
        assert detail["recipe_type"] == recipe_type
        assert detail["is_favorite"] is is_favorite
        assert sorted(detail["ingredients"]) == expected_names
        if recipe_type == "inline":
            assert detail["instructions"] == instructions
            assert detail["url"] is None
        else:
            assert detail["url"] == url
            assert detail["instructions"] is None

        # The update fully replaced the ingredient links in storage.
        link_rows = conn.execute(
            "SELECT ingredient_id FROM drink_ingredients WHERE drink_id = ?",
            (drink_id,),
        ).fetchall()
        assert sorted(row[0] for row in link_rows) == sorted(
            ingredient_ids[idx] for idx in chosen_indices
        )

    conn.close()


# ===========================================================================
# Property 18: Delete drink removes record
# ===========================================================================

@settings(max_examples=100, deadline=None)
@given(
    ingredients=st.lists(_ingredient_st, min_size=1, max_size=8).filter(
        lambda lst: len({i["name"] for i in lst}) == len(lst)
    ),
    drinks_seed=st.data(),
)
def test_property_18_delete_drink_removes_record(ingredients, drinks_seed):
    """Property 18: Delete drink removes record.

    For any existing drink, after DELETE /admin/drinks/:id succeeds,
    GET /drinks/:id returns a 404 response, the drink does not appear in any
    drink listing (public GET /drinks and admin GET /admin/drinks), and the
    associated recipe row and ingredient links are removed while every other
    drink, recipe, and ingredient survives untouched.

    # Feature: drink-menu-recipe-book, Property 18: For any drink, DELETE then GET returns 404
    Validates: Requirements 8.4
    """
    num_ingredients = len(ingredients)
    drinks = drinks_seed.draw(st.lists(_drink_st(num_ingredients), min_size=1, max_size=6))
    target_index = drinks_seed.draw(
        st.integers(min_value=0, max_value=len(drinks) - 1)
    )

    conn = _make_db()
    # Seed an admin plus a pre-issued session token (bcrypt login per example
    # is too slow for Hypothesis's per-example deadline; the real session
    # validation in _require_auth still runs against this row).
    admin_id = conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        ("admin", "unused-hash"),
    ).lastrowid
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    conn.execute(
        "INSERT INTO sessions (token, admin_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        ("prop18-session-token", admin_id, datetime.utcnow().isoformat(), expires),
    )
    conn.commit()

    ingredient_ids = []
    for ing in ingredients:
        cur = conn.execute(
            "INSERT INTO ingredients (name, in_cabinet) VALUES (?, ?)",
            (ing["name"], 1 if ing["in_cabinet"] else 0),
        )
        ingredient_ids.append(cur.lastrowid)
    conn.commit()

    drink_ids = []
    recipe_ids = []
    for drink in drinks:
        cur = conn.execute(
            "INSERT INTO drinks (name, image_url, abv, is_favorite, recipe_type) "
            "VALUES (?, ?, ?, ?, ?)",
            (drink["name"], None, drink["abv"],
             1 if drink["is_favorite"] else 0, drink["recipe_type"]),
        )
        drink_id = cur.lastrowid
        drink_ids.append(drink_id)
        # Every drink carries its associated recipe row, so the cascade delete
        # of the recipe can be observed for the targeted drink.
        recipe_cur = conn.execute(
            "INSERT INTO recipes (drink_id, instructions, url) VALUES (?, ?, ?)",
            (
                drink_id,
                "Shake well." if drink["recipe_type"] == "inline" else None,
                "https://example.com/recipe" if drink["recipe_type"] == "link" else None,
            ),
        )
        recipe_ids.append(recipe_cur.lastrowid)
        for idx in drink["ingredient_indices"]:
            conn.execute(
                "INSERT INTO drink_ingredients (drink_id, ingredient_id) VALUES (?, ?)",
                (drink_id, ingredient_ids[idx]),
            )
    conn.commit()

    target_id = drink_ids[target_index]
    target_recipe_id = recipe_ids[target_index]
    remaining_ids = [d for i, d in enumerate(drink_ids) if i != target_index]

    # Oracle: which remaining drinks belong in the public cabinet listing —
    # exactly those whose every ingredient is in the cabinet.
    cabinet_set = {
        ingredient_ids[i] for i, ing in enumerate(ingredients) if ing["in_cabinet"]
    }
    expected_public_ids = {
        drink_id
        for drink, drink_id in zip(drinks, drink_ids)
        if drink_id != target_id
        and {ingredient_ids[idx] for idx in drink["ingredient_indices"]}.issubset(cabinet_set)
    }

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)
        headers = {"Authorization": "Bearer prop18-session-token"}

        response = client.delete(f"/admin/drinks/{target_id}", headers=headers)
        assert response.status_code == 200, (
            f"DELETE /admin/drinks/{target_id} returned {response.status_code}: "
            f"{response.json()!r}"
        )

        # The public detail endpoint no longer finds the drink.
        detail = client.get(f"/drinks/{target_id}")
        assert detail.status_code == 404, (
            f"GET /drinks/{target_id} after deletion returned "
            f"{detail.status_code}, expected 404"
        )
        assert detail.json() == {"error": "Not found"}

        # The drink appears in no drink listing: neither the public cabinet
        # listing nor the admin listing of every drink.
        public_ids = {item["id"] for item in client.get("/drinks").json()}
        assert target_id not in public_ids, (
            f"Deleted drink id={target_id} still appears in GET /drinks"
        )
        assert public_ids == expected_public_ids, (
            f"GET /drinks returned ids {sorted(public_ids)!r}, expected the "
            f"cabinet-available survivors {sorted(expected_public_ids)!r}"
        )

        admin_listing = client.get("/admin/drinks", headers=headers)
        assert admin_listing.status_code == 200
        admin_ids = {item["id"] for item in admin_listing.json()}
        assert admin_ids == set(remaining_ids), (
            f"GET /admin/drinks returned ids {sorted(admin_ids)!r}, expected every "
            f"remaining drink {sorted(remaining_ids)!r} and nothing else"
        )

    # The record itself is gone: drinks row, associated recipe row, and the
    # drink's ingredient links are all removed (Requirement 8.4 cascade).
    assert conn.execute(
        "SELECT COUNT(*) FROM drinks WHERE id = ?", (target_id,)
    ).fetchone()[0] == 0, "Deleted drink still has a drinks row"
    assert conn.execute(
        "SELECT COUNT(*) FROM recipes WHERE drink_id = ?", (target_id,)
    ).fetchone()[0] == 0, "Deleted drink still has an associated recipes row"
    assert conn.execute(
        "SELECT COUNT(*) FROM recipes WHERE id = ?", (target_recipe_id,)
    ).fetchone()[0] == 0, "The deleted drink's recipe row survived"
    assert conn.execute(
        "SELECT COUNT(*) FROM drink_ingredients WHERE drink_id = ?", (target_id,)
    ).fetchone()[0] == 0, "Deleted drink still has ingredient links"

    # Every other drink, its recipe, and its links survive the deletion.
    assert conn.execute("SELECT COUNT(*) FROM drinks").fetchone()[0] == len(remaining_ids)
    assert conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] == len(remaining_ids)
    assert conn.execute(
        "SELECT COUNT(*) FROM drink_ingredients WHERE drink_id != ?", (target_id,)
    ).fetchone()[0] == sum(
        len(drink["ingredient_indices"])
        for i, drink in enumerate(drinks) if i != target_index
    )
    # Ingredients are shared rows and must never be removed by a drink delete.
    assert conn.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0] == len(ingredients)

    conn.close()


# ===========================================================================
# Unit tests: DELETE /admin/drinks/{drink_id}  (Requirements 8.4)
# ===========================================================================

class TestAdminDeleteDrink:
    """Unit tests for DELETE /admin/drinks/{drink_id}. Requirements 8.4"""

    def _auth_headers(self, client, db) -> dict:
        """Seed an admin, log in, and return auth headers."""
        seed_admin(db, username="admin", password="secret")
        token = client.post(
            "/auth/login", json={"username": "admin", "password": "secret"}
        ).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    def test_delete_returns_200(self, db, client):
        """Deleting an existing drink returns 200."""
        headers = self._auth_headers(client, db)
        drink_id = seed_drink(db, name="Margarita", ingredient_names=("Tequila",))
        response = client.delete(f"/admin/drinks/{drink_id}", headers=headers)
        assert response.status_code == 200

    def test_delete_removes_drink_recipe_and_links(self, db, client):
        """The drink, recipe, and ingredient-link rows are all removed. Requirements 8.4"""
        headers = self._auth_headers(client, db)
        drink_id = seed_drink(
            db, name="Margarita", recipe_type="inline", instructions="Shake.",
            ingredient_names=("Tequila", "Lime Juice"),
        )
        client.delete(f"/admin/drinks/{drink_id}", headers=headers)
        assert db.execute(
            "SELECT COUNT(*) FROM drinks WHERE id = ?", (drink_id,)
        ).fetchone()[0] == 0
        assert db.execute(
            "SELECT COUNT(*) FROM recipes WHERE drink_id = ?", (drink_id,)
        ).fetchone()[0] == 0
        assert db.execute(
            "SELECT COUNT(*) FROM drink_ingredients WHERE drink_id = ?", (drink_id,)
        ).fetchone()[0] == 0

    def test_deleted_drink_returns_404_on_public_detail(self, db, client):
        """After deletion, GET /drinks/:id returns 404. Requirements 8.4"""
        headers = self._auth_headers(client, db)
        drink_id = seed_drink(db, name="Margarita", ingredient_names=("Tequila",))
        client.delete(f"/admin/drinks/{drink_id}", headers=headers)
        response = client.get(f"/drinks/{drink_id}")
        assert response.status_code == 404
        assert response.json() == {"error": "Not found"}

    def test_deleted_drink_disappears_from_listings(self, db, client):
        """After deletion the drink appears in neither public nor admin lists. Requirements 8.4"""
        headers = self._auth_headers(client, db)
        kept_id = seed_drink(db, name="Mojito", ingredient_names=("Tequila",))
        deleted_id = seed_drink(db, name="Margarita", ingredient_names=("Tequila",))
        client.delete(f"/admin/drinks/{deleted_id}", headers=headers)
        assert {item["id"] for item in client.get("/drinks").json()} == {kept_id}
        assert {item["id"] for item in client.get("/admin/drinks", headers=headers).json()} == {kept_id}

    def test_delete_does_not_remove_shared_ingredients(self, db, client):
        """Deleting a drink leaves the ingredients table untouched. Requirements 8.4"""
        headers = self._auth_headers(client, db)
        seed_drink(db, name="Margarita", ingredient_names=("Tequila", "Lime Juice"))
        drink_id = seed_drink(db, name="Mojito", ingredient_names=("Tequila",))
        client.delete(f"/admin/drinks/{drink_id}", headers=headers)
        names = {row[0] for row in db.execute("SELECT name FROM ingredients").fetchall()}
        assert names == {"Tequila", "Lime Juice"}

    def test_delete_nonexistent_drink_returns_404(self, db, client):
        """Deleting an unknown drink id returns 404 Not found. Requirements 8.4"""
        headers = self._auth_headers(client, db)
        response = client.delete("/admin/drinks/9999", headers=headers)
        assert response.status_code == 404
        assert response.json() == {"error": "Not found"}

    def test_delete_requires_authentication(self, db, client):
        """DELETE without an auth header returns 401. Requirements 4.6"""
        drink_id = seed_drink(db, name="Margarita", ingredient_names=("Tequila",))
        response = client.delete(f"/admin/drinks/{drink_id}")
        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}
        assert db.execute(
            "SELECT COUNT(*) FROM drinks WHERE id = ?", (drink_id,)
        ).fetchone()[0] == 1


# ===========================================================================
# Property 19: Image URL round-trip
# ===========================================================================

@settings(max_examples=100, deadline=None)
@given(
    name=_name_st,
    abv=st.integers(min_value=0, max_value=1000),
    recipe_type=st.sampled_from(["inline", "link"]),
    instructions=_instructions_st,
    url=_url_st,
    image_url=_image_url_st,
    initial_image_url=_image_url_st,
)
def test_property_19_image_url_round_trip(
    name, abv, recipe_type, instructions, url, image_url, initial_image_url
):
    """Property 19: Image URL round-trip.

    For any image URL string provided when creating or editing a drink, the
    API returns that exact URL string in the drink's ``image_url`` field —
    in the POST /admin/drinks response, in the PUT /admin/drinks/:id
    response, in GET /drinks/:id, in GET /admin/drinks, and in the stored
    database row.

    # Feature: drink-menu-recipe-book, Property 19: Image URL round-trip
    Validates: Requirements 9.2
    """
    # Exclude values the DictCursor shim would coerce to datetimes, so every
    # generated string round-trips as a string.
    assume(not _iso_like(name))
    assume(not _iso_like(instructions))
    assume(not _iso_like(url))
    assume(not _iso_like(image_url))
    assume(not _iso_like(initial_image_url))

    conn = _make_db()
    # Seed an admin plus a pre-issued session token (bcrypt login per example
    # is too slow for Hypothesis's per-example deadline; the real session
    # validation in _require_auth still runs against this row).
    admin_id = conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        ("admin", "unused-hash"),
    ).lastrowid
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    conn.execute(
        "INSERT INTO sessions (token, admin_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        ("prop19-session-token", admin_id, datetime.utcnow().isoformat(), expires),
    )
    conn.execute(
        "INSERT INTO ingredients (name, in_cabinet) VALUES (?, 1)", ("Tequila",)
    )
    conn.commit()

    # The pre-existing drink whose image URL is replaced via PUT.
    edited_drink_id = seed_drink(
        conn,
        name="Old Drink Name",
        abv=42,
        recipe_type="inline",
        image_url=initial_image_url,
        instructions="Old instructions.",
        ingredient_names=("Tequila",),
    )

    payload = {
        "name": name,
        "image_url": image_url,
        "abv": abv,
        "recipe_type": recipe_type,
        "ingredients": ["Tequila"],
    }
    if recipe_type == "inline":
        payload["instructions"] = instructions
    else:
        payload["url"] = url

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)
        headers = {"Authorization": "Bearer prop19-session-token"}

        def assert_image_url_intact(drink_id, source):
            """The exact provided image_url string is visible from every view."""
            detail = client.get(f"/drinks/{drink_id}")
            assert detail.status_code == 200, (
                f"GET /drinks/{drink_id} returned {detail.status_code}"
            )
            assert detail.json()["image_url"] == image_url, (
                f"{source}: GET /drinks/{drink_id} returned image_url="
                f"{detail.json()['image_url']!r}, expected the exact provided "
                f"string {image_url!r}"
            )
            admin_listing = client.get("/admin/drinks", headers=headers)
            assert admin_listing.status_code == 200
            matches = [
                item for item in admin_listing.json() if item["id"] == drink_id
            ]
            assert len(matches) == 1, (
                f"{source}: drink id={drink_id} should appear exactly once in "
                f"GET /admin/drinks"
            )
            assert matches[0]["image_url"] == image_url, (
                f"{source}: GET /admin/drinks shows image_url="
                f"{matches[0]['image_url']!r}, expected the exact provided "
                f"string {image_url!r}"
            )
            row = conn.execute(
                "SELECT image_url FROM drinks WHERE id = ?", (drink_id,)
            ).fetchone()
            assert row[0] == image_url, (
                f"{source}: stored image_url={row[0]!r}, expected {image_url!r}"
            )

        # Creation: POST /admin/drinks echoes the provided image_url back.
        created_response = client.post("/admin/drinks", json=payload, headers=headers)
        assert created_response.status_code == 201, (
            f"POST /admin/drinks with payload={payload!r} returned "
            f"{created_response.status_code}: {created_response.json()!r}"
        )
        created = created_response.json()
        assert created["image_url"] == image_url, (
            f"POST response image_url={created['image_url']!r}, expected the "
            f"exact provided string {image_url!r}"
        )
        assert_image_url_intact(created["id"], "after create")

        # Edit: PUT /admin/drinks/:id stores and echoes the provided
        # image_url for an already existing drink.
        updated_response = client.put(
            f"/admin/drinks/{edited_drink_id}", json=payload, headers=headers
        )
        assert updated_response.status_code == 200, (
            f"PUT /admin/drinks/{edited_drink_id} with payload={payload!r} "
            f"returned {updated_response.status_code}: {updated_response.json()!r}"
        )
        updated = updated_response.json()
        assert updated["image_url"] == image_url, (
            f"PUT response image_url={updated['image_url']!r}, expected the "
            f"exact provided string {image_url!r} (previously "
            f"{initial_image_url!r})"
        )
        assert_image_url_intact(edited_drink_id, "after edit")
    conn.close()


# ===========================================================================
# Property 23: Favorite flag round-trip
# ===========================================================================

@settings(max_examples=100, deadline=None)
@given(
    name=_name_st,
    abv=st.integers(min_value=0, max_value=1000),
    recipe_type=st.sampled_from(["inline", "link"]),
    instructions=_instructions_st,
    url=_url_st,
    initial_is_favorite=st.booleans(),
    updated_is_favorite=st.booleans(),
)
def test_property_23_favorite_flag_round_trip(
    name, abv, recipe_type, instructions, url, initial_is_favorite, updated_is_favorite
):
    """Property 23: Favorite flag round-trip.

    For any drink created or updated with a given favorite status through
    POST /admin/drinks or PUT /admin/drinks/:id, the responses of GET /drinks
    and GET /drinks/:id include an ``is_favorite`` value matching the stored
    status, and toggling the status through an update inverts the previously
    stored value.

    # Feature: drink-menu-recipe-book, Property 23: Favorite flag round-trip
    Validates: Requirements 12.5, 12.6
    """
    # Exclude values the DictCursor shim would coerce to datetimes, so every
    # generated string round-trips as a string.
    assume(not _iso_like(name))
    assume(not _iso_like(instructions))
    assume(not _iso_like(url))

    conn = _make_db()
    # Seed an admin plus a pre-issued session token (bcrypt login per example
    # is too slow for Hypothesis's per-example deadline; the real session
    # validation in _require_auth still runs against this row).
    admin_id = conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        ("admin", "unused-hash"),
    ).lastrowid
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    conn.execute(
        "INSERT INTO sessions (token, admin_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        ("prop23-session-token", admin_id, datetime.utcnow().isoformat(), expires),
    )
    conn.execute(
        "INSERT INTO ingredients (name, in_cabinet) VALUES (?, 1)", ("Tequila",)
    )
    conn.commit()

    # The pre-existing drink whose favorite status is toggled via PUT.
    drink_id = seed_drink(
        conn,
        name="Old Drink Name",
        abv=42,
        recipe_type="inline",
        instructions="Old instructions.",
        is_favorite=initial_is_favorite,
        ingredient_names=("Tequila",),
    )

    def build_payload(flag):
        payload = {
            "name": name,
            "abv": abv,
            "recipe_type": recipe_type,
            "ingredients": ["Tequila"],
        }
        if flag is not None:
            payload["is_favorite"] = flag
        if recipe_type == "inline":
            payload["instructions"] = instructions
        else:
            payload["url"] = url
        return payload

    with patch.object(app_module, "get_connection", return_value=_FakeConnection(conn)):
        client = TestClient(app)
        headers = {"Authorization": "Bearer prop23-session-token"}

        def assert_flag_matches(target_id, expected, source):
            """GET /drinks, GET /drinks/:id, and the stored row all show *expected*."""
            detail = client.get(f"/drinks/{target_id}")
            assert detail.status_code == 200, (
                f"{source}: GET /drinks/{target_id} returned {detail.status_code}"
            )
            assert detail.json()["is_favorite"] is expected, (
                f"{source}: GET /drinks/{target_id} returned is_favorite="
                f"{detail.json()['is_favorite']!r}, expected {expected!r}"
            )
            listing = client.get("/drinks")
            assert listing.status_code == 200
            matches = [item for item in listing.json() if item["id"] == target_id]
            assert len(matches) == 1, (
                f"{source}: drink id={target_id} should appear exactly once in "
                f"GET /drinks"
            )
            assert matches[0]["is_favorite"] is expected, (
                f"{source}: GET /drinks shows is_favorite="
                f"{matches[0]['is_favorite']!r}, expected {expected!r}"
            )
            row = conn.execute(
                "SELECT is_favorite FROM drinks WHERE id = ?", (target_id,)
            ).fetchone()
            assert bool(row[0]) is expected, (
                f"{source}: stored is_favorite={row[0]!r}, expected {expected!r}"
            )

        # Creation round-trip: POST carries the favorite status explicitly.
        created_response = client.post(
            "/admin/drinks", json=build_payload(updated_is_favorite), headers=headers
        )
        assert created_response.status_code == 201, (
            f"POST /admin/drinks returned {created_response.status_code}: "
            f"{created_response.json()!r}"
        )
        created = created_response.json()
        assert created["is_favorite"] is updated_is_favorite
        assert_flag_matches(created["id"], updated_is_favorite, "after create")

        # Creation default: omitting is_favorite stores and returns false.
        default_response = client.post(
            "/admin/drinks", json=build_payload(None), headers=headers
        )
        assert default_response.status_code == 201, (
            f"POST /admin/drinks without is_favorite returned "
            f"{default_response.status_code}: {default_response.json()!r}"
        )
        assert default_response.json()["is_favorite"] is False
        assert_flag_matches(
            default_response.json()["id"], False, "after create default"
        )

        # The pre-existing drink starts with its stored favorite status.
        stored_before = bool(
            conn.execute(
                "SELECT is_favorite FROM drinks WHERE id = ?", (drink_id,)
            ).fetchone()[0]
        )
        assert stored_before is initial_is_favorite

        # Update round-trip: PUT carries the favorite status for an existing
        # drink and persists it (Requirement 12.5).
        updated_response = client.put(
            f"/admin/drinks/{drink_id}",
            json=build_payload(updated_is_favorite),
            headers=headers,
        )
        assert updated_response.status_code == 200, (
            f"PUT /admin/drinks/{drink_id} returned {updated_response.status_code}: "
            f"{updated_response.json()!r}"
        )
        assert updated_response.json()["is_favorite"] is updated_is_favorite
        assert_flag_matches(drink_id, updated_is_favorite, "after update")
        stored_after_update = bool(
            conn.execute(
                "SELECT is_favorite FROM drinks WHERE id = ?", (drink_id,)
            ).fetchone()[0]
        )
        assert (stored_after_update is stored_before) == (
            updated_is_favorite is initial_is_favorite
        ), "PUT must persist exactly the submitted favorite status"

        # Toggle: updating with the opposite boolean inverts the stored value.
        toggle_flag = not updated_is_favorite
        toggle_response = client.put(
            f"/admin/drinks/{drink_id}",
            json=build_payload(toggle_flag),
            headers=headers,
        )
        assert toggle_response.status_code == 200, (
            f"PUT /admin/drinks/{drink_id} toggling favorite returned "
            f"{toggle_response.status_code}: {toggle_response.json()!r}"
        )
        assert toggle_response.json()["is_favorite"] is toggle_flag
        assert_flag_matches(drink_id, toggle_flag, "after toggle")
        stored_after_toggle = bool(
            conn.execute(
                "SELECT is_favorite FROM drinks WHERE id = ?", (drink_id,)
            ).fetchone()[0]
        )
        assert stored_after_toggle is not stored_after_update, (
            "Toggling the favorite status through an update must invert the "
            "previously stored value"
        )

    conn.close()


    conn.close()

