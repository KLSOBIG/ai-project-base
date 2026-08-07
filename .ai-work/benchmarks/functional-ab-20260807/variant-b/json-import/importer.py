import json
import tempfile
from pathlib import Path


def import_records(source: Path, destination: Path) -> int:
    records = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("records must be a list")

    unique_records = []
    seen_ids = set()
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("id"), str) or not record["id"]:
            raise ValueError("each record must have a non-empty string id")
        if record["id"] not in seen_ids:
            seen_ids.add(record["id"])
            unique_records.append(record)

    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=destination.parent, delete=False
    ) as temporary_file:
        json.dump(unique_records, temporary_file)
        temporary_path = Path(temporary_file.name)
    temporary_path.replace(destination)
    return len(unique_records)
