import json
import logging

import redis

from api.configuracoes import REDIS_URL

logger = logging.getLogger(__name__)

CANAL_REDIS = "quadro:{}"

EVENTOS_VALIDOS = frozenset({"presenca", "atividade", "tarefa_alterada", "sincronia"})


class QuadroTempoReal:
    def __init__(self, cliente_redis=None):
        self._cliente_redis = cliente_redis

        self._conns: dict[str, dict[int, dict]] = {}
        self._proximo_conn_id = 0
        self._assinatura_iniciada = False

    def registrar(self, projeto_id: str, conn, usuario: dict) -> int:
        projeto_id = str(projeto_id)
        conns_projeto = self._conns.setdefault(projeto_id, {})
        conn_id = self._proximo_conn_id
        self._proximo_conn_id += 1
        conns_projeto[conn_id] = {
            "conn": conn,
            "usuario": {
                "usuario_id": str(usuario["usuario_id"]),
                "nome": usuario.get("nome", ""),
                "foto_perfil_url": usuario.get("foto_perfil_url"),
            },
        }
        self._emitir_presenca(projeto_id)
        return conn_id

    def remover(self, projeto_id: str, conn_id: int) -> None:
        projeto_id = str(projeto_id)
        conns_projeto = self._conns.get(projeto_id)
        if conns_projeto is not None:
            conns_projeto.pop(conn_id, None)
            if not conns_projeto:
                self._conns.pop(projeto_id, None)
            else:
                self._emitir_presenca(projeto_id)

    def _enviar_para_conns(self, projeto_id: str, evento: dict) -> None:
        projeto_id = str(projeto_id)
        conns_projeto = self._conns.get(projeto_id)
        if not conns_projeto:
            return
        payload = json.dumps(evento, ensure_ascii=False)
        mortas = []
        for conn_id, info in list(conns_projeto.items()):
            try:
                info["conn"].send(payload)
            except Exception:
                mortas.append(conn_id)
        for conn_id in mortas:
            conns_projeto.pop(conn_id, None)

    def publicar(self, projeto_id: str, evento: dict) -> None:
        if REDIS_URL == "memory://":
            self._enviar_para_conns(projeto_id, evento)
            return
        try:
            cliente = self._cliente_redis or self._cliente_redis_real()
            if cliente is not None:
                cliente.publish(CANAL_REDIS.format(projeto_id), json.dumps(evento, ensure_ascii=False))
        except Exception:
            logger.exception("Falha ao publicar evento WS (Redis) — fire-and-forget, ignorado")

    def _cliente_redis_real(self):
        if REDIS_URL == "memory://":
            return None
        if self._cliente_redis is None:
            self._cliente_redis = redis.Redis.from_url(REDIS_URL, decode_responses=True)
        return self._cliente_redis

    def garantir_assinatura(self) -> None:
        if REDIS_URL == "memory://":
            return
        if self._assinatura_iniciada:
            return
        self._assinatura_iniciada = True
        try:
            import threading

            cliente = self._cliente_redis_real()
            if cliente is None:
                return
            pubsub = cliente.pubsub()
            pubsub.psubscribe(CANAL_REDIS.format("*"))

            def _loop():
                try:
                    for mensagem in pubsub.listen():
                        if mensagem.get("type") != "psubscribe":
                            self._despachar_mensagem_redis(mensagem)
                except Exception:
                    logger.exception("Subscriber Redis encerrou inesperadamente")

            thread = threading.Thread(target=_loop, name="quadro-subscriber", daemon=True)
            thread.start()
        except Exception:
            self._assinatura_iniciada = False
            logger.exception("Falha ao iniciar subscriber Redis do quadro")

    def _despachar_mensagem_redis(self, mensagem: dict) -> None:
        try:
            canal = mensagem.get("channel", "")
            dados = mensagem.get("data")
            if isinstance(dados, bytes):
                dados = dados.decode("utf-8")
            evento = json.loads(dados)

            projeto_id = str(canal).split(":", 1)[-1] if ":" in str(canal) else ""
            if projeto_id and evento.get("tipo") in EVENTOS_VALIDOS:
                self._enviar_para_conns(projeto_id, evento)
        except Exception:
            logger.exception("Mensagem malformada no canal Redis do quadro — ignorada")

    def _emitir_presenca(self, projeto_id: str) -> None:
        conns_projeto = self._conns.get(projeto_id)
        if not conns_projeto:
            return
        usuarios = []
        vistos: set[str] = set()
        for info in conns_projeto.values():
            usuario_id = info["usuario"]["usuario_id"]
            if usuario_id in vistos:
                continue
            vistos.add(usuario_id)
            usuarios.append(info["usuario"])
        evento = {"tipo": "presenca", "usuarios": usuarios}
        self._enviar_para_conns(projeto_id, evento)


_hub = QuadroTempoReal()


def hub() -> QuadroTempoReal:
    return _hub
