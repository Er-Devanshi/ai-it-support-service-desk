"""
Test response generation with merged chunks.

Verifies that when multiple chunks from the same section are retrieved,
all steps are extracted and returned, not just the first chunk's steps.
"""

import pytest
from app.services.rag.retrieval_interface import RetrievedChunk
from app.services.nlp.responder import build_response, extract_steps_from_content


class TestMergedChunkResponses:
    """Tests for merged chunk response generation."""
    
    def test_single_chunk_response(self):
        """With a single chunk, response works as before."""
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
            user_query="test issue",
            use_qwen=False,
        )
        
        # All 3 steps should be in response
        assert "• First step" in response
        assert "• Second step" in response
        assert "• Third step" in response
        assert should_escalate is False
    
    def test_merged_multiple_parts_wifi_scenario(self):
        """
        Simulate the actual WiFi "connected but no internet" scenario:
        - Part 1: Symptoms + first step
        - Part 2: Steps 2-7
        
        Should merge and return all steps, not just the first one.
        """
        part1_content = """Topic: WiFi Connected but No Internet

**Symptoms:**
- Device connected but no internet
- Shows "Connected, no internet"

**Steps:**

1. **Check whether issue affects other devices.** Connect another device and test."""

        part2_content = """Topic: WiFi Connected but No Internet

**Steps (continued):**

2. **Reconnect to Wi-Fi.** Turn Wi-Fi off and on.

3. **Restart device.** Restart the computer.

4. **Check network config.** Run ipconfig.

5. **Renew network.** Run ipconfig /release and /renew.

6. **Check DNS.** Run ipconfig /flushdns.

7. **Run Windows troubleshooter.** Go to Settings."""

        # Simulate retrieval of multiple chunks from the same section
        chunks = [
            RetrievedChunk(
                chunk_id="wifi_part1",
                source="wifi.md",
                title="WiFi Connected but No Internet (Part 1)",
                content=part1_content,
                relevance_score=0.85,
            ),
            RetrievedChunk(
                chunk_id="wifi_part2",
                source="wifi.md",
                title="WiFi Connected but No Internet (Part 2)",
                content=part2_content,
                relevance_score=0.84,
            ),
        ]
        
        response, should_escalate = build_response(
            category="network",
            retrieved_docs=chunks,
            user_query="My laptop is connected to Wi-Fi, but I cannot access the internet",
            use_qwen=False,
        )
        
        # Response should contain steps from BOTH parts
        assert "Check whether issue affects other devices" in response
        assert "Reconnect to Wi-Fi" in response
        assert "Restart device" in response
        assert "Check network config" in response
        assert "Renew network" in response
        assert "Check DNS" in response
        assert "Run Windows troubleshooter" in response
        
        # Should NOT escalate since we found good docs
        assert should_escalate is False
        
        # Count bullet points (extracted steps)
        bullet_count = response.count("\n• ")
        # Should have at least 7 steps, not just 1
        assert bullet_count >= 7, f"Expected at least 7 steps, got {bullet_count}"


class TestStepExtraction:
    """Tests for step extraction from content."""
    
    def test_extract_all_numbered_steps(self):
        """Extract all numbered steps from content."""
        content = """1. First step
2. Second step
3. Third step
4. Fourth step
5. Fifth step"""
        
        steps = extract_steps_from_content(content)
        assert len(steps) == 5
        assert steps[0].startswith("First")
        assert steps[4].startswith("Fifth")
    
    def test_extract_bold_numbered_steps(self):
        """Extract numbered steps even when they have bold formatting."""
        content = """1. **First step.** Description here.
2. **Second step.** More description.
3. **Third step.** Final description."""
        
        steps = extract_steps_from_content(content)
        assert len(steps) == 3
        # Bold formatting should be preserved in extracted text
        assert "First step" in steps[0]
        assert "Second step" in steps[1]
        assert "Third step" in steps[2]
    
    def test_no_duplicate_header_in_extraction(self):
        """When extracting from merged content, don't duplicate section headers."""
        content = """Topic: Test Section

Steps:
1. First
2. Second

Topic: Test Section

3. Third"""
        
        steps = extract_steps_from_content(content)
        # Should extract 3 steps, but "Topic: Test Section" should not appear
        assert len(steps) >= 3
        assert not any("Topic:" in s for s in steps)


class TestResponseFormat:
    """Tests for response formatting."""
    
    def test_response_includes_source_citation(self):
        """Response must always include source citation."""
        chunk = RetrievedChunk(
            chunk_id="test_001",
            source="wifi.md",
            title="WiFi Troubleshooting",
            content="1. Step one\n2. Step two",
            relevance_score=0.95,
        )
        
        response, _ = build_response(
            category="network",
            retrieved_docs=[chunk],
            user_query="WiFi issue",
            use_qwen=False,
        )
        
        assert "**Source:** WiFi Troubleshooting" in response
    
    def test_response_format_with_title(self):
        """Response includes guide title."""
        chunk = RetrievedChunk(
            chunk_id="test_001",
            source="test.md",
            title="My Test Guide",
            content="1. Test step",
            relevance_score=0.95,
        )
        
        response, _ = build_response(
            category="general",
            retrieved_docs=[chunk],
            user_query="test",
            use_qwen=False,
        )
        
        assert "Here is the guide: My Test Guide" in response
