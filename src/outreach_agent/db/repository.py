import sqlite3
from typing import List
from outreach_agent.db.models import Prospecto


class ProspectoRepository:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS prospectos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre_negocio TEXT NOT NULL,
                    ciudad TEXT NOT NULL,
                    categoria TEXT NOT NULL,
                    telefono TEXT,
                    email TEXT,
                    sitio_web TEXT,
                    estado_contacto TEXT NOT NULL DEFAULT 'nuevo',
                    asunto_borrador TEXT,
                    mensaje_borrador TEXT,
                    canal_sugerido TEXT NOT NULL DEFAULT 'email',
                    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    actualizado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(nombre_negocio, ciudad)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS eventos_contacto (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prospecto_id INTEGER NOT NULL,
                    canal TEXT NOT NULL,
                    resultado TEXT NOT NULL,
                    detalle TEXT,
                    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (prospecto_id) REFERENCES prospectos(id)
                )
                """
            )

    def upsert_prospecto(self, p: Prospecto) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO prospectos (
                    nombre_negocio, ciudad, categoria, telefono, email, sitio_web, estado_contacto, canal_sugerido
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(nombre_negocio, ciudad) DO UPDATE SET
                    categoria = excluded.categoria,
                    telefono = COALESCE(excluded.telefono, prospectos.telefono),
                    email = COALESCE(excluded.email, prospectos.email),
                    sitio_web = COALESCE(excluded.sitio_web, prospectos.sitio_web),
                    actualizado_en = CURRENT_TIMESTAMP
                """,
                (
                    p.nombre_negocio,
                    p.ciudad,
                    p.categoria,
                    p.telefono,
                    p.email,
                    p.sitio_web,
                    p.estado_contacto,
                    p.canal_sugerido,
                ),
            )
    @staticmethod
    def _row_to_prospecto(row: sqlite3.Row) -> Prospecto:
        data = dict(row)
        return Prospecto(
            id=data.get("id"),
            nombre_negocio=data["nombre_negocio"],
            ciudad=data["ciudad"],
            categoria=data["categoria"],
            telefono=data.get("telefono"),
            email=data.get("email"),
            sitio_web=data.get("sitio_web"),
            estado_contacto=data.get("estado_contacto", "nuevo"),
            asunto_borrador=data.get("asunto_borrador"),
            mensaje_borrador=data.get("mensaje_borrador"),
            canal_sugerido=data.get("canal_sugerido", "email"),
        )
    def listar_por_estado(self, estado: str, limite: int = 50) -> List[Prospecto]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM prospectos WHERE estado_contacto = ? ORDER BY id ASC LIMIT ?",
                (estado, limite),
            ).fetchall()
        return [self._row_to_prospecto(r) for r in rows]

    def guardar_borrador(
        self, prospecto_id: int, asunto: str, cuerpo: str, canal: str
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE prospectos
                SET asunto_borrador = ?,
                    mensaje_borrador = ?,
                    canal_sugerido = ?,
                    estado_contacto = 'borrador_listo',
                    actualizado_en = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (asunto, cuerpo, canal, prospecto_id),
            )

    def aprobar_borradores(self, limite: int = 20) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE prospectos
                SET estado_contacto = 'aprobado',
                    actualizado_en = CURRENT_TIMESTAMP
                WHERE id IN (
                    SELECT id FROM prospectos
                    WHERE estado_contacto = 'borrador_listo'
                    ORDER BY id ASC
                    LIMIT ?
                )
                """,
                (limite,),
            )
            return cur.rowcount

    def marcar_contactado(self, prospecto_id: int, canal: str, detalle: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE prospectos
                SET estado_contacto = 'contactado',
                    actualizado_en = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (prospecto_id,),
            )
            conn.execute(
                """
                INSERT INTO eventos_contacto (prospecto_id, canal, resultado, detalle)
                VALUES (?, ?, 'enviado', ?)
                """,
                (prospecto_id, canal, detalle),
            )

    def registrar_error(self, prospecto_id: int, canal: str, detalle: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO eventos_contacto (prospecto_id, canal, resultado, detalle)
                VALUES (?, ?, 'error', ?)
                """,
                (prospecto_id, canal, detalle),
            )

    def marcar_opt_out(self, prospecto_id: int) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE prospectos
                SET estado_contacto = 'opt_out',
                    actualizado_en = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (prospecto_id,),
            )

    def contar_enviados_hoy(self) -> int:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS total
                FROM eventos_contacto
                WHERE resultado = 'enviado'
                  AND DATE(creado_en) = DATE('now', 'localtime')
                """
            ).fetchone()
        return int(row["total"]) if row else 0
