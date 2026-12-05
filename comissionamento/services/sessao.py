"""Trava de edição + presença de usuários via arquivos JSON na pasta compartilhada (OneDrive).

Arquivos em <pasta>/.sessao/:
  edicao.json               trava de edição (quem está editando) + heartbeat
  edicao-<PC>.json          cópias de conflito que o OneDrive pode criar (também são lidas)
  online/<sessao_id>.json   presença de cada programa aberto (heartbeat)
  publicacao.json           última publicação do banco (quem e quando + hash do arquivo)
  pedidos/pedido-<id>.json  pedido de quem está em leitura para assumir a edição
  pedidos/resposta-<id>.json resposta de quem edita (aceito/recusado)
  reserva.json              edição reservada para quem teve o pedido aceito (passagem segura)

Regras:
  - heartbeat a cada 15 s (feito pelo controlador da interface);
  - trava sem heartbeat há mais de 2 min = expirada (pode ser assumida por outro);
  - ao assumir: grava, espera 3 s e relê para confirmar (minimiza corrida de sincronização);
  - empate entre travas válidas (conflito do OneDrive): vence a de início mais antigo,
    critério determinístico — todas as máquinas chegam à mesma conclusão.

Passagem da edição a pedido (sem risco de conflito no OneDrive):
  1. quem está em leitura grava um pedido; quem edita tem 15 s para aceitar (sem resposta =
     recusa automática);
  2. ao aceitar, quem edita PUBLICA o banco, grava o hash do arquivo publicado numa RESERVA para
     o solicitante, libera a trava e responde; passa para somente leitura;
  3. o solicitante só assume quando o banco que o OneDrive entregou na máquina dele tem o MESMO
     hash (ou seja, a sincronização terminou) e após uma folga mínima; aí grava a trava,
     espera 3 s e revalida como sempre. Enquanto a reserva vale, ninguém mais assume.

Python puro (sem Qt): relógio e espera são injetáveis para os testes.
"""
from __future__ import annotations

import getpass
import json
import os
import socket
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

INTERVALO_HEARTBEAT = 15          # segundos
LIMITE_EXPIRACAO = 120            # segundos sem heartbeat → trava expirada
ESPERA_REVALIDACAO = 3            # segundos entre gravar e reler a trava
LIMPAR_PRESENCA_APOS = 600        # arquivos de presença mortos há 10 min são apagados
PRAZO_RESPOSTA = 15               # segundos para quem edita aceitar/recusar um pedido
VALIDADE_PEDIDO = 60              # pedido mais antigo que isso é ignorado (sincronização lenta)
VALIDADE_RESERVA = 180            # reserva da edição para quem teve o pedido aceito
FOLGA_TRANSFERENCIA = 5           # segundos extras após o banco sincronizado, antes de assumir

PASTA = ".sessao"
ARQ_TRAVA = "edicao.json"


def _agora_iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


def _iso_para_ts(iso: str) -> float:
    try:
        return datetime.fromisoformat(iso).timestamp()
    except (TypeError, ValueError):
        return 0.0


def nome_maquina() -> str:
    return os.environ.get("COMPUTERNAME") or socket.gethostname() or "desconhecida"


def usuario_windows() -> str:
    try:
        return getpass.getuser()
    except Exception:
        return ""


@dataclass
class InfoSessao:
    sessao_id: str
    usuario: str
    maquina: str
    usuario_windows: str = ""
    inicio: str = ""
    heartbeat: str = ""
    seq: int = 0
    versao: str = ""
    editando: bool = False
    arquivo: str = field(default="", compare=False)

    @property
    def inicio_ts(self) -> float:
        return _iso_para_ts(self.inicio)

    @property
    def heartbeat_ts(self) -> float:
        return _iso_para_ts(self.heartbeat)

    def descricao(self) -> str:
        return f"{self.usuario} ({self.maquina})"

    @classmethod
    def de_dict(cls, d: dict, arquivo: str = "") -> "InfoSessao":
        campos = {k: d.get(k) for k in ("sessao_id", "usuario", "maquina", "usuario_windows",
                                         "inicio", "heartbeat", "versao")}
        return cls(**{k: (v or "") for k, v in campos.items()}, seq=int(d.get("seq") or 0),
                   editando=bool(d.get("editando")), arquivo=arquivo)


