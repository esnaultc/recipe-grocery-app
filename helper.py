import json
import os
import re
import sqlite3
from datetime import date, timedelta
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
    # initialize the database: recipes, ingredients, grocery items, and a default recipe
    with sqlite3.connect(DB_PATH) as conn:
        # recipe SQL bd
        conn.execute("""
            CREATE TABLE IF NOT EXISTS recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                instructions TEXT
            )
        """)
        cols = [r[1] for r in conn.execute("PRAGMA table_info(recipes)").fetchall()]
        if "tags" not in cols:
            conn.execute("ALTER TABLE recipes ADD COLUMN tags TEXT DEFAULT ''")

        # ingredients db
        conn.execute("""
            CREATE TABLE IF NOT EXISTS recipe_ingredients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipe_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                quantity TEXT,
                FOREIGN KEY (recipe_id) REFERENCES recipes (id) ON DELETE CASCADE
            )
        """)

        # grocery db
        conn.execute("""
            CREATE TABLE IF NOT EXISTS grocery_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                quantity TEXT,
                is_checked INTEGER DEFAULT 0
            )
        """)

        # recuring tasks db
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                frequency_days INTEGER NOT NULL,
                due_date TEXT NOT NULL,
                is_completed INTEGER DEFAULT 0
            )
        """)
        t_cols = [r[1] for r in conn.execute("PRAGMA table_info(tasks)").fetchall()]
        if "is_completed" not in t_cols:
            conn.execute("ALTER TABLE tasks ADD COLUMN is_completed INTEGER DEFAULT 0")

        g_cols = [r[1] for r in conn.execute("PRAGMA table_info(grocery_items)").fetchall()]

        if "tags" not in g_cols:
            conn.execute("ALTER TABLE grocery_items ADD COLUMN tags TEXT DEFAULT ''")

        if conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] == 0:
            cur = conn.execute(
                "INSERT INTO recipes (title, instructions) VALUES (?, ?)",
                ("Black Bean Tacos", "1. Warm tortillas.\n2. Heat black beans.\n3. Top with salsa and avocado."),
            )
            r1 = cur.lastrowid
            conn.executemany(
                "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
                [(r1, "Corn tortillas", "1 pack"), (r1, "Black beans", "1 can"), (r1, "Avocado", "2"), (r1, "Salsa", "1 jar")],
            )

def normalize_tags(raw: str) -> str:
    # tags are user input, normalize them to avoid white space or uppercase mismatches
    seen = []
    for part in raw.split(","):
        tag = part.strip().lower()
        if tag and tag not in seen:
            seen.append(tag)
    return ", ".join(seen)

def get_all_tags() -> list[str]:
    # store all the existing tags and sort them
    tags = set()
    with sqlite3.connect(DB_PATH) as conn:
        for (raw,) in conn.execute("SELECT COALESCE(tags, '') FROM recipes"):
            for part in raw.split(","):
                t = part.strip().lower()
                if t:
                    tags.add(t)
    return sorted(tags)

# recipe functions
# ----------------

def get_recipes(query: str = "", tag: str = ""):
    # find the recipe based on typed query or selected tag in db
    q = query.strip().lower()
    want_tag = tag.strip().lower()
    sql = """
        SELECT DISTINCT r.id, r.title, r.instructions, COALESCE(r.tags, '')
        FROM recipes r
        LEFT JOIN recipe_ingredients ri ON ri.recipe_id = r.id
        WHERE (? = '' OR LOWER(r.title) LIKE ? OR LOWER(ri.name) LIKE ?)
        ORDER BY r.id DESC
    """
    like = f"%{q}%"
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(sql, (q, like, like)).fetchall()

    if not want_tag:
        return rows
    return [
        row for row in rows
        if want_tag in [t.strip().lower() for t in row[3].split(",") if t.strip()]
    ]

def get_recipe_ingredients(recipe_id: int):
    # find the ingredients for a recipe id
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("SELECT id, name, quantity FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,)).fetchall()

def add_recipe_to_db(
    title: str,
    instructions: str,
    ingredients: list[tuple[str, str]],
    tags: str = "",
):
    # save new recipe form to db
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "INSERT INTO recipes (title, instructions, tags) VALUES (?, ?, ?)",
            (title, instructions, normalize_tags(tags)),
        )
        recipe_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
            [(recipe_id, name, qty) for name, qty in ingredients],
        )

def update_recipe(
    recipe_id: int,
    title: str,
    instructions: str,
    ingredients: list[tuple[str, str]],
    tags: str = "",
):
    # update fiels of recipe after edits, by id
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE recipes SET title = ?, instructions = ?, tags = ? WHERE id = ?",
            (title, instructions, normalize_tags(tags), recipe_id),
        )
        conn.execute("DELETE FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,))
        conn.executemany(
            "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
            [(recipe_id, name, qty) for name, qty in ingredients],
        )

def delete_recipe(recipe_id: int):
    # delete recipe entry by id from db
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))

def export_recipes_to_json() -> str:
    # convert recipes db to json, compact format
    data = []
    for r_id, title, instructions, tags in get_recipes():
        item = {"title": title}
        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        if tag_list:
            item["tags"] = tag_list
        if instructions and instructions.strip():
            item["instructions"] = instructions.strip()
        ings = [
            f"{name}, {qty}" if qty else name
            for _, name, qty in get_recipe_ingredients(r_id)
        ]
        if ings:
            item["ingredients"] = ings
        data.append(item)
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)

def find_recipe_id_by_title(title: str) -> int | None:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT id FROM recipes WHERE LOWER(TRIM(title)) = LOWER(?) ORDER BY id DESC LIMIT 1",
            (title.strip(),),
        ).fetchone()
        return row[0] if row else None

def import_recipes_from_json(raw: str, on_duplicate: str = "skip") -> tuple[int, int, int]:
    # json user input to add recipes in bulk. Will skip or overwrite if same title
    if on_duplicate not in ("skip", "overwrite"):
        raise ValueError("on_duplicate must be 'skip' or 'overwrite'.")

    data = json.loads(raw)
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ValueError("Expected a JSON list of recipes.")

    # set all counters to 0
    added = 0
    updated = 0
    skipped = 0

    for item in data:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()
        if not title:
            continue
        instructions = str(item.get("instructions", "")).strip()
        raw_tags = item.get("tags", "")
        if isinstance(raw_tags, list):
            tags = ", ".join(str(t).strip() for t in raw_tags if str(t).strip())
        else:
            tags = str(raw_tags or "")

        raw_ings = item.get("ingredients", [])
        if isinstance(raw_ings, list):
            lines = "\n".join(s for s in raw_ings if isinstance(s, str))
            ingredients = parse_ingredients(lines)
        else:
            ingredients = []

        existing_id = find_recipe_id_by_title(title)
        if existing_id is None:
            add_recipe_to_db(title, instructions, ingredients, tags)
            added += 1
        elif on_duplicate == "overwrite":
            update_recipe(existing_id, title, instructions, ingredients, tags)
            updated += 1
        else:
            skipped += 1

    return added, updated, skipped

# grocery functions
# -----------------

def get_all_grocery_tags() -> list[str]:
    tags = set()
    with sqlite3.connect(DB_PATH) as conn:
        for (raw,) in conn.execute("SELECT COALESCE(tags, '') FROM grocery_items"):
            for part in raw.split(","):
                t = part.strip().lower()
                if t:
                    tags.add(t)
    return sorted(tags)

def get_grocery_items(tag: str = ""):
    want_tag = tag.strip().lower()
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id, name, quantity, is_checked, COALESCE(tags, '') FROM grocery_items ORDER BY is_checked ASC, id DESC"
        ).fetchall()
    if not want_tag:
        return rows
    return [
        row for row in rows
        if want_tag in [t.strip().lower() for t in row[4].split(",") if t.strip()]
    ]

def format_grocery_list_for_clipboard(tag: str = "", include_checked: bool = False) -> str:
    lines = []
    for _, name, qty, is_checked, _ in get_grocery_items(tag):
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

def add_grocery_items(items: list[tuple[str, str]], tags: str = ""):
    clean_tags = normalize_tags(tags)
    with sqlite3.connect(DB_PATH) as conn:
        for name, qty in items:
            cname, cqty = name.strip(), qty.strip()
            if not cname:
                continue
            row = conn.execute(
                "SELECT id, quantity, COALESCE(tags, '') FROM grocery_items WHERE LOWER(TRIM(name)) = LOWER(?) AND is_checked = 0 ORDER BY id DESC LIMIT 1",
                (cname,),
            ).fetchone()
            if row:
                merged_qty = merge_quantities(row[1] or "", cqty)
                merged_tags = normalize_tags(f"{row[2]}, {clean_tags}") if clean_tags else row[2]
                conn.execute(
                    "UPDATE grocery_items SET quantity = ?, tags = ? WHERE id = ?",
                    (merged_qty, merged_tags, row[0]),
                )
            else:
                conn.execute(
                    "INSERT INTO grocery_items (name, quantity, is_checked, tags) VALUES (?, ?, 0, ?)",
                    (cname, cqty, clean_tags),
                )

def update_grocery_item_tags(item_id: int, tags: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE grocery_items SET tags = ? WHERE id = ?",
            (normalize_tags(tags), item_id),
        )

def toggle_grocery_item(item_id: int, checked: bool):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("UPDATE grocery_items SET is_checked = ? WHERE id = ?", (1 if checked else 0, item_id))

def clear_checked_groceries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM grocery_items WHERE is_checked = 1")

def clear_all_groceries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM grocery_items")

# ingredients functions
# ---------------------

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
  

# task functions
# --------------

def get_tasks():
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute(
            "SELECT id, name, COALESCE(description, ''), frequency_days, due_date, is_completed "
            "FROM tasks ORDER BY is_completed ASC, due_date ASC, id DESC"
        ).fetchall()

def add_task(name: str, description: str, frequency_days: int, due_date: str | None = None):
    target_date = due_date or date.today().isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO tasks (name, description, frequency_days, due_date, is_completed) VALUES (?, ?, ?, ?, 0)",
            (name.strip(), description.strip(), frequency_days, target_date),
        )

def update_task(task_id: int, name: str, description: str, frequency_days: int, due_date: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE tasks SET name = ?, description = ?, frequency_days = ?, due_date = ? WHERE id = ?",
            (name.strip(), description.strip(), frequency_days, due_date, task_id),
        )

def complete_recurring_task(task_id: int) -> str:
    today_str = date.today().isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT name, COALESCE(description, ''), frequency_days FROM tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
        if not row:
            return today_str

        name, description, freq_days = row
        conn.execute("UPDATE tasks SET is_completed = 1 WHERE id = ?", (task_id,))
        conn.execute(
            "INSERT INTO tasks (name, description, frequency_days, due_date, is_completed) VALUES (?, ?, ?, ?, 0)",
            (name, description, freq_days, (date.today() + timedelta(days=freq_days)).isoformat()),
        )
    return today_str

def clear_completed_tasks():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM tasks WHERE is_completed = 1")

def delete_task(task_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))

def export_tasks_to_json() -> str:
    data = []
    for _, name, desc, freq_days, due_date, is_completed in get_tasks():
        if is_completed:
            continue
        item = {
            "name": name,
            "frequency_days": freq_days,
            "due_date": due_date,
        }
        if desc and desc.strip():
            item["description"] = desc.strip()
        data.append(item)
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


def find_active_task_id_by_name(name: str) -> int | None:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT id FROM tasks WHERE LOWER(TRIM(name)) = LOWER(?) AND is_completed = 0 ORDER BY id DESC LIMIT 1",
            (name.strip(),),
        ).fetchone()
        return row[0] if row else None


def import_tasks_from_json(raw: str, on_duplicate: str = "skip") -> tuple[int, int, int]:
    if on_duplicate not in ("skip", "overwrite"):
        raise ValueError("on_duplicate must be 'skip' or 'overwrite'.")

    data = json.loads(raw)
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ValueError("Expected a JSON list of tasks.")

    added = 0
    updated = 0
    skipped = 0
    today_str = date.today().isoformat()

    for item in data:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()
        if not name:
            continue

        description = str(item.get("description", "")).strip()
        try:
            freq_days = int(item.get("frequency_days", 7))
            if freq_days < 1:
                freq_days = 1
        except (TypeError, ValueError):
            freq_days = 7

        due_date = str(item.get("due_date", "")).strip() or today_str
        try:
            date.fromisoformat(due_date)
        except ValueError:
            due_date = today_str

        existing_id = find_active_task_id_by_name(name)
        if existing_id is None:
            add_task(name, description, freq_days, due_date)
            added += 1
        elif on_duplicate == "overwrite":
            update_task(existing_id, name, description, freq_days, due_date)
            updated += 1
        else:
            skipped += 1

    return added, updated, skipped

