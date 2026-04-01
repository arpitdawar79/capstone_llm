"""
Prompt loader utility for externalizing LLM prompts.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


class PromptLoader:
    """Loads and formats prompts from external markdown files."""

    BASE_DIR = Path(__file__).parent
    PROMPTS_DIR = BASE_DIR / "prompts"

    @classmethod
    def load_prompt(cls, filename: str, section: str | None = None) -> str:
        """Load a prompt from a markdown file.
        
        Args:
            filename: Name of the markdown file (e.g., 'intake_agent.md')
            section: Optional section to extract (e.g., 'System Prompt')
            
        Returns:
            The prompt text
        """
        file_path = cls.PROMPTS_DIR / filename
        if not file_path.exists():
            raise FileNotFoundError(f"Prompt file not found: {file_path}")

        content = file_path.read_text(encoding="utf-8")

        if section:
            # Extract section between ## headers
            pattern = rf"## {re.escape(section)}\n\n(.*?)(?=\n## |\Z)"
            match = re.search(pattern, content, re.DOTALL)
            if match:
                return match.group(1).strip()
            raise ValueError(f"Section '{section}' not found in {filename}")

        return content.strip()

    @classmethod
    def format_prompt(cls, filename: str, section: str | None = None, **kwargs: Any) -> str:
        """Load and format a prompt with template variables.
        
        Args:
            filename: Name of the markdown file
            section: Optional section to extract
            **kwargs: Template variables to substitute
            
        Returns:
            Formatted prompt text
        """
        template = cls.load_prompt(filename, section)

        # Replace {variable} placeholders
        for key, value in kwargs.items():
            if isinstance(value, list):
                value = ", ".join(str(v) for v in value) if value else "none"
            elif value is None:
                value = "not specified"
            elif isinstance(value, int):
                value = f"{value:,}"
            template = template.replace(f"{{{key}}}", str(value))

        return template

    @classmethod
    def get_system_prompt(cls, agent_name: str) -> str:
        """Get system prompt for an agent.
        
        Args:
            agent_name: Name of the agent (intake, matching, advisory)
            
        Returns:
            System prompt text
        """
        filename = f"{agent_name}_agent.md"
        return cls.load_prompt(filename, "System Prompt")

    @classmethod
    def get_user_prompt(cls, agent_name: str, **kwargs: Any) -> str:
        """Get formatted user prompt for an agent.
        
        Args:
            agent_name: Name of the agent
            **kwargs: Template variables
            
        Returns:
            Formatted user prompt text
        """
        filename = f"{agent_name}_agent.md"
        return cls.format_prompt(filename, "User Prompt Template", **kwargs)