@dataclass
class Pedido:
    id: str
    de_sessao: str
    de_usuario: str
    de_maquina: str
    para_sessao: str
    criado: str

    @property
    def criado_ts(self) -> float:
        return _iso_para_ts(self.criado)

    @classmethod
    def de_dict(cls, d: dict) -> "Pedido":
        return cls(**{k: str(d.get(k) or "") for k in ("id", "de_sessao", "de_usuario",
                                                       "de_maquina", "para_sessao", "criado")})


@dataclass
class ResultadoTrava:
    ok: bool
    dono: InfoSessao | None = None
    motivo: str = ""


def escrever_json_atomico(caminho: Path, dados: dict, tentativas: int = 6) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name(f".{caminho.name}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    for i in range(tentativas):
        try:
            os.replace(tmp, caminho)
            return
        except PermissionError:          # OneDrive/antivírus segurando o arquivo
            time.sleep(0.25 * (i + 1))
    try:
        tmp.unlink(missing_ok=True)
    finally:
        raise PermissionError(f"Não foi possível gravar {caminho.name} (arquivo em uso).")


def ler_json(caminho: Path) -> dict | None:
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return {}   # existe mas está ilegível (sincronizando/corrompido)


class GerenciadorSessao:
    def __init__(self, pasta_compartilhada: str | Path, usuario: str, versao: str = "",
                 relogio=time.time, monotonico=time.monotonic, esperar=time.sleep,
                 maquina: str | None = None):
        self.raiz = Path(pasta_compartilhada)
        self.dir = self.raiz / PASTA
        self.usuario = usuario
        self.maquina = maquina or nome_maquina()
        self.versao = versao
        self.relogio, self.monotonico, self.esperar = relogio, monotonico, esperar
        self.sessao_id = f"{uuid.uuid4().hex}"
        self.inicio = _agora_iso(self.relogio())
        self.editando = False
        self._seq = 0
        # (arquivo, id) -> (seq, heartbeat, quando_mudou [monotônico], já_vi_mudar)
        # a chave inclui o arquivo: trava e presença têm sequências próprias
        self._observado: dict[tuple[str, str], tuple[int, str, float, bool]] = {}

    # ------------------------------------------------------------------ util
    @property
    def arq_trava(self) -> Path:
        return self.dir / ARQ_TRAVA

    def _minha_info(self, editando: bool) -> dict:
        self._seq += 1
        return {"sessao_id": self.sessao_id, "usuario": self.usuario, "maquina": self.maquina,
                "usuario_windows": usuario_windows(), "inicio": self.inicio,
                "heartbeat": _agora_iso(self.relogio()), "seq": self._seq,
                "versao": self.versao, "editando": editando}

    def _observar(self, info: InfoSessao) -> None:
        chave = (info.arquivo, info.sessao_id)
        anterior = self._observado.get(chave)
        if anterior is None:
            self._observado[chave] = (info.seq, info.heartbeat, self.monotonico(), False)
        elif anterior[0] != info.seq or anterior[1] != info.heartbeat:
            self._observado[chave] = (info.seq, info.heartbeat, self.monotonico(), True)

    def expirada(self, info: InfoSessao) -> bool:
        """Expira com 2 min sem heartbeat. Usa o relógio do arquivo e também o tempo em que
        ESTA máquina viu o heartbeat mudar (protege contra relógios desacertados)."""
        if info.sessao_id == self.sessao_id:
            return False
        obs = self._observado.get((info.arquivo, info.sessao_id))
        if obs is not None:
            sem_mudar = self.monotonico() - obs[2]
            if obs[3] and sem_mudar < LIMITE_EXPIRACAO:
                return False          # vi o heartbeat mudar há pouco: está viva
            if sem_mudar > LIMITE_EXPIRACAO + 30:
                return True           # observei parada por mais de 2,5 min: está morta
        return self.relogio() - info.heartbeat_ts > LIMITE_EXPIRACAO

    # ------------------------------------------------------------------ trava
    def travas_existentes(self) -> list[InfoSessao]:
        if not self.dir.is_dir():
            return []
        itens = []
        for arq in sorted(self.dir.glob("edicao*.json")):
            dados = ler_json(arq)
            if dados is None:
                continue
            if not dados:   # ilegível: trata como travada por alguém, usando a data do arquivo
                try:
                    mt = arq.stat().st_mtime
                except OSError:
                    continue
                dados = {"sessao_id": f"ilegivel:{arq.name}", "usuario": "(desconhecido)",
                         "maquina": "?", "inicio": _agora_iso(mt), "heartbeat": _agora_iso(mt)}
            info = InfoSessao.de_dict(dados, arq.name)
            if info.sessao_id:
                self._observar(info)
                itens.append(info)
        return itens

    def dono_atual(self) -> InfoSessao | None:
        validas = [i for i in self.travas_existentes() if not self.expirada(i)]
        if not validas:
            r = self.reserva_valida()
            if r and r.get("para_sessao") != self.sessao_id:
                # edição reservada para quem teve o pedido aceito: ninguém mais assume
                return InfoSessao(r["para_sessao"], r.get("para_usuario", "?"),
                                  r.get("para_maquina", "?"), inicio=r.get("criado", ""),
                                  heartbeat=r.get("criado", ""), editando=True,
                                  arquivo="reserva.json")
            return None
        validas.sort(key=lambda i: (i.inicio_ts, i.sessao_id))   # critério determinístico
        return validas[0]

    def tentar_assumir(self) -> ResultadoTrava:
        dono = self.dono_atual()
        if dono and dono.sessao_id != self.sessao_id:
            return ResultadoTrava(False, dono, f"{dono.descricao()} está editando.")
        info = self._minha_info(True)
        if not self.editando:
            self.inicio = info["inicio"] = _agora_iso(self.relogio())
        escrever_json_atomico(self.arq_trava, info)
        self.esperar(ESPERA_REVALIDACAO)
        dono = self.dono_atual()
        if dono and dono.sessao_id == self.sessao_id and self._minha_trava_no_arquivo():
            self.editando = True
            self._limpar_travas_expiradas()
            r = self.reserva_valida()
            if r and r.get("para_sessao") == self.sessao_id:
                self.remover_reserva()
            return ResultadoTrava(True, dono)
        self.editando = False
        return ResultadoTrava(False, dono, "Outro usuário assumiu a edição ao mesmo tempo."
                              + (f" ({dono.descricao()})" if dono else ""))

    def _minha_trava_no_arquivo(self) -> bool:
        return any(i.sessao_id == self.sessao_id for i in self.travas_existentes())

    def heartbeat(self) -> ResultadoTrava:
        """Atualiza a trava (se editando) e a presença. Retorna ok=False se a trava foi perdida."""
        if not self.editando:
            return ResultadoTrava(True)
        if not self.raiz.is_dir() or not self.dir.is_dir():
            # pasta sumiu/desmontou: é problema de CONEXÃO, não perda de trava
            raise OSError(f"Pasta compartilhada inacessível: {self.raiz}")
        minhas = [i for i in self.travas_existentes() if i.sessao_id == self.sessao_id]
        dono = self.dono_atual()
        if not minhas or (dono and dono.sessao_id != self.sessao_id):
            self.editando = False
            return ResultadoTrava(False, dono, "A trava de edição foi assumida por outro usuário"
                                  + (f": {dono.descricao()}." if dono else "."))
        escrever_json_atomico(self.arq_trava, self._minha_info(True))
        return ResultadoTrava(True, dono)

    def liberar(self) -> None:
        if self.dir.is_dir():
            for arq in self.dir.glob("edicao*.json"):
                d = ler_json(arq)
                if d and d.get("sessao_id") == self.sessao_id:
                    try:
                        arq.unlink()
                    except OSError:
                        pass
        self.editando = False

    def _limpar_travas_expiradas(self) -> None:
        for i in self.travas_existentes():
            if i.sessao_id != self.sessao_id and self.expirada(i) and i.arquivo != ARQ_TRAVA:
                try:
                    (self.dir / i.arquivo).unlink()
                except OSError:
                    pass

    # ------------------------------------------------------------------ presença
    def atualizar_presenca(self) -> None:
        escrever_json_atomico(self.dir / "online" / f"{self.sessao_id}.json",
                              self._minha_info(self.editando))

    def remover_presenca(self) -> None:
        try:
            (self.dir / "online" / f"{self.sessao_id}.json").unlink(missing_ok=True)
        except OSError:
            pass

    def online(self) -> list[InfoSessao]:
        pasta = self.dir / "online"
        if not pasta.is_dir():
            return []
        agora = self.relogio()
        ativos = []
        for arq in pasta.glob("*.json"):
            d = ler_json(arq)
            if not d:
                continue
            info = InfoSessao.de_dict(d, arq.name)
            self._observar(info)
            if info.sessao_id == self.sessao_id or not self.expirada(info):
                ativos.append(info)
            elif agora - info.heartbeat_ts > LIMPAR_PRESENCA_APOS:
                try:
                    arq.unlink()
                except OSError:
                    pass
        ativos.sort(key=lambda i: (not i.editando, i.usuario.lower()))
        return ativos

    # ------------------------------------------------------------------ pedidos de edição
    @property
    def dir_pedidos(self) -> Path:
        return self.dir / "pedidos"

    def enviar_pedido(self, dono: InfoSessao) -> Pedido:
        p = Pedido(uuid.uuid4().hex[:12], self.sessao_id, self.usuario, self.maquina,
                   dono.sessao_id, _agora_iso(self.relogio()))
        escrever_json_atomico(self.dir_pedidos / f"pedido-{p.id}.json", asdict(p))
        return p

    def cancelar_pedido(self, pid: str) -> None:
        for nome in (f"pedido-{pid}.json", f"resposta-{pid}.json"):
            try:
                (self.dir_pedidos / nome).unlink(missing_ok=True)
            except OSError:
                pass

    def pedidos_para_mim(self) -> list[Pedido]:
        """Pedidos recentes, endereçados a esta sessão e ainda sem resposta."""
        if not self.editando or not self.dir_pedidos.is_dir():
            return []
        agora = self.relogio()
        res = []
        for arq in self.dir_pedidos.glob("pedido-*.json"):
            d = ler_json(arq)
            if not d:
                continue
            p = Pedido.de_dict(d)
            if p.para_sessao != self.sessao_id:
                continue
            if agora - p.criado_ts > VALIDADE_PEDIDO:
                continue
            if (self.dir_pedidos / f"resposta-{p.id}.json").exists():
                continue
            res.append(p)
        res.sort(key=lambda p: p.criado_ts)
        return res

    def responder(self, p: Pedido, aceito: bool, motivo: str = "", sha256: str = "") -> None:
        escrever_json_atomico(self.dir_pedidos / f"resposta-{p.id}.json",
                              {"id": p.id, "aceito": aceito, "motivo": motivo,
                               "sha256": sha256, "de_usuario": self.usuario,
                               "respondido": _agora_iso(self.relogio())})

    def ler_resposta(self, pid: str) -> dict | None:
        return ler_json(self.dir_pedidos / f"resposta-{pid}.json") or None

    def reservar_para(self, p: Pedido, sha256: str) -> None:
        escrever_json_atomico(self.dir / "reserva.json",
                              {"para_sessao": p.de_sessao, "para_usuario": p.de_usuario,
                               "para_maquina": p.de_maquina, "de_usuario": self.usuario,
                               "pedido": p.id, "sha256": sha256,
                               "criado": _agora_iso(self.relogio())})

    def reserva_valida(self) -> dict | None:
        r = ler_json(self.dir / "reserva.json") if self.dir.is_dir() else None
        if not r:
            return None
        if self.relogio() - _iso_para_ts(r.get("criado", "")) > VALIDADE_RESERVA:
            return None
        return r

    def remover_reserva(self) -> None:
        try:
            (self.dir / "reserva.json").unlink(missing_ok=True)
        except OSError:
            pass

    def limpar_pedidos_antigos(self) -> None:
        if not self.dir_pedidos.is_dir():
            return
        agora = self.relogio()
        for arq in self.dir_pedidos.glob("*.json"):
            try:
                if agora - arq.stat().st_mtime > 600:
                    arq.unlink()
            except OSError:
                pass

    # ------------------------------------------------------------------ publicação
    def registrar_publicacao(self, sha256: str = "") -> None:
        escrever_json_atomico(self.dir / "publicacao.json",
                              {"sessao_id": self.sessao_id, "usuario": self.usuario,
                               "maquina": self.maquina, "horario": _agora_iso(self.relogio()),
                               "marca": uuid.uuid4().hex, "sha256": sha256})

    def ler_publicacao(self) -> dict | None:
        return ler_json(self.dir / "publicacao.json") or None


def formatar_horario_local(iso: str) -> str:
    ts = _iso_para_ts(iso)
    return datetime.fromtimestamp(ts).strftime("%d/%m %H:%M") if ts else "—"
