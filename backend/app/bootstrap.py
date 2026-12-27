from app.services.media import ensure_bucket
from scripts.initialize import main as initialize


if __name__ == "__main__":
    initialize()
    ensure_bucket()
