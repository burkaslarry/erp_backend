# Backend Tests
import pytest
import json
from fastapi.testclient import TestClient
import sys
sys.path.insert(0, '/app/backend/src')

# Will import main when FastAPI app is ready
