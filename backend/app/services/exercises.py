from __future__ import annotations

import json
from typing import Any

from app.core.errors import QueryLabError
from app.services.databases import DatabaseService
from app.services.executor import SqliteExecutor


EXERCISES: list[dict[str, Any]] = [
    {
        "id": "select-products",
        "title": "Select active products",
        "category": "Basic SELECT",
        "difficulty": "Beginner",
        "sample_key": "retail",
        "instructions": "Return the id, SKU, name, and price_cents for every active product. Do not return discontinued products.",
        "expected_sql": "SELECT id, sku, name, price_cents FROM products WHERE status = 'active' ORDER BY name",
        "solution_sql": "SELECT id, sku, name, price_cents\nFROM products\nWHERE status = 'active'\nORDER BY name;",
        "hints": ["Use SELECT with a column list.", "Filter status with WHERE.", "ORDER BY is optional for correctness but makes review easier."],
    },
    {
        "id": "filter-orders",
        "title": "Filter recent paid orders",
        "category": "WHERE",
        "difficulty": "Beginner",
        "sample_key": "retail",
        "instructions": "Return order id, customer_id, order_date, and total_cents for paid orders placed on or after 2026-01-01.",
        "expected_sql": "SELECT id, customer_id, order_date, total_cents FROM orders WHERE status = 'paid' AND order_date >= '2026-01-01'",
        "solution_sql": "SELECT id, customer_id, order_date, total_cents\nFROM orders\nWHERE status = 'paid'\n  AND order_date >= '2026-01-01';",
        "hints": ["Combine conditions with AND.", "Dates are stored as ISO text, so string comparison works."],
    },
    {
        "id": "top-customers",
        "title": "Top customers by order count",
        "category": "Sorting",
        "difficulty": "Beginner",
        "sample_key": "retail",
        "instructions": "Return customer_id and order_count for the ten customers with the most orders, highest count first.",
        "expected_sql": "SELECT customer_id, COUNT(*) AS order_count FROM orders GROUP BY customer_id ORDER BY order_count DESC, customer_id LIMIT 10",
        "solution_sql": "SELECT customer_id, COUNT(*) AS order_count\nFROM orders\nGROUP BY customer_id\nORDER BY order_count DESC, customer_id\nLIMIT 10;",
        "hints": ["COUNT(*) counts rows per group.", "Use ORDER BY and LIMIT."],
    },
    {
        "id": "category-sales",
        "title": "Revenue by category",
        "category": "Aggregates",
        "difficulty": "Intermediate",
        "sample_key": "retail",
        "instructions": "Return each category name and total revenue in cents from order_items joined to products and categories. Include only paid or shipped orders. Sort by revenue descending.",
        "expected_sql": "SELECT c.name AS category, SUM(oi.quantity * oi.unit_price_cents) AS revenue_cents FROM order_items oi JOIN orders o ON o.id = oi.order_id JOIN products p ON p.id = oi.product_id JOIN categories c ON c.id = p.category_id WHERE o.status IN ('paid','shipped') GROUP BY c.id, c.name ORDER BY revenue_cents DESC",
        "solution_sql": "SELECT c.name AS category,\n       SUM(oi.quantity * oi.unit_price_cents) AS revenue_cents\nFROM order_items oi\nJOIN orders o ON o.id = oi.order_id\nJOIN products p ON p.id = oi.product_id\nJOIN categories c ON c.id = p.category_id\nWHERE o.status IN ('paid', 'shipped')\nGROUP BY c.id, c.name\nORDER BY revenue_cents DESC;",
        "hints": ["Join through order_items to products and categories.", "Filter the order status before or in WHERE.", "GROUP BY category id keeps same-name categories separate if needed."],
    },
    {
        "id": "having-threshold",
        "title": "Categories above a revenue threshold",
        "category": "GROUP BY / HAVING",
        "difficulty": "Intermediate",
        "sample_key": "retail",
        "instructions": "Using paid and shipped orders, return category name and order item quantity total for categories whose total quantity is greater than 100.",
        "expected_sql": "SELECT c.name AS category, SUM(oi.quantity) AS units FROM order_items oi JOIN orders o ON o.id = oi.order_id JOIN products p ON p.id = oi.product_id JOIN categories c ON c.id = p.category_id WHERE o.status IN ('paid','shipped') GROUP BY c.id, c.name HAVING SUM(oi.quantity) > 100 ORDER BY units DESC",
        "solution_sql": "SELECT c.name AS category, SUM(oi.quantity) AS units\nFROM order_items oi\nJOIN orders o ON o.id = oi.order_id\nJOIN products p ON p.id = oi.product_id\nJOIN categories c ON c.id = p.category_id\nWHERE o.status IN ('paid', 'shipped')\nGROUP BY c.id, c.name\nHAVING SUM(oi.quantity) > 100\nORDER BY units DESC;",
        "hints": ["HAVING filters aggregate results.", "WHERE filters rows before grouping."],
    },
    {
        "id": "customer-order-join",
        "title": "Customers with order details",
        "category": "INNER JOIN",
        "difficulty": "Intermediate",
        "sample_key": "retail",
        "instructions": "Return customer name, region, order id, and order total for shipped orders. Sort by customer name then order id.",
        "expected_sql": "SELECT c.name AS customer, c.region, o.id AS order_id, o.total_cents FROM orders o JOIN customers c ON c.id = o.customer_id WHERE o.status = 'shipped' ORDER BY c.name, o.id",
        "solution_sql": "SELECT c.name AS customer, c.region, o.id AS order_id, o.total_cents\nFROM orders o\nJOIN customers c ON c.id = o.customer_id\nWHERE o.status = 'shipped'\nORDER BY c.name, o.id;",
        "hints": ["Choose which table provides each column.", "INNER JOIN keeps only matching rows."],
    },
    {
        "id": "products-without-sales",
        "title": "Products without sales",
        "category": "LEFT JOIN",
        "difficulty": "Intermediate",
        "sample_key": "retail",
        "instructions": "Return product id and name for active products that have never appeared in order_items.",
        "expected_sql": "SELECT p.id, p.name FROM products p LEFT JOIN order_items oi ON oi.product_id = p.id WHERE p.status = 'active' AND oi.id IS NULL ORDER BY p.name",
        "solution_sql": "SELECT p.id, p.name\nFROM products p\nLEFT JOIN order_items oi ON oi.product_id = p.id\nWHERE p.status = 'active'\n  AND oi.id IS NULL\nORDER BY p.name;",
        "hints": ["LEFT JOIN preserves unmatched left-side rows.", "A NULL right-side key identifies no match."],
    },
    {
        "id": "above-average-customers",
        "title": "Above-average customer spend",
        "category": "Subqueries",
        "difficulty": "Advanced",
        "sample_key": "retail",
        "instructions": "Return customer id and total spent for customers whose total order value is greater than the average customer total. Include all order statuses.",
        "expected_sql": "SELECT customer_id, SUM(total_cents) AS total_spent FROM orders GROUP BY customer_id HAVING SUM(total_cents) > (SELECT AVG(total_spent) FROM (SELECT customer_id, SUM(total_cents) AS total_spent FROM orders GROUP BY customer_id)) ORDER BY total_spent DESC",
        "solution_sql": "SELECT customer_id, SUM(total_cents) AS total_spent\nFROM orders\nGROUP BY customer_id\nHAVING SUM(total_cents) > (\n    SELECT AVG(total_spent)\n    FROM (\n        SELECT customer_id, SUM(total_cents) AS total_spent\n        FROM orders\n        GROUP BY customer_id\n    )\n)\nORDER BY total_spent DESC;",
        "hints": ["Compute per-customer totals once in a subquery.", "AVG over grouped totals is different from AVG(total_cents)."],
    },
    {
        "id": "monthly-revenue-cte",
        "title": "Monthly revenue with a CTE",
        "category": "CTEs",
        "difficulty": "Advanced",
        "sample_key": "retail",
        "instructions": "Use a common table expression to calculate monthly revenue from paid orders in 2026. Return month (YYYY-MM), order count, and revenue cents sorted by month.",
        "expected_sql": "WITH monthly AS (SELECT substr(order_date,1,7) AS month, COUNT(*) AS order_count, SUM(total_cents) AS revenue_cents FROM orders WHERE status='paid' AND order_date >= '2026-01-01' AND order_date < '2027-01-01' GROUP BY month) SELECT month, order_count, revenue_cents FROM monthly ORDER BY month",
        "solution_sql": "WITH monthly AS (\n    SELECT substr(order_date, 1, 7) AS month,\n           COUNT(*) AS order_count,\n           SUM(total_cents) AS revenue_cents\n    FROM orders\n    WHERE status = 'paid'\n      AND order_date >= '2026-01-01'\n      AND order_date < '2027-01-01'\n    GROUP BY month\n)\nSELECT month, order_count, revenue_cents\nFROM monthly\nORDER BY month;",
        "hints": ["WITH name AS (...) creates a reusable query result.", "substr(order_date,1,7) extracts YYYY-MM."],
    },
    {
        "id": "player-scoring-rank",
        "title": "Rank players by game scoring",
        "category": "Window functions",
        "difficulty": "Advanced",
        "sample_key": "sports",
        "instructions": "Return player name, game id, points, and a descending rank of points within each game. Include only the top two scorers per game using a window function or equivalent SQLite approach.",
        "expected_sql": "WITH ranked AS (SELECT p.name, s.game_id, s.points, RANK() OVER (PARTITION BY s.game_id ORDER BY s.points DESC, p.name) AS points_rank FROM player_game_stats s JOIN players p ON p.id = s.player_id) SELECT name, game_id, points, points_rank FROM ranked WHERE points_rank <= 2 ORDER BY game_id, points_rank, name",
        "solution_sql": "WITH ranked AS (\n    SELECT p.name, s.game_id, s.points,\n           RANK() OVER (PARTITION BY s.game_id ORDER BY s.points DESC, p.name) AS points_rank\n    FROM player_game_stats s\n    JOIN players p ON p.id = s.player_id\n)\nSELECT name, game_id, points, points_rank\nFROM ranked\nWHERE points_rank <= 2\nORDER BY game_id, points_rank, name;",
        "hints": ["PARTITION BY game_id restarts ranking for each game.", "RANK assigns the same rank to tied values."],
    },
]


