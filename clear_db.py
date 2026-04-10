from sqlalchemy import create_engine, MetaData
from sqlalchemy.orm import sessionmaker
import os

# Database URL
SQLALCHEMY_DATABASE_URL = "sqlite:///./vetkraft.db"

def clear_database():
    if not os.path.exists("./vetkraft.db"):
        print("Database file not found.")
        return

    engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
    
    # Tables to clear in order (to handle foreign keys)
    tables = [
        "medical_records",
        "pets",
        "patients",
        "doctors",
        "locations",
        "clinics"
    ]
    
    metadata = MetaData()
    metadata.reflect(bind=engine)
    
    conn = engine.connect()
    transaction = conn.begin()
    try:
        for table_name in tables:
            if table_name in metadata.tables:
                print(f"Clearing table: {table_name}")
                conn.execute(metadata.tables[table_name].delete())
            else:
                print(f"Table {table_name} not found in metadata.")
        transaction.commit()
        print("All tables cleared successfully.")
    except Exception as e:
        transaction.rollback()
        print(f"Error clearing tables: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    clear_database()
