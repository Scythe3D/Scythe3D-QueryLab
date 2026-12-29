from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Callable


SampleBuilder = Callable[[Path], None]


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA journal_mode=WAL")
    return connection


def _date(start: date, days: int) -> str:
    return (start + timedelta(days=days)).isoformat()


def build_retail(path: Path) -> None:
    rng = random.Random(20261228)
    connection = _connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE categories (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE
            );
            CREATE TABLE customers (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                region TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE products (
                id INTEGER PRIMARY KEY,
                sku TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                category_id INTEGER NOT NULL REFERENCES categories(id),
                price_cents INTEGER NOT NULL CHECK(price_cents >= 0),
                stock INTEGER NOT NULL CHECK(stock >= 0),
                status TEXT NOT NULL CHECK(status IN ('active','discontinued'))
            );
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY,
                customer_id INTEGER NOT NULL REFERENCES customers(id),
                order_date TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending','paid','shipped','cancelled','refunded')),
                total_cents INTEGER NOT NULL CHECK(total_cents >= 0)
            );
            CREATE TABLE order_items (
                id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL REFERENCES orders(id),
                product_id INTEGER NOT NULL REFERENCES products(id),
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                unit_price_cents INTEGER NOT NULL CHECK(unit_price_cents >= 0)
            );
            CREATE INDEX idx_customers_region ON customers(region);
            CREATE INDEX idx_products_category ON products(category_id);
            CREATE INDEX idx_orders_customer_date ON orders(customer_id, order_date);
            CREATE INDEX idx_orders_status_date ON orders(status, order_date);
            CREATE INDEX idx_order_items_order ON order_items(order_id);
            CREATE INDEX idx_order_items_product ON order_items(product_id);
            """
        )
        categories = [
            ("Audio",), ("Wearables",), ("Home",), ("Office",), ("Outdoor",),
            ("Accessories",), ("Lighting",), ("Storage",),
        ]
        connection.executemany("INSERT INTO categories(name) VALUES (?)", categories)
        first_names = ["Avery", "Blake", "Casey", "Devon", "Emerson", "Finley", "Gray", "Harper", "Indigo", "Jordan", "Kai", "Logan", "Morgan", "Noor", "Oakley", "Parker", "Quinn", "Reese", "Riley", "Skyler", "Taylor", "Val", "Winter", "Yael"]
        last_names = ["Alvarez", "Brooks", "Chen", "Diaz", "Ellis", "Ford", "Grant", "Hayes", "Ivanov", "Jones", "Kim", "Lee", "Mason", "Nguyen", "Ortiz", "Patel", "Quinn", "Rivera", "Singh", "Turner", "Vega", "Wright", "Young", "Zhang"]
        regions = ["North", "South", "East", "West", "Central"]
        customers = []
        for index in range(1, 121):
            first = first_names[(index * 5 + 1) % len(first_names)]
            last = last_names[(index * 7 + 3) % len(last_names)]
            customers.append((index, f"{first} {last}", f"customer{index}@example.test", regions[index % len(regions)], _date(date(2024, 1, 1), index * 3)))
        connection.executemany("INSERT INTO customers(id,name,email,region,created_at) VALUES (?,?,?,?,?)", customers)

        product_names = {
            1: ["Aurora Headphones", "Bassline Earbuds", "Studio Monitor", "Pocket Speaker", "Wireless DAC"],
            2: ["Pulse Watch", "Trail Band", "Focus Ring", "Stride Pod", "Signal Clip"],
            3: ["Nest Kettle", "Drift Lamp", "Haven Diffuser", "Summit Kettle", "Ember Mug"],
            4: ["Desk Mat Pro", "Ergo Stand", "Paper Plane Notebook", "Cable Dock", "Organizer Tray"],
            5: ["Trail Flask", "Summit Pack", "Basecamp Lantern", "Ridge Bottle", "Field Kit"],
            6: ["Grip Sleeve", "Screen Guard", "Keycap Set", "Dock Mat", "Cable Tie Kit"],
            7: ["Halo Bulb", "Arc Strip", "Beacon Desk Light", "Lumen Panel", "Glow Stick"],
            8: ["Vault Drive 1TB", "Cube SSD 512GB", "Archive Case", "Dock Station", "Cable Wallet"],
        }
        products = []
        sku_number = 1000
        for category_id in range(1, 9):
            for item_index, name in enumerate(product_names[category_id], start=1):
                sku_number += 1
                products.append((sku_number, f"SKU-{sku_number}", name, category_id, rng.randint(900, 26000), rng.randint(0, 180), "active" if (sku_number + item_index) % 17 else "discontinued"))
        connection.executemany(
            "INSERT INTO products(id,sku,name,category_id,price_cents,stock,status) VALUES (?,?,?,?,?,?,?)",
            [(index, sku, name, category_id, price, stock, status) for index, (sku_number, sku, name, category_id, price, stock, status) in enumerate(products, start=1)],
        )
        product_ids = [row[0] for row in connection.execute("SELECT id FROM products ORDER BY id").fetchall()]
        statuses = ["pending", "paid", "shipped", "cancelled", "refunded"]
        status_weights = [8, 62, 22, 5, 3]
        orders = []
        order_items = []
        item_id = 1
        for order_id in range(1, 901):
            customer_id = ((order_id * 11) % 120) + 1
            order_date = _date(date(2025, 1, 1), rng.randrange(0, 720))
            status = rng.choices(statuses, weights=status_weights, k=1)[0]
            item_count = rng.randint(1, 5)
            selected_products = rng.sample(product_ids, min(item_count, len(product_ids)))
            total = 0
            for product_id in selected_products:
                quantity = rng.randint(1, 4)
                price = rng.randint(900, 26000)
                total += quantity * price
                order_items.append((item_id, order_id, product_id, quantity, price))
                item_id += 1
            orders.append((order_id, customer_id, order_date, status, total))
        connection.executemany("INSERT INTO orders(id,customer_id,order_date,status,total_cents) VALUES (?,?,?,?,?)", orders)
        connection.executemany("INSERT INTO order_items(id,order_id,product_id,quantity,unit_price_cents) VALUES (?,?,?,?,?)", order_items)
        connection.commit()
    finally:
        connection.close()


def build_library(path: Path) -> None:
    rng = random.Random(8675309)
    connection = _connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE authors (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                birth_year INTEGER NOT NULL
            );
            CREATE TABLE books (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                author_id INTEGER NOT NULL REFERENCES authors(id),
                genre TEXT NOT NULL,
                published_year INTEGER NOT NULL,
                pages INTEGER NOT NULL CHECK(pages > 0),
                available INTEGER NOT NULL DEFAULT 1 CHECK(available IN (0,1))
            );
            CREATE TABLE members (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                joined_on TEXT NOT NULL
            );
            CREATE TABLE loans (
                id INTEGER PRIMARY KEY,
                book_id INTEGER NOT NULL REFERENCES books(id),
                member_id INTEGER NOT NULL REFERENCES members(id),
                borrowed_on TEXT NOT NULL,
                due_on TEXT NOT NULL,
                returned_on TEXT
            );
            CREATE INDEX idx_books_author ON books(author_id);
            CREATE INDEX idx_books_genre ON books(genre);
            CREATE INDEX idx_loans_member ON loans(member_id);
            CREATE INDEX idx_loans_book ON loans(book_id);
            """
        )
        first = ["Nia", "Owen", "Priya", "Quincy", "Rosa", "Sam", "Tessa", "Umar", "Vera", "Wes", "Ximena", "Yusuf", "Zoe", "Amara", "Basil", "Cleo", "Dante", "Elif", "Felix", "Greta"]
        last = ["Abbott", "Brennan", "Cruz", "Doyle", "Espinoza", "Frost", "Gomez", "Hale", "Ibarra", "Jensen", "Kaur", "Larsen", "Mbeki", "Novak", "Okafor", "Petrov", "Quill", "Reyes", "Shaw", "Tran"]
        authors = [(i, f"{first[i % len(first)]} {last[(i * 3) % len(last)]}", 1940 + (i * 7) % 65) for i in range(1, 25)]
        connection.executemany("INSERT INTO authors(id,name,birth_year) VALUES (?,?,?)", authors)
        genres = ["Mystery", "Science Fiction", "History", "Poetry", "Essays", "Fantasy", "Biography", "Technology"]
        titles = ["The Quiet Algorithm", "Saltwater Signals", "A Cartographer's Error", "Winter in the Labyrinth", "The Last Semaphore", "Small Machines", "The Glass Orchard", "Notes from Orbit", "The Paper Telescope", "The Ninth Equinox", "Where Rivers Meet", "The Ledger of Leaves", "A Brief History of Fog", "The Static Garden", "The Long Division", "The Amber Frequency", "Children of the Tide", "The Midnight Archive", "The Weight of Maps", "The Copper Comet"]
        books = []
        for book_id in range(1, 181):
            books.append((book_id, f"{titles[book_id % len(titles)]} {book_id // len(titles) + 1}", (book_id % 24) + 1, genres[book_id % len(genres)], 1950 + (book_id * 13) % 70, rng.randint(120, 620), 1 if book_id % 11 else 0))
        connection.executemany("INSERT INTO books(id,title,author_id,genre,published_year,pages,available) VALUES (?,?,?,?,?,?,?)", books)
        members = [(i, f"{first[(i * 2) % len(first)]} {last[(i * 5) % len(last)]}", f"member{i}@example.test", _date(date(2023, 1, 1), i * 5)) for i in range(1, 81)]
        connection.executemany("INSERT INTO members(id,name,email,joined_on) VALUES (?,?,?,?)", members)
        loans = []
        loan_id = 1
        for book_id in range(1, 181):
            for copy_index in range(rng.randint(2, 7)):
                member_id = ((book_id * 17 + copy_index * 5) % 80) + 1
                borrowed = date(2025, 1, 1) + timedelta(days=rng.randrange(0, 600))
                due = borrowed + timedelta(days=21)
                returned = due - timedelta(days=rng.randrange(0, 14)) if rng.random() > 0.18 else None
                loans.append((loan_id, book_id, member_id, borrowed.isoformat(), due.isoformat(), returned.isoformat() if returned else None))
                loan_id += 1
        connection.executemany("INSERT INTO loans(id,book_id,member_id,borrowed_on,due_on,returned_on) VALUES (?,?,?,?,?,?)", loans)
        connection.commit()
    finally:
        connection.close()


