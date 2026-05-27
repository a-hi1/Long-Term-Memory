
import sys
sys.path.insert(0, '.')

print("Testing imports...")
from app.config import get_settings
print("Config loaded")
settings = get_settings()
print(f"Settings loaded: {settings.ENVIRONMENT}")
