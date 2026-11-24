
from app.database.connection import engine
from app.database.base import Base


def create_tables():
    Base.metadata.create_all(bind=engine)
    print("CodeAI database tables created successfully!")


if __name__ == "__main__":
    create_tables()
