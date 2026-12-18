from datetime import datetime, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

from db import engine, Note


def get_time() -> str:
    """Şu anki UTC saatini döndürür."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def word_count(text: str) -> int:
    """Verilen metindeki kelime sayısını döndürür.

    Args:
        text: Kelimeleri sayılacak metin.
    """
    return len(text.split())


def save_note(title: str, content: str) -> str:
    """Veritabanına yeni bir not kaydeder.

    Args:
        title: Notun başlığı.
        content: Notun içeriği.
    """
    with Session(engine) as session:
        note = Note(title=title, content=content)
        session.add(note)
        session.commit()
        return f"Not kaydedildi, id {note.id}"


def delete_all_notes() -> str:
    """Bütün notları siler. Bilerek hiçbir ajana verilmedi."""
    with Session(engine) as session:
        result = session.execute(delete(Note))
        session.commit()
        return f"{result.rowcount} not silindi"


# Kod tabanındaki bütün araçlar. Bir aracın burada olması
# herhangi bir ajanın onu kullanabileceği anlamına gelmez.
ALL_TOOLS = {
    "get_time": get_time,
    "word_count": word_count,
    "save_note": save_note,
    "delete_all_notes": delete_all_notes,
}
