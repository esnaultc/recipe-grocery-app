import json
import os
import re
import sqlite3

APP_DATA_DIR = os.getenv("FLET_APP_STORAGE_DATA") or os.path.expanduser("~")
os.makedirs(APP_DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(APP_DATA_DIR, "recipes.db")


# SQL database definition
# -----------------------

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                instructions TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS recipe_ingredients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipe_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                quantity TEXT,
                FOREIGN KEY (recipe_id) REFERENCES recipes (id) ON DELETE CASCADE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS grocery_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                quantity TEXT,
                is_checked INTEGER DEFAULT 0
            )
        """)
        if conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] == 0:
            cur = conn.execute(
                "INSERT INTO recipes (title, instructions) VALUES (?, ?)",
                ("Garlic Butter Pasta", "1. Boil pasta.\n2. Sauté garlic in butter.\n3. Toss with parmesan."),
            )
            r1 = cur.lastrowid
            conn.executemany(
                "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
                [(r1, "Spaghetti", "1 lb"), (r1, "Butter", "3 tbsp"), (r1, "Garlic cloves", "4"), (r1, "Parmesan cheese", "1/2 cup")],
            )
            cur = conn.execute(
                "INSERT INTO recipes (title, instructions) VALUES (?, ?)",
                ("Black Bean Tacos", "1. Warm tortillas.\n2. Heat black beans.\n3. Top with salsa and avocado."),
            )
            r2 = cur.lastrowid
            conn.executemany(
                "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
                [(r2, "Corn tortillas", "1 pack"), (r2, "Black beans", "1 can"), (r2, "Avocado", "2"), (r2, "Salsa", "1 jar")],
            )

# recipe functions
# ----------------

def get_recipes():
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("SELECT id, title, instructions FROM recipes ORDER BY id DESC").fetchall()


def get_recipe_ingredients(recipe_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("SELECT id, name, quantity FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,)).fetchall()


def add_recipe_to_db(title: str, instructions: str, ingredients: list[tuple[str, str]]):
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("INSERT INTO recipes (title, instructions) VALUES (?, ?)", (title, instructions))
        rid = cur.lastrowid
        conn.executemany(
            "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
            [(rid, n, q) for n, q in ingredients],
        )

def update_recipe(recipe_id: int, title: str, instructions: str, ingredients: list[tuple[str, str]]):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("UPDATE recipes SET title = ?, instructions = ? WHERE id = ?", (title, instructions, recipe_id))
        conn.execute("DELETE FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,))
        conn.executemany(
            "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
            [(recipe_id, n, q) for n, q in ingredients],
        )


def delete_recipe(recipe_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))


def export_recipes_to_json() -> str:
    data = []
    for r_id, title, instructions in get_recipes():
        ingredients = [
            {"name": name, "quantity": qty or ""}
            for _, name, qty in get_recipe_ingredients(r_id)
        ]
        data.append(
            {
                "title": title,
                "instructions": instructions or "",
                "ingredients": ingredients,
            }
        )
    return json.dumps(data, indent=2)


def find_recipe_id_by_title(title: str) -> int | None:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT id FROM recipes WHERE LOWER(TRIM(title)) = LOWER(?) ORDER BY id DESC LIMIT 1",
            (title.strip(),),
        ).fetchone()
        return row[0] if row else None


def import_recipes_from_json(raw: str, on_duplicate: str = "skip") -> tuple[int, int, int]:
    if on_duplicate not in ("skip", "overwrite"):
        raise ValueError("on_duplicate must be 'skip' or 'overwrite'.")

    data = json.loads(raw)
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ValueError("Expected a JSON list of recipes.")

    added = updated = skipped = 0
    for item in data:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()
        if not title:
            continue
        instructions = str(item.get("instructions", "")).strip()
        ingredients = []
        for ing in item.get("ingredients", []):
            if not isinstance(ing, dict):
                continue
            name = str(ing.get("name", "")).strip()
            qty = str(ing.get("quantity", "")).strip()
            if name:
                ingredients.append((name, qty))

        existing_id = find_recipe_id_by_title(title)
        if existing_id is None:
            add_recipe_to_db(title, instructions, ingredients)
            added += 1
        elif on_duplicate == "overwrite":
            update_recipe(existing_id, title, instructions, ingredients)
            updated += 1
        else:
            skipped += 1

    return added, updated, skipped

# grocery functions
# -----------------

def get_grocery_items():
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("SELECT id, name, quantity, is_checked FROM grocery_items ORDER BY is_checked ASC, id DESC").fetchall()


def format_grocery_list_for_clipboard(include_checked: bool = False) -> str:
    lines = []
    for _, name, qty, is_checked in get_grocery_items():
        if is_checked and not include_checked:
            continue
        label = f"{name} ({qty})" if qty else name
        prefix = "[x]" if is_checked else "[ ]"
        lines.append(f"{prefix} {label}")
    return "\n".join(lines)

def merge_quantities(q1: str, q2: str) -> str:
    q1, q2 = q1.strip(), q2.strip()
    if not q1:
        return q2
    if not q2:
        return q1
    m1 = re.match(r"^(\d+(?:\.\d+)?)\s*(.*)$", q1)
    m2 = re.match(r"^(\d+(?:\.\d+)?)\s*(.*)$", q2)
    if m1 and m2:
        n1, u1 = float(m1.group(1)), m1.group(2).strip().lower()
        n2, u2 = float(m2.group(1)), m2.group(2).strip().lower()
        if u1 == u2:
            return f"{n1 + n2:g} {m1.group(2).strip()}".strip()
    return f"{q1} + {q2}"


def add_grocery_items(items: list[tuple[str, str]]):
    with sqlite3.connect(DB_PATH) as conn:
        for name, qty in items:
            cname, cqty = name.strip(), qty.strip()
            if not cname:
                continue
            row = conn.execute(
                "SELECT id, quantity FROM grocery_items WHERE LOWER(TRIM(name)) = LOWER(?) AND is_checked = 0 ORDER BY id DESC LIMIT 1",
                (cname,),
            ).fetchone()
            if row:
                conn.execute("UPDATE grocery_items SET quantity = ? WHERE id = ?", (merge_quantities(row[1] or "", cqty), row[0]))
            else:
                conn.execute("INSERT INTO grocery_items (name, quantity, is_checked) VALUES (?, ?, 0)", (cname, cqty))


def toggle_grocery_item(item_id: int, checked: bool):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("UPDATE grocery_items SET is_checked = ? WHERE id = ?", (1 if checked else 0, item_id))


def clear_checked_groceries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM grocery_items WHERE is_checked = 1")


def clear_all_groceries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM grocery_items")


def parse_ingredients(text: str) -> list[tuple[str, str]]:
    items = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",", 1)]
        items.append((parts[0], parts[1] if len(parts) > 1 else ""))
    return items


def format_ingredients(rows) -> str:
    return "\n".join(f"{name}, {qty}" if qty else name for _, name, qty in rows)
  
