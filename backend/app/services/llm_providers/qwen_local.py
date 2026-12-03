"""
Qwen2.5-3B-Instruct Local Provider.

Loads GGUF model locally via llama-cpp-python.
CPU inference only (n_gpu_layers=0).

Timeout is enforced at the prompt level using signal/threading since llama-cpp-python
does not natively support per-call timeouts. This is a known limitation.
"""

import signal
import threading
import time
from pathlib import Path
from typing import Optional

from app.utils.logger import logger


class QwenLocalProvider:
    """
    Qwen2.5-3B-Instruct provider using llama-cpp-python for local GGUF inference.
    
    CPU-only (n_gpu_layers=0). No API keys required.
    
    Attributes:
        model_path: Path to .gguf model file
        is_available: True if model loaded successfully
        model: Loaded Llama model instance
    """
    
    def __init__(
        self,
        model_path: str,
        n_threads: int = 8,
        n_gpu_layers: int = 20,
        n_ctx: int = 2048,
        verbose: bool = False,
    ):
        """
        Initialize Qwen provider.
        
        Args:
            model_path: Absolute path to qwen2.5-3b-instruct-*.gguf file
            n_threads: CPU threads to use (default 8)
            n_ctx: Context window size (default 2048)
            verbose: Enable llama-cpp-python verbose output (default False)
        """
        self.model_path = Path(model_path)
        self.n_threads = n_threads
        self.n_gpu_layers = n_gpu_layers
        self.n_ctx = n_ctx
        self.model = None
        self.is_available = False
        
        self._load_model(verbose)
    
    def _load_model(self, verbose: bool) -> None:
        """
        Load GGUF model using llama-cpp-python.
        
        On failure, logs warning and sets is_available=False.
        Application continues with extractive-only responses.
        """
        try:
            # Import here to avoid hard dependency if not installed
            from llama_cpp import Llama
            
            if not self.model_path.exists():
                logger.error(f"Qwen model not found at {self.model_path}")
                return
            
            logger.info(f"Loading Qwen model from {self.model_path}...")
            
            self.model = Llama(
                model_path=str(self.model_path),
                n_threads=self.n_threads,
                n_ctx=self.n_ctx,
                n_gpu_layers=self.n_gpu_layers,
                verbose=verbose,
            )
            
            self.is_available = True
            logger.info(
                f"✓ Qwen model loaded successfully "
                f"(threads={self.n_threads}, ctx={self.n_ctx})"
            )
        
        except ImportError:
            logger.error(
                "llama-cpp-python not installed. Install with: pip install llama-cpp-python"
            )
        except Exception as e:
            logger.error(f"Failed to load Qwen model: {e}")
    
    def generate(
        self,
        prompt: str,
        max_tokens: int = 500,
        temperature: float = 0.3,
        timeout: int = 30,
    ) -> str:
        """
        Generate response from prompt using Qwen model.
        
        IMPORTANT: llama-cpp-python does NOT support per-call timeouts natively.
        This implementation attempts timeout via threading, which is best-effort only.
        Long responses (>timeout) WILL continue to completion.
        
        Args:
            prompt: Input prompt
            max_tokens: Maximum tokens to generate (default 500)
            temperature: Sampling temperature, 0.0-1.0 (default 0.3 for factual)
            timeout: Timeout in seconds (best-effort, NOT GUARANTEED)
        
        Returns:
            Generated text (or empty string on error)
        
        Raises:
            RuntimeError: If model not available
        """
        if not self.is_available or self.model is None:
            raise RuntimeError("Qwen model not available. Failed to load during initialization.")
        
        if not prompt or len(prompt.strip()) == 0:
            raise ValueError("Prompt cannot be empty")
        
        # Generate response with best-effort timeout
        # Note: This is NOT a true interrupt; long responses will finish
        result_container = {}
        error_container = {}
        
        def _generate_in_thread():
            try:
                result = self.model.create_completion(
                    prompt=prompt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    top_p=0.95,
                    stop=["\n\n", "User:", "Assistant:"],  # Natural stopping points
                )
                result_container["text"] = result.get("choices", [{}])[0].get("text", "").strip()
            except Exception as e:
                error_container["error"] = str(e)
        
        # Run generation in thread
        thread = threading.Thread(target=_generate_in_thread, daemon=False)
        thread.start()
        thread.join(timeout=timeout)
        
        # Check for errors
        if error_container:
            raise RuntimeError(f"Generation failed: {error_container['error']}")
        
        # Check if thread completed before timeout
        if thread.is_alive():
            logger.warning(
                f"Qwen generation exceeded timeout ({timeout}s), "
                "but will continue in background (cannot interrupt)"
            )
        
        return result_container.get("text", "")
    
    def __repr__(self) -> str:
        status = "ready" if self.is_available else "unavailable"
        return f"<QwenLocalProvider model={self.model_path.name} status={status}>"
