"""
Extractive responder: builds responses from retrieved knowledge chunks.

Never invents or hallucinates content. Extracts only real steps (numbered/bulleted items)
from retrieved docs, joined as clean prose. Never includes metadata lines like CATEGORY:, Title:, etc.

If no documents meet the relevance threshold, suggests ticket creation/escalation.

Optional Qwen2.5-3B-Instruct integration for response rephrasing (disabled by default).
When enabled and available, Qwen rephrase extracted steps for clarity.
Fallback to extractive response if Qwen unavailable or fails.
"""

import re
from typing import List, Dict, Optional, Tuple

from app.services.rag.retrieval_interface import RetrievedChunk
from app.config import settings
from app.utils.logger import logger


# Global Qwen provider instance (lazy-loaded on first use)
_qwen_provider: Optional[object] = None
_qwen_initialized = False


def initialize_qwen() -> bool:
    """
    Initialize Qwen provider if enabled.
    
    Returns:
        True if Qwen loaded successfully, False otherwise
    """
    global _qwen_provider, _qwen_initialized
    
    if _qwen_initialized:
        return _qwen_provider is not None
    
    _qwen_initialized = True
    
    if not settings.QWEN_ENABLED:
        logger.debug("Qwen integration disabled (QWEN_ENABLED=false)")
        return False
    
    if not settings.QWEN_MODEL_PATH:
        logger.warning("Qwen enabled but QWEN_MODEL_PATH not set. Disabling.")
        return False
    
    try:
        from app.services.llm_providers.qwen_local import QwenLocalProvider
        
        _qwen_provider = QwenLocalProvider(
            model_path=settings.QWEN_MODEL_PATH,
            n_threads=settings.QWEN_N_THREADS,
            n_gpu_layers=settings.QWEN_N_GPU_LAYERS,
            n_ctx=settings.QWEN_N_CTX,
            verbose=False,
        )
        
        if _qwen_provider.is_available:
            logger.info("✓ Qwen provider initialized and ready")
            return True
        else:
            logger.warning("Qwen provider failed to load. Using extractive-only responses.")
            _qwen_provider = None
            return False
    
    except Exception as e:
        logger.error(f"Failed to initialize Qwen provider: {e}")
        _qwen_provider = None
        return False



def extract_steps_from_content(text: str) -> List[str]:
    """
    Extract ONLY real steps (numbered or bulleted items, preferably under a Steps/Solution heading).
    Skip metadata lines (Title:, CATEGORY:, Topic:, PROBLEM:, etc.).
    Join wrapped continuations of the same sentence.
    
    Returns:
        List of clean step texts (deduplicated, no metadata)
    """
    lines = text.split("\n")
    steps = []
    in_steps_section = False
    current_step = ""
    
    # Metadata patterns to skip
    metadata_patterns = [
        r"^(Title|TITLE|Topic|TOPIC|CATEGORY|Category|PROBLEM|Problem|Description):\s*",
        r"^FAQ\s+\d+",
        r"^---",
    ]
    
    for line in lines:
        original_line = line
        line = line.strip()
        
        # Skip empty lines
        if not line:
            if current_step:
                steps.append(current_step.strip())
                current_step = ""
            in_steps_section = False
            continue
        
        # Check for "Steps" or "Solution" or "Resolution" section headers
        if re.match(r"^(Steps|Solution|Resolution|Troubleshooting|How to)s?", line, re.IGNORECASE):
            in_steps_section = True
            if current_step:
                steps.append(current_step.strip())
                current_step = ""
            continue
        
        # Skip metadata lines
        is_metadata = False
        for pattern in metadata_patterns:
            if re.match(pattern, line):
                is_metadata = True
                break
        
        if is_metadata:
            if current_step:
                steps.append(current_step.strip())
                current_step = ""
            in_steps_section = False
            continue
        
        # Check if line is a numbered/bulleted step
        step_match = re.match(r"^[\d]+[\.\)]\s+(.+)$|^[•\-\*]\s+(.+)$", line)
        
        if step_match:
            # New step found
            if current_step:
                steps.append(current_step.strip())
            step_text = step_match.group(1) or step_match.group(2)
            current_step = step_text
        elif current_step and (in_steps_section or steps):
            # Continuation of previous step (wrapped line)
            current_step += " " + line
        elif in_steps_section and len(line) > 10:
            # In a steps section and this looks like prose -> treat as step
            if current_step:
                steps.append(current_step.strip())
            current_step = line
    
    # Add final step
    if current_step:
        steps.append(current_step.strip())
    
    return steps