def build_sports(path: Path) -> None:
    rng = random.Random(31415926)
    connection = _connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE teams (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                city TEXT NOT NULL,
                founded_year INTEGER NOT NULL
            );
            CREATE TABLE players (
                id INTEGER PRIMARY KEY,
                team_id INTEGER NOT NULL REFERENCES teams(id),
                name TEXT NOT NULL,
                position TEXT NOT NULL,
                jersey_number INTEGER NOT NULL UNIQUE
            );
            CREATE TABLE games (
                id INTEGER PRIMARY KEY,
                home_team_id INTEGER NOT NULL REFERENCES teams(id),
                away_team_id INTEGER NOT NULL REFERENCES teams(id),
                game_date TEXT NOT NULL,
                home_score INTEGER NOT NULL,
                away_score INTEGER NOT NULL,
                venue TEXT NOT NULL
            );
            CREATE TABLE player_game_stats (
                id INTEGER PRIMARY KEY,
                game_id INTEGER NOT NULL REFERENCES games(id),
                player_id INTEGER NOT NULL REFERENCES players(id),
                points INTEGER NOT NULL,
                rebounds INTEGER NOT NULL,
                assists INTEGER NOT NULL,
                minutes REAL NOT NULL
            );
            CREATE INDEX idx_players_team ON players(team_id);
            CREATE INDEX idx_games_date ON games(game_date);
            CREATE INDEX idx_stats_game ON player_game_stats(game_id);
            CREATE INDEX idx_stats_player ON player_game_stats(player_id);
            """
        )
        cities = ["North", "Harbor", "Summit", "River", "Cedar", "Lakeside", "Meadow", "Canyon"]
        mascots = ["Foxes", "Comets", "Wolves", "Herons", "Bears", "Otters", "Pumas", "Cranes"]
        teams = [(i, f"{cities[i % len(cities)]} {mascots[i % len(mascots)]}", cities[i % len(cities)], 1990 + i * 2) for i in range(1, 17)]
        connection.executemany("INSERT INTO teams(id,name,city,founded_year) VALUES (?,?,?,?)", teams)
        first = ["Alex", "Bea", "Cole", "Drew", "Eli", "Faye", "Gus", "Hope", "Iris", "Jude", "Kira", "Leo", "Maya", "Nico", "Opal", "Pax"]
        last = ["Archer", "Blake", "Carter", "Dawson", "Ellery", "Fischer", "Grady", "Hayward", "Ivers", "Jolley", "Keller", "Lindqvist", "Mercer", "Nolan", "Osborne", "Pruitt"]
        positions = ["Guard", "Forward", "Center"]
        players = []
        for player_id in range(1, 121):
            players.append((player_id, ((player_id - 1) % 16) + 1, f"{first[player_id % len(first)]} {last[(player_id * 3) % len(last)]}", positions[player_id % 3], player_id + 10))
        connection.executemany("INSERT INTO players(id,team_id,name,position,jersey_number) VALUES (?,?,?,?,?)", players)
        games = []
        venues = ["Cedar Arena", "Harbor Dome", "Summit Field", "River Park", "Meadow Court"]
        game_id = 1
        for day in range(120):
            home = (day * 5) % 16 + 1
            away = (day * 7 + 3) % 16 + 1
            if away == home:
                away = away % 16 + 1
            home_score = rng.randint(78, 124)
            away_score = rng.randint(72, 121)
            games.append((game_id, home, away, _date(date(2025, 10, 1), day), home_score, away_score, venues[day % len(venues)]))
            game_id += 1
        connection.executemany("INSERT INTO games(id,home_team_id,away_team_id,game_date,home_score,away_score,venue) VALUES (?,?,?,?,?,?,?)", games)
        stats = []
        stat_id = 1
        for game in games:
            for team_id in (game[1], game[2]):
                roster = [p for p in players if p[1] == team_id]
                for player in rng.sample(roster, min(5, len(roster))):
                    stats.append((stat_id, game[0], player[0], rng.randint(4, 38), rng.randint(1, 16), rng.randint(0, 14), round(rng.uniform(18, 38), 1)))
                    stat_id += 1
        connection.executemany("INSERT INTO player_game_stats(id,game_id,player_id,points,rebounds,assists,minutes) VALUES (?,?,?,?,?,?,?)", stats)
        connection.commit()
    finally:
        connection.close()


def build_healthcare(path: Path) -> None:
    rng = random.Random(602214)
    connection = _connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE providers (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                specialty TEXT NOT NULL,
                clinic TEXT NOT NULL
            );
            CREATE TABLE patients (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                birth_year INTEGER NOT NULL,
                insurance_plan TEXT NOT NULL
            );
            CREATE TABLE visits (
                id INTEGER PRIMARY KEY,
                patient_id INTEGER NOT NULL REFERENCES patients(id),
                provider_id INTEGER NOT NULL REFERENCES providers(id),
                visit_date TEXT NOT NULL,
                reason TEXT NOT NULL,
                copay_cents INTEGER NOT NULL
            );
            CREATE TABLE claims (
                id INTEGER PRIMARY KEY,
                visit_id INTEGER NOT NULL REFERENCES visits(id),
                amount_cents INTEGER NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('submitted','approved','denied','paid'))
            );
            CREATE INDEX idx_patients_plan ON patients(insurance_plan);
            CREATE INDEX idx_visits_patient_date ON visits(patient_id, visit_date);
            CREATE INDEX idx_visits_provider ON visits(provider_id);
            CREATE INDEX idx_claims_visit ON claims(visit_id);
            """
        )
        specialties = ["Family Medicine", "Cardiology", "Pediatrics", "Dermatology", "Orthopedics", "Internal Medicine"]
        clinics = ["North Clinic", "Harbor Clinic", "Summit Clinic", "Cedar Clinic"]
        first = ["Amara", "Bennett", "Cora", "Diego", "Elena", "Farid", "Greta", "Hugo", "Imani", "Jonas", "Kira", "Liam", "Mira", "Noah", "Olive", "Pablo"]
        last = ["Ahmed", "Baker", "Costa", "Dunn", "Ellison", "Ford", "Grant", "Hughes", "Ivers", "Jensen", "Klein", "Lopez", "Moss", "Nguyen", "Owens", "Price"]
        providers = [(i, f"Dr. {first[i % len(first)]} {last[(i * 5) % len(last)]}", specialties[i % len(specialties)], clinics[i % len(clinics)]) for i in range(1, 41)]
        connection.executemany("INSERT INTO providers(id,name,specialty,clinic) VALUES (?,?,?,?)", providers)
        plans = ["Basic", "Standard", "Plus", "Family"]
        patients = [(i, f"{first[(i * 3) % len(first)]} {last[(i * 7) % len(last)]}", 1945 + (i * 11) % 60, plans[i % len(plans)]) for i in range(1, 161)]
        connection.executemany("INSERT INTO patients(id,name,birth_year,insurance_plan) VALUES (?,?,?,?)", patients)
        reasons = ["Annual exam", "Follow-up", "Injury evaluation", "Lab review", "Vaccination", "Chronic care check", "Skin concern", "Joint pain"]
        visits = []
        for visit_id in range(1, 701):
            patient_id = ((visit_id * 13) % 160) + 1
            provider_id = ((visit_id * 17) % 40) + 1
            visits.append((visit_id, patient_id, provider_id, _date(date(2025, 1, 1), (visit_id * 3) % 730), reasons[visit_id % len(reasons)], rng.choice([1500, 2500, 4000, 7500])))
        connection.executemany("INSERT INTO visits(id,patient_id,provider_id,visit_date,reason,copay_cents) VALUES (?,?,?,?,?,?)", visits)
        statuses = ["submitted", "approved", "denied", "paid"]
        weights = [15, 25, 10, 50]
        claims = [(visit_id, rng.randint(8000, 180000), rng.choices(statuses, weights=weights, k=1)[0]) for visit_id in range(1, 701)]
        connection.executemany("INSERT INTO claims(visit_id,amount_cents,status) VALUES (?,?,?)", claims)
        connection.commit()
    finally:
        connection.close()


