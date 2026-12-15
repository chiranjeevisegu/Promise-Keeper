import hashlib
import json
import re

from sqlalchemy import select, update
from sqlalchemy.orm import Session
from sqlalchemy.dialects.sqlite import insert

from .models import AudioTranscript, Promise, SourceRevision, Transcript


def source_items(db, meeting_id, source):
    items = []
    if source == "audio":
        record = db.get(AudioTranscript, meeting_id)
        if record:
            items = [
                {"quote": row["text"], "speaker": record.names.get(row["speaker"], row["speaker"]), "start": row["start"]}
                for row in record.segments if row["text"].strip()
            ]
    else:
        record = db.get(Transcript, meeting_id)
        if record:
            for line in record.text.splitlines():
                speaker, separator, utterance = line.partition(":")
                speaker, content = (speaker.strip(), utterance) if separator and 0 < len(speaker.strip()) <= 40 else (None, line)
                for quote in re.split(r"(?<=[.!?])\s+", content.strip()):
                    if quote:
                        items.append({"quote": quote, "speaker": speaker, "start": None})
    previous = ""
    for item in items:
        item["context"] = previous
        previous = f"{item['speaker'] or 'Unknown speaker'}: {item['quote']}"
    return items


def revision_for(items):
    return hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()


def store_revision(db, meeting_id, source, items):
    revision = revision_for(items)
    db.execute(insert(SourceRevision).values(
        meeting_id=meeting_id, source=source, revision=revision, items=items,
    ).on_conflict_do_nothing())
    return revision


def capture_source(db, meeting_id, source):
    items = source_items(db, meeting_id, source)
    revision = store_revision(db, meeting_id, source, items)
    # Attach legacy approvals only when their evidence matches the saved source.
    for promise in db.scalars(select(Promise).where(
        Promise.meeting_id == meeting_id, Promise.source == source, Promise.source_revision.is_(None),
    )):
        item = items[promise.line] if promise.line < len(items) else None
        if item and (item["quote"], item["speaker"], item["start"]) == (promise.quote, promise.speaker, promise.start):
            promise.source_revision = revision
    db.flush()
    db.execute(update(Promise).where(
        Promise.meeting_id == meeting_id, Promise.source == source,
    ).values(source_changed=Promise.source_revision.is_(None) | (Promise.source_revision != revision)))
    return revision


def initialize_source_history(engine):
    with Session(engine) as db:
        sources = db.execute(select(Promise.meeting_id, Promise.source).where(
            Promise.source_revision.is_(None), Promise.source_changed.is_(False),
        ).distinct()).all()
        for meeting_id, source in sources:
            capture_source(db, meeting_id, source)
        db.commit()
