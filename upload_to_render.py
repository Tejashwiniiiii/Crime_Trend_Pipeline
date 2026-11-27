
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from config import PROCESSED_DATA_DIR


# ==================================================
# 1. RENDER DATABASE CONNECTION DETAILS
# ==================================================

print("\n========================================")
print("   RENDER POSTGRESQL DATABASE CONNECTION")
print("========================================\n")

host = input("Render External Database Hostname: ").strip()
database = input("Database name: ").strip()
username = input("Database username: ").strip()
password = input("Database password: ").strip()

if not all([host, database, username, password]):
    raise ValueError("All database details are required.")

# IMPORTANT:
# Use the complete hostname from the External Database URL.
# Do not enter the Internal Database hostname.

database_url = URL.create(
    drivername="postgresql+psycopg2",
    username=username,
    password=password,
    host=host,
    port=5432,
    database=database,
    query={"sslmode": "require"}
)

print("\nDatabase details prepared successfully.")


# ==================================================
# 2. CHECK TRANSFORMED CSV FILE
# ==================================================

csv_file = PROCESSED_DATA_DIR / "crime_transformed.csv"

if not csv_file.exists():
    raise FileNotFoundError(
        f"Transformed CSV file not found: {csv_file}"
    )

print("\nReading transformed crime data...")

df = pd.read_csv(csv_file)

print("Records found:", len(df))
print("Columns:", df.columns.tolist())

if df.empty:
    raise ValueError("The transformed CSV file is empty.")

if len(df.columns) == 0:
    raise ValueError("No columns found in the CSV file.")


# ==================================================
# 3. CREATE DATABASE ENGINE
# ==================================================

engine = create_engine(
    database_url,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 20}
)


try:

    # ==============================================
    # 4. TEST DATABASE CONNECTION
    # ==============================================

    print("\nConnecting to Render PostgreSQL...")

    with engine.connect() as connection:

        result = connection.execute(
            text("SELECT 1")
        ).scalar()

        print("Database connection successful:", result)


    # ==============================================
    # 5. CHECK WHETHER TABLE ALREADY EXISTS
    # ==============================================

    with engine.begin() as connection:

        exists = connection.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                    AND table_name = 'crime_data'
                )
            """)
        ).scalar()

        if exists:

            raise RuntimeError(
                "\nThe crime_data table already exists.\n"
                "Upload stopped to protect existing records.\n"
                "No existing table was replaced."
            )


        # ==========================================
        # 6. UPLOAD DATA TO RENDER POSTGRESQL
        # ==========================================

        print("\nUploading crime records to Render...")

        df.to_sql(
            name="crime_data",
            con=connection,
            schema="public",
            if_exists="fail",
            index=False,
            chunksize=500,
            method="multi"
        )


        # ==========================================
        # 7. VERIFY UPLOADED RECORDS
        # ==========================================

        count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM public.crime_data
            """)
        ).scalar()

        print("\n========================================")
        print("       UPLOAD COMPLETED SUCCESSFULLY")
        print("========================================")

        print("CSV records:", len(df))
        print("Database records:", count)

        if count != len(df):
            raise RuntimeError(
                "Record count mismatch. Please investigate."
            )

        print("\nAll records verified successfully!")


finally:

    engine.dispose()

    print("\nDatabase connection closed.")
