import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://canteen:canteen@localhost:5432/canteen")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
JWT_TTL_MINUTES = int(os.getenv("JWT_TTL_MINUTES", "480"))
MAX_OPEN_ORDERS_PER_PHONE = 3
ETA_WINDOW = 20
