import psycopg

from backend.core.config import settings

def get_connection():
    return psycopg.connect(settings.database_url)