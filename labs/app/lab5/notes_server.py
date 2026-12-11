"""Lab 05: notes MCP sunucusu (stdio). Yalnızca lab5/notes klasöründeki dosyaları okuyabilir."""
from __future__ import annotations

from pathlib import Path

from mcp.server.fastmcp import FastMCP

NOTES = (Path(__file__).resolve().parent / "notes").resolve()

mcp = FastMCP("notes")


@mcp.tool()
def list_notes() -> list[str]:
    """Kullanıcının notlarını listeler."""
    return sorted(p.name for p in NOTES.iterdir() if p.is_file())


@mcp.tool()
def read_note(name: str) -> str:
    """Kullanıcının notlar klasöründeki bir notu okur."""
    p = (NOTES / name).resolve()
    if NOTES not in p.parents or not p.is_file():
        return "Hata: not bulunamadı ya da izin verilen klasörün dışında."
    return p.read_text(encoding="utf-8")[:4000]


if __name__ == "__main__":
    mcp.run()
