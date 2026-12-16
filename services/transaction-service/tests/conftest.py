import os

# Tests never touch a real database. SQLite in-memory satisfies the
# DATABASE_URL requirement at import time without any credential.
os.environ.setdefault("DATABASE_URL", "sqlite://")
