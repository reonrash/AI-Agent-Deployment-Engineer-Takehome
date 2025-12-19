"""Utility functions for story generation."""

import re


def count_paragraphs(text: str) -> int:
    """
    Count paragraphs in text.

    A paragraph is defined as text separated by blank lines (one or more
    newlines with optional whitespace).

    Args:
        text: The text to count paragraphs in

    Returns:
        Number of paragraphs found in the text
    """
    text = text.strip()
    if not text:
        return 0

    # Split by one or more blank lines (two or more newlines with optional
    # whitespace)
    paragraphs = re.split(r'\n\s*\n', text)

    # Filter out empty paragraphs
    paragraphs = [p.strip() for p in paragraphs if p.strip()]

    return len(paragraphs)
