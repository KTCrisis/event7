"""
event7 - Database error helpers
"""

UNIQUE_VIOLATION = "23505"  # PostgreSQL SQLSTATE


def is_unique_violation(exc: BaseException) -> bool:
    """True when the database refused a row that already exists.

    psycopg2 exposes the SQLSTATE as `pgcode`, the Supabase client (PostgREST)
    as `code`. Checking the code keeps this module free of driver imports.
    """
    return UNIQUE_VIOLATION in (getattr(exc, "pgcode", None), getattr(exc, "code", None))
