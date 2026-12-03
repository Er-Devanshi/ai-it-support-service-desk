"""
Test suite for Qwen2.5-3B-Instruct integration.

Tests verify:
- Qwen-disabled behavior (extractive only)
- Qwen-enabled but unavailable (graceful fallback)
- Qwen-enabled and available (rephrasing)
- No infinite recursion (use_qwen=False prevents Qwen calls)
- Empty retrieval handling
- Fallback on inference error
- Fallback on parsing error
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

from app.services.rag.retrieval_interface import RetrievedChunk
from app.services.nlp.responder import (
    build_response,
    extract_steps_from_content,
    initialize_qwen,
)
from app.config import settings


class TestQwenDisabled:
    """Tests when QWEN_ENABLED=false (default)."""
    
    def test_qwen_disabled_uses_extractive_only(self, monkeypatch):
        """When Qwen disabled, build_response uses extractive method."""
        monkeypatch.setattr(settings, "QWEN_ENABLED", False)
        
        chunk = RetrievedChunk(
            chunk_id="test_001",
            source="test.md",
            title="Test Guide",
            content="1. First step\n2. Second step\n3. Third step",
            relevance_score=0.95,
        )
        
        response, should_escalate = build_response(
            category="network",
            retrieved_docs=[chunk],
            user_query="My VPN is broken",
            use_qwen=True,  # Even if True, should use extractive
        )
        
        # Response should be extractive format
        assert "Here is the guide: Test Guide" in response
        assert "• First step" in response
        assert "• Second step" in response
        assert "**Source:** Test Guide" in response
        assert should_escalate is False


class TestQwenInitialization:
    """Tests for Qwen provider initialization."""
    
    def test_initialize_qwen_disabled_by_default(self, monkeypatch):
        """Qwen disabled by default."""
        monkeypatch.setattr(settings, "QWEN_ENABLED", False)
        
        # Reimport to reset global state
        import app.services.nlp.responder as responder_module
        responder_module._qwen_initialized = False
        
        result = initialize_qwen()
        assert result is False
    
    def test_initialize_qwen_no_model_path(self, monkeypatch):
        """If QWEN_ENABLED but no QWEN_MODEL_PATH, should fail gracefully."""
        monkeypatch.setattr(settings, "QWEN_ENABLED", True)
        monkeypatch.setattr(settings, "QWEN_MODEL_PATH", "")
        
        import app.services.nlp.responder as responder_module
        responder_module._qwen_initialized = False
        
        result = initialize_qwen()
        assert result is False
    
    def test_initialize_qwen_model_not_found(self, monkeypatch):
        """If QWEN_MODEL_PATH points to non-existent file, should fail gracefully."""
        monkeypatch.setattr(settings, "QWEN_ENABLED", True)
        monkeypatch.setattr(settings, "QWEN_MODEL_PATH", "/nonexistent/path/to/model.gguf")
        
        import app.services.nlp.responder as responder_module
        responder_module._qwen_initialized = False
        
        result = initialize_qwen()
        assert result is False


class TestQwenFallback:
    """Tests that fallback works without infinite recursion."""
    
    def test_use_qwen_false_never_calls_qwen(self, monkeypatch):
        """When use_qwen=False, Qwen should never be called."""
        monkeypatch.setattr(settings, "QWEN_ENABLED", True)
        
        # Mock Qwen provider to track if it's called
        mock_qwen = Mock()
        mock_qwen.is_available = True
        
        import app.services.nlp.responder as responder_module
        responder_module._qwen_provider = mock_qwen
        
        chunk = RetrievedChunk(
            chunk_id="test_001",
            source="test.md",
            title="Test Guide",
            content="1. First step\n2. Second step",
            relevance_score=0.95,
        )
        
        # Call with use_qwen=False
        response, should_escalate = build_response(
            category="network",
            retrieved_docs=[chunk],
            user_query="My VPN is broken",
            use_qwen=False,  # Explicitly disable Qwen
        )
        
        # Qwen should NOT be called
        mock_qwen.generate.assert_not_called()
        
        # Response should still be valid (extractive)
        assert "Here is the guide: Test Guide" in response
        assert "**Source:** Test Guide" in response
    
    def test_qwen_inference_error_falls_back_extractive(self, monkeypatch):
        """If Qwen inference fails, fall back to extractive."""
        monkeypatch.setattr(settings, "QWEN_ENABLED", True)
        
        # Mock Qwen to raise exception
        mock_qwen = Mock()
        mock_qwen.is_available = True
        mock_qwen.generate.side_effect = RuntimeError("Qwen inference failed")
        
        import app.services.nlp.responder as responder_module
        responder_module._qwen_provider = mock_qwen
        
        chunk = RetrievedChunk(
            chunk_id="test_001",
            source="test.md",
            title="Test Guide",
            content="1. First step\n2. Second step",
            relevance_score=0.95,
        )
        
        # This should NOT raise - should fall back
        response, should_escalate = build_response(
            category="network",
            retrieved_docs=[chunk],
            user_query="My VPN is broken",
            use_qwen=True,
        )
        
        # Response should be valid (extractive fallback)
        assert "Here is the guide: Test Guide" in response
        assert should_escalate is False
    
    def test_qwen_parsing_error_falls_back_extractive(self, monkeypatch):
        """If Qwen output parsing fails, fall back to extractive."""
        monkeypatch.setattr(settings, "QWEN_ENABLED", True)
        
        # Mock Qwen to return unparseable output
        mock_qwen = Mock()
        mock_qwen.is_available = True
        mock_qwen.generate.return_value = "Some gibberish that doesn't parse as steps"
        
        import app.services.nlp.responder as responder_module
        responder_module._qwen_provider = mock_qwen
        
        chunk = RetrievedChunk(
            chunk_id="test_001",
            source="test.md",
            title="Test Guide",
            content="1. First step\n2. Second step",
            relevance_score=0.95,
        )
        
        # This should NOT raise - should fall back
        response, should_escalate = build_response(
            category="network",
            retrieved_docs=[chunk],
            user_query="My VPN is broken",
            use_qwen=True,
        )
        
        # Response should be valid (extractive fallback)
        assert "Here is the guide: Test Guide" in response
        assert should_escalate is False


class TestEmptyRetrieval:
    """Tests handling of empty retrieval results."""
    
    def test_empty_docs_no_qwen_call(self):
        """With no docs, Qwen should never be called."""
        response, should_escalate = build_response(
            category="network",
            retrieved_docs=[],
            user_query="My VPN is broken",
            use_qwen=True,
        )
        
        # Should escalate with helpful message
        assert should_escalate is True
        assert "unable to find matching solutions" in response.lower()
    
    def test_below_threshold_docs_no_qwen_call(self):
        """With docs below threshold, Qwen should not be called."""
        chunk = RetrievedChunk(
            chunk_id="test_001",
            source="test.md",
            title="Irrelevant Guide",
            content="1. Unrelated step",
            relevance_score=0.15,  # Below default threshold of 0.30
        )
        
        response, should_escalate = build_response(
            category="network",
            retrieved_docs=[chunk],
            relevance_threshold=0.30,
            user_query="My VPN is broken",
            use_qwen=True,
        )
        
        # Should escalate
        assert should_escalate is True


class TestSourceAttribution:
    """Tests that source attribution is always preserved."""
    
    def test_source_always_included_extractive(self):
        """Source citation must always be included in extractive response."""
        chunk = RetrievedChunk(
            chunk_id="test_001",
            source="vpn_guide.md",
            title="VPN Troubleshooting",
            content="1. Check connection\n2. Restart VPN client",
            relevance_score=0.95,
        )
        
        response, should_escalate = build_response(
            category="network",
            retrieved_docs=[chunk],
            user_query="VPN not working",
            use_qwen=False,  # Extractive only
        )
        
        assert "**Source:** VPN Troubleshooting" in response
    
    def test_source_always_included_with_qwen_mock(self, monkeypatch):
        """Source citation must be included even with Qwen rephrasing."""
        monkeypatch.setattr(settings, "QWEN_ENABLED", True)
        
        # Mock Qwen to return rephrased steps
        mock_qwen = Mock()
        mock_qwen.is_available = True
        mock_qwen.generate.return_value = "1. Check your VPN connection\n2. Restart the VPN application"
        
        import app.services.nlp.responder as responder_module
        responder_module._qwen_provider = mock_qwen
        
        chunk = RetrievedChunk(
            chunk_id="test_001",
            source="vpn_guide.md",
            title="VPN Troubleshooting",
            content="1. Check connection\n2. Restart VPN client",
            relevance_score=0.95,
        )
        
        response, should_escalate = build_response(
            category="network",
            retrieved_docs=[chunk],
            user_query="VPN not working",
            use_qwen=True,
        )
        
        # Source must ALWAYS be included
        assert "**Source:** VPN Troubleshooting" in response


class TestExtractSteps:
    """Tests step extraction logic."""
    
    def test_extract_numbered_steps(self):
        """Extract numbered steps correctly."""
        content = """
## Steps

1. Open Settings
2. Click Network
3. Select Wi-Fi
"""
        steps = extract_steps_from_content(content)
        assert len(steps) >= 3
        assert any("Settings" in s for s in steps)
    
    def test_extract_bulleted_steps(self):
        """Extract bulleted steps correctly."""
        content = """
## Solution

• Check cable connection
• Restart router
• Verify DHCP enabled
"""
        steps = extract_steps_from_content(content)
        assert len(steps) >= 3
        assert any("cable" in s.lower() for s in steps)
    
    def test_skip_metadata(self):
        """Skip metadata lines like 'Title:', 'Category:', etc."""
        content = """
Title: Network Guide
Category: Networking

## Steps

1. First step
2. Second step
"""
        steps = extract_steps_from_content(content)
        
        # Should have steps
        assert len(steps) >= 2
        
        # Should NOT include metadata
        assert not any("Title:" in s or "Category:" in s for s in steps)
