from abc import ABC, abstractmethod
from dataclasses import dataclass
from outreach_agent.db.models import Prospecto


@dataclass
class ResultadoEnvio:
    ok: bool
    detalle: str


class CanalSender(ABC):
    @abstractmethod
    def enviar(self, prospecto: Prospecto, asunto: str, mensaje: str) -> ResultadoEnvio:
        raise NotImplementedError
