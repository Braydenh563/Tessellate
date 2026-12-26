"""Printing from the desktop window with no print window of Windows' own (see `core.print_hook`).

The page puts its sheets up and asks here; the window writes them to the exports folder as a PDF, or sends them to a printer.
Only this computer may ask, and only it hears the names of its printers: a phone's page is a browser page and prints as one.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from tessellate.core.exports_folder import export_target
from tessellate.api.this_computer import is_another_device, runs_on_this_computer
from tessellate.core import diskspace, print_hook

router = APIRouter(tags=["desktop"])


class PaperBody(BaseModel):
    """The sheet as it is seen, in millimetres (the dialog's own sizes stop at 1200)."""

    width: float = Field(ge=10, le=1200)
    height: float = Field(ge=10, le=1200)

    def paper(self) -> print_hook.Paper:
        return print_hook.Paper(self.width, self.height)


class PdfBody(PaperBody):
    filename: str = Field(min_length=1, max_length=120)


class PrintBody(PaperBody):
    printer: str = Field(min_length=1, max_length=260)
    copies: int = Field(1, ge=1, le=99)
    sides: Literal["one", "long", "short"] = "one"
    colour: bool = True


@router.get("/desktop/print")
def desktop_print_state(request: Request) -> dict:
    """Whether this window prints by itself, and the printers it can send to."""
    if is_another_device(request):
        return {"available": False, "printers": [], "default": ""}
    return print_hook.state()


@router.post("/desktop/print/pdf", dependencies=[Depends(runs_on_this_computer)])
def desktop_print_pdf(body: PdfBody) -> dict:
    """The page as it stands, saved as a PDF in the exports folder, where every other export goes."""
    target = export_target(body.filename)
    try:
        with diskspace.partial_write(target):
            print_hook.pdf(target, body.paper())
    except print_hook.PrintFailed as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"path": str(target), "filename": target.name, "bytes": target.stat().st_size}


@router.post("/desktop/print", dependencies=[Depends(runs_on_this_computer)])
def desktop_print_send(body: PrintBody) -> dict:
    """The page as it stands, sent to one of this computer's printers."""
    if body.printer not in print_hook.state()["printers"]:
        raise HTTPException(status_code=409, detail="That printer is no longer there. Choose another.")
    try:
        print_hook.send(print_hook.Job(body.printer, body.copies, body.sides, body.colour), body.paper())
    except print_hook.PrintFailed as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"sent": body.printer}
