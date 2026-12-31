"""Leva a lista de sessões do Code de uma conta para outra.

Cada sessão é um local_*.json dentro da pasta do login; a conversa em si fica em ~/.claude, que
já é comum a todas. Só pode rodar com o Claude fechado: aberto, ele regrava os arquivos.
"""
import json
import os
import re
import shutil
from pathlib import Path

UUID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\Z")
# Conectores são do login: cada conta fica com os que ela mesma gravou.
OWN_FIELDS = ("remoteMcpServersConfig", "enabledMcpTools", "connectorKeyHolders")


def folder_of(data_folder):
    """Pasta de sessões do login atual, ou None se ninguém entrou ainda."""
    try:
        config = json.loads((data_folder / "config.json").read_text("utf-8"))
    except (OSError, ValueError):
        return None
    login, org = str(config.get("lastKnownAccountUuid")), str(config.get("lastActiveOrgUuid"))
    if not UUID.match(login) or not UUID.match(org):
        return None
    return data_folder / "claude-code-sessions" / login / org


def _read(path):
    try:
        record = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) and record.get("sessionId") == path.stem else None


def _write(path, record, mtime_ns):
    temp = path.with_name(path.name + ".switcher")
    temp.write_text(json.dumps(record, ensure_ascii=False, separators=(",", ":")), "utf-8")
    os.utime(temp, ns=(mtime_ns, mtime_ns))  # a data diz qual versão é a mais nova
    temp.replace(path)


def bring(target, sources, backup):
    """Atualiza target com o que há de mais novo em sources. Devolve quantas sessões mudaram."""
    sources = [s for s in sources if s != target and s.is_dir()]
    if not sources:
        return 0
    target.mkdir(parents=True, exist_ok=True)
    # deleted_<id> é como o Claude marca uma sessão apagada.
    deleted = {p.name[len("deleted_"):] for s in [target, *sources] for p in s.glob("deleted_*")}

    newest = {}
    for source in sources:
        for path in source.glob("local_*.json"):
            stamp = path.stat().st_mtime_ns
            if path.stem[len("local_"):] not in deleted and stamp > newest.get(path.name, (0, None))[0]:
                newest[path.name] = (stamp, path)

    changed = 0

    def keep_copy(path):
        backup.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, backup / path.name)

    for path in list(target.glob("local_*.json")):
        if path.stem[len("local_"):] in deleted:
            keep_copy(path)
            path.unlink()
            changed += 1

    for name, (stamp, path) in newest.items():
        mine = target / name
        if mine.exists() and mine.stat().st_mtime_ns >= stamp:
            continue
        record = _read(path)
        if record is None:
            continue
        if mine.exists():
            keep_copy(mine)
            old = _read(mine) or {}
            record.update({k: old[k] for k in OWN_FIELDS if k in old})
        _write(mine, record, stamp)
        changed += 1

    if changed:
        # Índice de arquivadas: é só uma dica que o Claude refaz, e agora está velha.
        (target / "archived-sessions.idx").unlink(missing_ok=True)
    return changed