SAMPLE_BUILDERS: dict[str, tuple[str, str, str, SampleBuilder]] = {
    "retail": (
        "Retail Analytics",
        "Fictional retail customers, products, orders, and order items with relationships and indexes.",
        "Generated fictional sample data created for QueryLab. No external dataset license applies.",
        build_retail,
    ),
    "library": (
        "Library Operations",
        "Fictional authors, books, members, and lending history for SQL practice.",
        "Generated fictional sample data created for QueryLab. No external dataset license applies.",
        build_library,
    ),
    "sports": (
        "Sports Statistics",
        "Fictional teams, players, games, and player-game statistics.",
        "Generated fictional sample data created for QueryLab. No external dataset license applies.",
        build_sports,
    ),
    "healthcare": (
        "Healthcare Operations",
        "Fictional providers, patients, visits, and claims for relational query practice. Not medical advice.",
        "Generated fictional sample data created for QueryLab. No external dataset license applies.",
        build_healthcare,
    ),
}


def build_sample(sample_key: str, path: Path) -> None:
    if sample_key not in SAMPLE_BUILDERS:
        raise KeyError(sample_key)
    SAMPLE_BUILDERS[sample_key][3](path)


def sample_catalog() -> list[dict[str, object]]:
    return [
        {
            "id": key,
            "name": value[0],
            "description": value[1],
            "license": value[2],
        }
        for key, value in SAMPLE_BUILDERS.items()
    ]