def _merge_related_chunks(chunks: List[RetrievedChunk]) -> str:
    """
    Merge chunks that are part of the same section.
    
    If chunks have titles like:
      - "Topic — Section Name (Part 1)"
      - "Topic — Section Name (Part 2)"
    
    They are merged into a single content block with both parts combined.
    
    Args:
        chunks: List of RetrievedChunk objects, potentially from the same section
    
    Returns:
        Combined content string from all related chunks
    """
    if not chunks:
        return ""
    
    if len(chunks) == 1:
        return chunks[0].content
    
    # Extract base title (remove " (Part N)" suffix)
    def get_base_title(title: str) -> str:
        return re.sub(r'\s*\(Part\s+\d+\)\s*$', '', title, flags=re.IGNORECASE)
    
    base_title = get_base_title(chunks[0].title)
    
    # Collect all chunks with the same base title
    related_chunks = [
        chunk for chunk in chunks
        if get_base_title(chunk.title) == base_title
    ]
    
    # Sort by part number if present, otherwise keep original order
    def extract_part_num(title: str) -> int:
        match = re.search(r'\(Part\s+(\d+)\)', title, re.IGNORECASE)
        return int(match.group(1)) if match else 999
    
    related_chunks.sort(key=lambda c: extract_part_num(c.title))
    
    # Merge content, removing duplicate headers and metadata
    merged_lines = []
    seen_headers = set()
    
    for chunk in related_chunks:
        lines = chunk.content.split('\n')
        for line in lines:
            stripped = line.strip()
            
            # Skip duplicate section headers
            if stripped.startswith('Topic:') or stripped.startswith('Title:'):
                if stripped in seen_headers:
                    continue
                seen_headers.add(stripped)
            
            merged_lines.append(line)
    
    merged_content = '\n'.join(merged_lines).strip()
    return merged_content


def build_response(
    category: str,
    retrieved_docs: List[RetrievedChunk],
    relevance_threshold: float = settings.RAG_RELEVANCE_THRESHOLD,
    user_query: str = "",
    use_qwen: bool = True,
) -> Tuple[str, bool]:
    """
    Build a response from retrieved chunks.
    
    Args:
        category: Issue category (for context)
        retrieved_docs: List of RetrievedChunk from retriever
        relevance_threshold: Minimum relevance score to use
        user_query: Original user message (for Qwen context, ignored if use_qwen=False)
        use_qwen: If True, attempt Qwen rephrasing (default). If False, extractive only.
    
    Returns:
        (response_text, should_escalate)
        - response_text: The formatted response (intro + extracted steps + Source line)
        - should_escalate: True if no good docs were found
    """
    
    # Filter by relevance
    good_docs = [
        doc for doc in retrieved_docs
        if doc.relevance_score is not None and doc.relevance_score >= relevance_threshold
    ]
    
    if not good_docs:
        # No documents above threshold -> suggest ticket
        return (
            "I was unable to find matching solutions in the knowledge base for your issue.\n\n"
            "Please create a support ticket so our IT team can assist you further.",
            True,  # escalate
        )
    
    # === FIX: Merge related chunks from the same section ===
    # If we have multiple chunks with the same base title (e.g., "... (Part 1)", "... (Part 2)"),
    # merge them to get complete steps from the entire section instead of just the first chunk.
    merged_content = _merge_related_chunks(good_docs)
    
    # Use first doc's title for display
    doc_title = good_docs[0].title
    
    # Extract steps from merged content (which may include multiple chunks)
    steps = extract_steps_from_content(merged_content)
    
    # Try Qwen rephrasing if enabled, available, and we have steps to rephrase
    if use_qwen and steps and _qwen_provider and _qwen_provider.is_available:
        try:
            refined_steps = _rephrase_with_qwen(steps, category, user_query, doc_title)
            if refined_steps:
                steps = refined_steps  # Use refined steps
        except Exception as e:
            # Qwen failed, fall back to extractive (use_qwen prevents infinite recursion)
            logger.debug(f"Qwen rephrasing failed: {e}, using extractive steps")
    
    # Format response with steps (either original extracted or Qwen-rephrased)
    response = f"Here is the guide: {doc_title}\n"
    
    if steps:
        for step in steps:
            response += f"\n• {step}"
    else:
        # No steps found, use first 3 sentences of merged content
        sentences = re.split(r'(?<=[.!?])\s+', merged_content)[:3]
        content_snippet = ' '.join(sentences)
        response = f"Here is the guide: {doc_title}\n\n{content_snippet}"
    
    # Add Source line (REQUIRED - never omit)
    response += f"\n\n**Source:** {doc_title}"
    
    return response, False  # no escalation needed


