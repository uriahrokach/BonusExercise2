"""Stands in for the AI until an agent framework is chosen."""

from itertools import batched, groupby

from app.agent.outline import (
    LessonPlan,
    Outline,
    OutlineRequest,
    SourceMaterial,
    UnitPlan,
)

PASSAGES_PER_LESSON = 3
WEEK_LABELS = {"en": "Week", "he": "שבוע"}
PART_LABELS = {"en": "part", "he": "חלק"}


async def propose_outline(request: OutlineRequest) -> Outline:
    """One unit per week, with each file split into equal lessons."""
    weeks = groupby(
        sorted(request.materials, key=lambda material: material.week),
        key=lambda material: material.week,
    )
    return Outline(
        units=[
            UnitPlan(
                title=f"{WEEK_LABELS[request.language]} {week}",
                lessons=[
                    lesson
                    for material in materials
                    for lesson in plan_lessons(material, PART_LABELS[request.language])
                ],
            )
            for week, materials in weeks
        ]
    )


def plan_lessons(material: SourceMaterial, part_label: str) -> list[LessonPlan]:
    # Leaves room for the part number within the goal's length limit.
    name = material.filename.rsplit(".", 1)[0][:150]
    return [
        LessonPlan(
            goal=f"{name}, {part_label} {number}",
            concept_tags=[],
            source_chunk_ids=[passage.chunk_id for passage in passages],
        )
        for number, passages in enumerate(
            batched(material.passages, PASSAGES_PER_LESSON, strict=False), start=1
        )
    ]
