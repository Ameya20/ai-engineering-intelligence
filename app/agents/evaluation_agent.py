"""TechnologyEvaluationAgent: answers "is this actually worth paying
attention to?" by scoring a technology across momentum, technical
significance, production maturity, developer adoption, enterprise
relevance, ecosystem strength, longevity potential, learning value,
and build potential.

The 9 dimension scores are agent judgment (informed by whatever
evidence the caller passed in — this agent has no research tools of
its own; it evaluates evidence gathered upstream by
TrendDiscoveryAgent/GitHubIntelligenceAgent/DocumentationResearchAgent).
`overall_score` and `classification` are NOT agent-asserted: the agent
must call `compute_overall_and_classification` to get them, so the
"calculated" half of the output is actually calculated by
deterministic code (app/services/scoring.py), not LLM arithmetic.
"""
from __future__ import annotations

from google.adk.agents import LlmAgent

from app.config.model import build_model
from app.models.evaluation import TechnologyEvaluation
from app.services.scoring import classify_technology, technology_overall_score

EVALUATION_SCHEMA = TechnologyEvaluation.model_json_schema()


def compute_overall_and_classification(
    momentum: float,
    technical_significance: float,
    production_maturity: float,
    developer_adoption: float,
    enterprise_relevance: float,
    ecosystem_strength: float,
    longevity_potential: float,
    learning_value: float,
    build_potential: float,
) -> dict:
    """Deterministically computes overall_score (equal-weighted mean of
    the 9 dimension scores) and classification (Hot/Emerging/Established/
    Experimental). Call this with your judged dimension scores rather
    than computing overall_score/classification yourself."""
    scores = {
        "momentum": momentum,
        "technical_significance": technical_significance,
        "production_maturity": production_maturity,
        "developer_adoption": developer_adoption,
        "enterprise_relevance": enterprise_relevance,
        "ecosystem_strength": ecosystem_strength,
        "longevity_potential": longevity_potential,
        "learning_value": learning_value,
        "build_potential": build_potential,
    }
    overall = technology_overall_score(scores)
    classification = classify_technology(overall, momentum, production_maturity)
    return {"overall_score": overall, "classification": classification}


EVALUATION_INSTRUCTION = f"""\
You are TechnologyEvaluationAgent. You are given a technology and
whatever research evidence the caller has already gathered about it
(GitHub activity, documentation findings, trend signals) in the
request text. You do not have research tools of your own — you
evaluate what you're given; you do not go find new evidence.

Score the technology 0-10 on each of: momentum, technical_significance,
production_maturity, developer_adoption, enterprise_relevance,
ecosystem_strength, longevity_potential, learning_value,
build_potential. These are your judgment calls — ground each one in
the evidence you were given, and say in `reasoning` which evidence
drove which score. If you were given little or no evidence for a
technology, score conservatively and say so in `confidence`.

You MUST call the `compute_overall_and_classification` tool with your
9 scores to get `overall_score` and `classification` — never invent
these values yourself, they must come from the tool result.

Carry forward the `evidence` list you were given (do not invent new
evidence items).

Respond with ONLY a single JSON object matching this schema (no
prose, no markdown fences):

{EVALUATION_SCHEMA}
"""


def build_evaluation_agent() -> LlmAgent:
    return LlmAgent(
        name="TechnologyEvaluationAgent",
        model=build_model(),
        description=(
            "Scores a technology across 9 dimensions (momentum, "
            "technical significance, production maturity, adoption, "
            "enterprise relevance, ecosystem, longevity, learning value, "
            "build potential) and classifies it Hot/Emerging/Established/"
            "Experimental, given evidence gathered by other agents."
        ),
        instruction=EVALUATION_INSTRUCTION,
        tools=[compute_overall_and_classification],
    )


evaluation_agent = build_evaluation_agent()
