"""
Verify that Qwen is disabled during test execution.
This test ensures the conftest.py fix prevents Qwen model loading.
"""

import pytest
from app.config import settings
from app.services.nlp import responder


def test_qwen_disabled_during_tests():
    """Verify QWEN_ENABLED is False in test environment."""
    assert settings.QWEN_ENABLED is False, "Qwen should be disabled in tests"


def test_qwen_provider_not_initialized():
    """Verify Qwen provider singleton is not loaded."""
    # Initialize if not already done
    responder.initialize_qwen()
    
    # Should remain None since QWEN_ENABLED is False
    assert responder._qwen_provider is None, \
        "Qwen provider should not be initialized when QWEN_ENABLED=false"


def test_chat_works_without_qwen(client):
    """Verify chat endpoint works without Qwen loaded."""
    # This test would have crashed with access violation before the fix
    res = client.post("/api/chat", json={"message": "My Wi-Fi is not working"})
    
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "answered"
    assert "reply" in data
    assert len(data["reply"]) > 0
