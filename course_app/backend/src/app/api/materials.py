import asyncio
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AfterValidator, BaseModel, Field

from app.api.deps import (
    CurrentUserDep,
    EditorDep,
    StorageDep,
    get_editor_membership,
    get_membership,
)
from app.db.models import Material, MaterialKind, MaterialStatus
from app.db.session import SessionDep
from app.domain.extraction import EXTRACTORS, get_extension
from app.domain.materials import find_phase_numbers, list_materials

MAX_FILE_BYTES = 50 * 1024 * 1024

router = APIRouter(tags=["materials"])


def check_file_type(filename: str) -> str:
    if get_extension(filename) not in EXTRACTORS:
        raise ValueError(f"must be one of {', '.join(EXTRACTORS)}")
    return filename


class MaterialInput(BaseModel):
    filename: Annotated[str, Field(max_length=255), AfterValidator(check_file_type)]
    size_bytes: Annotated[int, Field(gt=0, le=MAX_FILE_BYTES)]
    kind: MaterialKind
    week: Annotated[int, Field(ge=1, le=30)]


class MaterialOutput(BaseModel):
    id: UUID
    filename: str
    kind: MaterialKind
    week: int
    status: MaterialStatus
    error: str | None
    # The phase that uses the file.
    phase_number: int | None


class Upload(BaseModel):
    material_id: UUID
    # The browser sends the file here with PUT, without going through this server.
    url: str


async def get_editable_material(
    material_id: UUID, db: SessionDep, user: CurrentUserDep
) -> Material:
    material = await db.get(Material, material_id)
    if not material:
        raise HTTPException(404, "Material not found")
    await get_editor_membership(await get_membership(material.course_id, db, user))
    return material


EditableMaterialDep = Annotated[Material, Depends(get_editable_material)]


@router.get("/courses/{course_id}/materials")
async def get_materials(db: SessionDep, editor: EditorDep) -> list[MaterialOutput]:
    materials = await list_materials(db, editor.course_id)
    phase_numbers = await find_phase_numbers(db, [item.id for item in materials])
    return [
        MaterialOutput(
            id=material.id,
            filename=material.filename,
            kind=material.kind,
            week=material.week,
            status=material.status,
            error=material.error,
            phase_number=phase_numbers.get(material.id),
        )
        for material in materials
    ]


@router.post("/courses/{course_id}/materials", status_code=201)
async def start_upload(
    data: MaterialInput, db: SessionDep, storage: StorageDep, editor: EditorDep
) -> Upload:
    material = Material(course_id=editor.course_id, **data.model_dump())
    db.add(material)
    await db.commit()
    url = storage.build_upload_url(material.storage_key, material.size_bytes)
    return Upload(material_id=material.id, url=url)


@router.post("/materials/{material_id}/complete", status_code=204)
async def complete_upload(
    db: SessionDep, storage: StorageDep, material: EditableMaterialDep
) -> None:
    if material.status != MaterialStatus.UPLOADING:
        return
    if not await asyncio.to_thread(storage.exists, material.storage_key):
        raise HTTPException(409, "The file has not been uploaded")
    material.status = MaterialStatus.PROCESSING
    await db.commit()


@router.delete("/materials/{material_id}", status_code=204)
async def delete_material(
    db: SessionDep, storage: StorageDep, material: EditableMaterialDep
) -> None:
    if await find_phase_numbers(db, [material.id]):
        raise HTTPException(409, "This file is used in a phase")
    await db.delete(material)
    await db.commit()
    await asyncio.to_thread(storage.delete, material.storage_key)
