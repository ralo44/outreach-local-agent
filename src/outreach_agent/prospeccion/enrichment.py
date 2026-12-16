from html.parser import HTMLParser
import re
from typing import Optional
import httpx
from outreach_agent.db.models import Prospecto

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
IGNORED_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")
BLOCKED_TAGS = {"script", "style", "noscript", "svg", "nav", "footer", "header"}


class _ResumenHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._blocked_depth = 0
        self._in_title = False
        self._current_heading: Optional[str] = None
        self._heading_chunks: list[str] = []
        self._text_chunks: list[str] = []

        self.title: Optional[str] = None
        self.meta_description: Optional[str] = None
        self.headings: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        tag_lower = tag.lower()
        if tag_lower in BLOCKED_TAGS:
            self._blocked_depth += 1
            return

        if tag_lower == "meta" and self.meta_description is None:
            attr_map = {k.lower(): v for k, v in attrs if k and v}
            if attr_map.get("name", "").lower() == "description":
                limpia = " ".join(attr_map["content"].split())
                if limpia:
                    self.meta_description = limpia
            return

        if self._blocked_depth > 0:
            return

        if tag_lower == "title":
            self._in_title = True
        elif tag_lower in {"h1", "h2"} and len(self.headings) < 4:
            self._current_heading = tag_lower
            self._heading_chunks = []

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if tag_lower in BLOCKED_TAGS and self._blocked_depth > 0:
            self._blocked_depth -= 1
            return

        if tag_lower == "title":
            self._in_title = False
        elif tag_lower == self._current_heading:
            encabezado = " ".join(" ".join(self._heading_chunks).split())
            if encabezado and encabezado not in self.headings:
                self.headings.append(encabezado)
            self._current_heading = None
            self._heading_chunks = []

    def handle_data(self, data: str) -> None:
        if self._blocked_depth > 0:
            return

        if self._in_title and self.title is None:
            limpio = " ".join(data.split())
            if limpio:
                self.title = limpio

        if self._current_heading is not None:
            self._heading_chunks.append(data)

        texto = " ".join(data.split())
        if texto:
            self._text_chunks.append(texto)

    def construir_resumen(self, max_chars: int = 700) -> Optional[str]:
        partes: list[str] = []
        if self.title:
            partes.append(f"Título: {self.title}")
        if self.meta_description:
            partes.append(f"Descripción: {self.meta_description}")
        if self.headings:
            partes.append("Secciones: " + " | ".join(self.headings))

        texto_libre = " ".join(" ".join(self._text_chunks).split())
        if texto_libre:
            partes.append(f"Extracto: {texto_libre}")

        if not partes:
            return None

        return " — ".join(partes)[:max_chars].strip()


def _extraer_primer_email_valido(html: str) -> Optional[str]:
    for match in EMAIL_REGEX.findall(html):
        correo = match.lower()
        if correo.endswith(IGNORED_EXTENSIONS):
            continue
        if "example.com" in correo or "sentry" in correo:
            continue
        return correo
    return None


def _extraer_resumen_web(html: str, max_chars: int = 700) -> Optional[str]:
    parser = _ResumenHTMLParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        return None
    return parser.construir_resumen(max_chars=max_chars)


def enriquecer_prospecto(prospecto: Prospecto, timeout: float = 8.0) -> Prospecto:
    if not prospecto.sitio_web:
        return prospecto

    headers = {
        "User-Agent": "OutreachLocalAgentBot/0.1 (+contacto-comercial-b2b)"
    }
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.get(prospecto.sitio_web, headers=headers)
            if resp.status_code == 200 and resp.text:
                if not prospecto.email:
                    correo = _extraer_primer_email_valido(resp.text)
                    if correo:
                        prospecto.email = correo

                resumen = _extraer_resumen_web(resp.text)
                if resumen:
                    setattr(prospecto, "resumen_web", resumen)
    except Exception:
        pass

    return prospecto