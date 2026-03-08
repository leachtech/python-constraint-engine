import tokenize
import io
from typing import List, Dict, Any
import logging

logger = logging.getLogger(__name__)

SIGNAL_TYPES = {'TODO', 'FIXME', 'HACK', 'NOTE', 'XXX'}

def detect_signals(file_content: str, file_path: str) -> List[Dict[str, Any]]:
    """
    Detect signals in Python source using tokenize (proper lexer, not regex).
    Returns list of dicts with signal_type, line_number, context.
    """
    signals = []
    lines = file_content.splitlines(keepends=True)

    try:
        tokens = tokenize.generate_tokens(io.StringIO(file_content).readline)
        for tok in tokens:
            if tok.type == tokenize.COMMENT:
                comment = tok.string
                line_num = tok.start[0]
                # Capture context: up to 3 lines before and after
                start = max(0, line_num - 4)
                end = min(len(lines), line_num + 3)
                context = ''.join(lines[start:end])

                # Check for all signal words in the comment (case‑insensitive)
                for signal in SIGNAL_TYPES:
                    if signal in comment.upper():
                        signals.append({
                            'signal_type': signal,
                            'file_path': file_path,
                            'line_number': line_num,
                            'context': context
                        })
                # Continue scanning – a comment may contain multiple signals
    except Exception as e:
        logger.warning(f"Tokenization error in {file_path}: {e}")

    return signals
