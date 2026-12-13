"""L-chat-651: "what images do I have" linked a PDF upload as #/library/image/N; the Library sorts a
`MediaUpload` by its file's extension, so the images reader takes only pictures too."""

from __future__ import annotations

from datetime import date, datetime

from tessellate.ai import composer_kinds
from tessellate.core.database import MediaUpload


def _seed(session):
    session.add_all([MediaUpload(filename="a1.png", original_name="garden.png", created_at=datetime(2026, 12, 1, 9)),
                     MediaUpload(filename="b2.pdf", original_name="lease.pdf", created_at=datetime(2026, 12, 2, 9))])
    session.commit()


def test_a_pdf_upload_is_not_an_image(session):
    _seed(session)
    assert [r["title"] for r in composer_kinds.rows_of(session, "image")] == ["garden.png"]


def test_what_images_do_i_have_names_only_the_picture(session):
    _seed(session)
    said = composer_kinds.inventory(session, "what images do I have", date(2026, 12, 13)) or ""
    assert "garden.png" in said and "lease.pdf" not in said, said