def _rephrase_with_qwen(
    steps: List[str],
    category: str,
    user_query: str,
    doc_title: str,
) -> Optional[List[str]]:
    """
    Rephrase extracted steps using Qwen for clarity.
    
    Returns:
        List of rephrased steps, or None if rephrasing failed
    """
    if not steps or not user_query:
        return None
    
    # Build prompt - constrained to stay faithful to KB
    prompt = f"""You are an IT support assistant. Using the provided troubleshooting steps, 
rewrite them in clear, numbered format for a non-technical user.

Category: {category}
User Issue: {user_query}
Knowledge Base: {doc_title}

Original Steps:
{chr(10).join(['- ' + s for s in steps])}

Rewrite as numbered steps (1. 2. 3. etc). Keep each step concise (1-2 sentences max).
Do not add new steps or modify the troubleshooting logic.
Stay faithful to the original KB content.

Rephrased Steps:"""
    
    try:
        response = _qwen_provider.generate(
            prompt=prompt,
            max_tokens=settings.QWEN_MAX_TOKENS,
            temperature=settings.QWEN_TEMPERATURE,
            timeout=settings.QWEN_TIMEOUT,
        )
        
        # Parse numbered response
        logger.info("QWEN RAW OUTPUT: %s", response)
        refined = _parse_qwen_response(response)
        logger.info("QWEN PARSED STEPS: %s", refined)
        return refined if refined else None
    
    except Exception as e:
        logger.debug(f"Qwen generation error: {e}")
        return None


def _parse_qwen_response(response: str) -> Optional[List[str]]:
    """
    Parse numbered steps from Qwen output.
    Remove duplicate steps while preserving their order.
    """
    if not response or not response.strip():
        return None

    steps = []
    seen_steps = set()

    for line in response.strip().splitlines():
        line = line.strip()

        if not line:
            continue

        match = re.match(r"^\d+[\.\)]\s+(.+)$", line)

        if match:
            step_text = match.group(1).strip()
            # Remove unnecessary trailing instruction text generated by the model
            step_text = re.sub(
               r"\s+To fix\b.*$",
               "",
               step_text,
               flags=re.IGNORECASE
            ).strip()

            if not step_text:
                continue

            normalized_step = re.sub(
                r"\s+",
                " ",
                step_text.lower()
            ).strip()

            if normalized_step not in seen_steps:
                seen_steps.add(normalized_step)
                steps.append(step_text)

    return steps if steps else None


def build_escalation_response(reason: Optional[str] = None) -> str:
    """
    Build a response when escalation is required (no knowledge base match).
    """
    msg = "I was unable to resolve your issue automatically.\n\n"
    if reason:
        msg += f"Reason: {reason}\n\n"
    msg += "A support ticket will be created for you, and our IT team will assist shortly."
    return msg
