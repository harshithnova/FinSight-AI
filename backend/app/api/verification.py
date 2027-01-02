"""Local, explicit review operations. Nothing is approved by validation."""
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints

from .library import DB
from .research import local
from ..extraction import review
from ..db.promotion import conflict

router=APIRouter(prefix="/documents/{document_id}/review",tags=["Financial verification"],
                 dependencies=[Depends(local)])
State=Literal["PENDING_REVIEW","VALIDATED","NEEDS_REVIEW","APPROVED","REJECTED"]
Reason=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=500)]


class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid")


class Target(Strict):
    slot: str
    revision: str


class Approval(Strict):
    targets: list[Target]=Field(min_length=1,max_length=20)
    confirm: Literal["APPROVE"]
    company_code: str | None=Field(default=None,pattern=r"^[A-Z][A-Z0-9_-]{1,19}$")
    confirm_official: bool = False
    source_url: HttpUrl | None=None
    reason: Reason | None=None


class Decision(Strict):
    targets: list[Target]=Field(min_length=1,max_length=1)
    reason: Reason


class Correction(Decision):
    choice: int | None=Field(default=None,ge=0)
    source_page: int | None=Field(default=None,ge=1)
    region: Literal["left","right","full"]="full"


@router.post("/validate")
def validate(document_id: UUID,request: Request,db: DB):
    return review.execute(db,request.app.state.settings,document_id.hex)


@router.get("")
def queue(document_id: UUID,db: DB,state: State | None=None,include_final: bool=False):
    """By default show all unfinished slots."""
    _,_,run,snapshot=review.setup(db,document_id.hex)
    items=review.current(db,document_id.hex,snapshot,run)
    return [item for item in items.values() if (item["state"]==state if state else include_final or
                                                item["state"] not in ("APPROVED","REJECTED"))]


@router.get("/history")
def history(document_id: UUID,db: DB):
    return review.history(db,document_id.hex)


@router.get("/evidence/{slot}")
def evidence(document_id: UUID,slot: str,db: DB):
    _,_,run,snapshot=review.setup(db,document_id.hex)
    item=review.current(db,document_id.hex,snapshot,run).get(slot)
    if not item:
        conflict("unknown_slot")
    return dict(company=run["company"],sha256=run["sha256"],reporting=run["reporting_evidence"],item=item)


@router.post("/approve")
def approve(document_id: UUID,body: Approval,request: Request,db: DB):
    """Explicitly approve one or several named revisions in one transaction."""
    return review.execute(db,request.app.state.settings,document_id.hex,"approve",body)


@router.post("/reject")
def reject(document_id: UUID,body: Decision,request: Request,db: DB):
    return review.execute(db,request.app.state.settings,document_id.hex,"reject",body)


@router.post("/correct")
def correct(document_id: UUID,body: Correction,request: Request,db: DB):
    """Select an independently reread source cell, then validate. Does not approve."""
    return review.execute(db,request.app.state.settings,document_id.hex,"correct",body)
