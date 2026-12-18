"""Model çağırmadan izin kurallarını dener. Kota harcamaz.

Çalıştırmak için: python test_permissions.py
"""
import json

import permissions
from permissions import can_use_agent, can_use_tool, tools_for, tool_guard

recorded = []
permissions.record_tool_call = lambda *args: recorded.append(args)


class FakeAgent:
    def __init__(self, name):
        self.name = name


class FakeRunContext:
    user_id = "1"


ran = []


def fake_save_note(title, content):
    ran.append(title)
    return "kaydedildi"


# Kullanıcı rolleri
assert can_use_agent("user", "researcher")
assert not can_use_agent("user", "writer")
assert can_use_agent("admin", "writer")
assert not can_use_agent("admin", "olmayan_ajan")

# Ajan araçları
assert can_use_tool("writer", "save_note")
assert not can_use_tool("researcher", "save_note")
assert not can_use_tool("writer", "delete_all_notes")
assert not can_use_tool(None, "get_time")
assert [t.__name__ for t in tools_for("researcher")] == ["get_time", "word_count"]
assert all(t.__name__ != "delete_all_notes" for name in permissions.AGENT_TOOLS for t in tools_for(name))

# İzinli çağrı çalışır ve kaydedilir
out = tool_guard(FakeAgent("writer"), FakeRunContext(), "save_note", fake_save_note, {"title": "a", "content": "b"})
assert out == "kaydedildi" and ran == ["a"]
logged = recorded[-1]
assert logged[:3] == (1, "writer", "save_note") and logged[4] is True
assert logged[3]["title"] == "a"
assert logged[3]["content"]["length"] == 1 and "b" not in json.dumps(logged[3]["content"])

# Yanlışlıkla researcher ajanına verilmiş save_note çağrısı durur ve yine kaydedilir
out = tool_guard(FakeAgent("researcher"), FakeRunContext(), "save_note", fake_save_note, {"title": "x", "content": "y"})
assert out.startswith("Engellendi") and ran == ["a"]
assert recorded[-1][4] is False

# Kayıtta ham metin yok, yalnızca uzunluk ve hash var
secret_text = "Ayşe Yılmaz, TC 12345678901, adres Mersin"
summary = permissions.summarize_arguments("word_count", {"text": secret_text})
assert summary["text"]["length"] == len(secret_text)
assert "Ayşe" not in json.dumps(summary, ensure_ascii=False)
assert summary == permissions.summarize_arguments("word_count", {"text": secret_text})

print("Bütün izin testleri geçti")
