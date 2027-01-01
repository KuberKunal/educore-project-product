"""
EduCore SaaS ERP - AI Academic Commentary Service
Generates context-aware faculty report card remarks for schools and colleges.
"""

from decimal import Decimal
import re
from typing import Dict, Optional

from app.core.api_keys import get_api_key
from app.core.logging import logger


def _sanitize_text(value: str, max_len: int = 100) -> str:
    cleaned = re.sub(r"[\r\n\t]+", " ", value or "").strip()
    return cleaned[:max_len]


class AIService:
    @staticmethod
    def get_gemini_client():
        """Dynamically initialize Gemini client using centralized server-side API key."""
        api_key = get_api_key("gemini")
        if not api_key:
            return None
        try:
            from google import genai

            return genai.Client(api_key=api_key)
        except Exception as exc:
            logger.warning(f"Gemini client unavailable: {exc}")
            return None

    @classmethod
    def generate_report_comment(
        cls,
        student_name: str,
        cohort_label: str,
        scores: Dict[str, float],
        max_score: Optional[Decimal] = None,
    ) -> str:
        """
        Generate concise academic report commentary.
        Falls back deterministically when AI provider is unconfigured or times out.
        """
        safe_name = _sanitize_text(student_name, 80)
        safe_cohort = _sanitize_text(cohort_label, 60)
        safe_scores = {
            _sanitize_text(str(k), 50): round(float(v), 2)
            for k, v in (scores or {}).items()
        }
        scale_note = f" (out of {float(max_score):.0f})" if max_score else ""

        client = cls.get_gemini_client()
        if client:
            try:
                prompt = (
                    "You are assisting school/college faculty writing official academic transcripts. "
                    f"Write a concise 2-sentence objective academic remark for learner '{safe_name}' "
                    f"in cohort '{safe_cohort}' with assessment scores{scale_note}: {safe_scores}. "
                    "Focus strictly on academic strengths and next improvement steps."
                )
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt,
                )
                if response and getattr(response, "text", None):
                    return response.text.strip()[:500]
            except Exception as exc:
                logger.warning(f"Gemini comment generation failed, using deterministic fallback: {exc}")

        if safe_scores and max_score and float(max_score) > 0:
            first_subj, first_val = next(iter(safe_scores.items()))
            pct = (first_val / float(max_score)) * 100.0
            if pct >= 85:
                return f"{safe_name} achieved strong mastery in {first_subj} ({pct:.0f}%) and is encouraged to explore advanced coursework."
            if pct >= 60:
                return f"{safe_name} shows steady progress in {first_subj} ({pct:.0f}%) with room to strengthen consistency on complex problems."
            return f"{safe_name} needs structured revision and guided practice in {first_subj} ({pct:.0f}%) to meet term benchmarks."

        return f"{safe_name} demonstrates consistent participation and steady academic engagement."


ai_service = AIService()