def public_exercises(progress: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for exercise in EXERCISES:
        item = {key: value for key, value in exercise.items() if key not in {"expected_sql", "solution_sql"}}
        item["progress"] = progress.get(exercise["id"], {"status": "not_started", "attempts": 0})
        result.append(item)
    return result


def get_exercise(exercise_id: str) -> dict[str, Any]:
    for exercise in EXERCISES:
        if exercise["id"] == exercise_id:
            return exercise
    raise QueryLabError(404, "Exercise not found.")


def _canonical_rows(result: dict[str, Any]) -> list[str]:
    return [json.dumps(row, sort_keys=True, separators=(",", ":"), default=str) for row in result["rows"]]


class ExerciseService:
    def __init__(self, databases: DatabaseService, executor: SqliteExecutor, max_sql_chars: int):
        self.databases = databases
        self.executor = executor
        self.max_sql_chars = max_sql_chars

    def list_exercises(self, progress: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        return public_exercises(progress)

    def get_exercise(self, exercise_id: str, progress: dict[str, dict[str, Any]], owner_id: str | None = None) -> dict[str, Any]:
        exercise = get_exercise(exercise_id)
        public = {key: value for key, value in exercise.items() if key not in {"expected_sql", "solution_sql"}}
        public["progress"] = progress.get(exercise_id, {"status": "not_started", "attempts": 0})
        record, _ = self.databases.ensure_exercise_database(exercise_id, exercise["sample_key"], owner_id or "")
        public["database_id"] = record["id"]
        public["schema"] = self.databases.schema(record["id"], owner_id=owner_id)
        return public

    def reveal_solution(self, exercise_id: str) -> dict[str, str]:
        exercise = get_exercise(exercise_id)
        return {"exercise_id": exercise_id, "solution_sql": exercise["solution_sql"]}

    def evaluate(self, exercise_id: str, sql: str, owner_id: str | None = None) -> dict[str, Any]:
        exercise = get_exercise(exercise_id)
        _, path = self.databases.ensure_exercise_database(exercise_id, exercise["sample_key"], owner_id or "")
        try:
            actual = self.executor.execute(path, sql, confirmed=False, read_only=True, max_sql_chars=self.max_sql_chars)
        except QueryLabError as error:
            return {"passed": False, "message": "Your SQL could not be executed.", "error": error.detail, "attempt_recorded": True}
        if actual["statement_type"] != "query":
            return {"passed": False, "message": "This exercise expects a read query that returns rows.", "error": None}
        expected = self.executor.execute(path, exercise["expected_sql"], confirmed=False, read_only=True, max_sql_chars=self.max_sql_chars)
        passed = actual["columns"] == expected["columns"] and _canonical_rows(actual) == _canonical_rows(expected)
        return {
            "passed": passed,
            "message": "Correct — your result matches the expected behavior." if passed else "Not quite. Compare your columns, filters, grouping, joins, and ordering semantics.",
            "actual_columns": actual["columns"],
            "expected_columns": expected["columns"],
            "actual_preview": actual["rows"][:5],
            "expected_preview": expected["rows"][:5],
            "actual_row_count": actual["row_count"],
            "expected_row_count": expected["row_count"],
            "truncated": actual["truncated"] or expected["truncated"],
        }
