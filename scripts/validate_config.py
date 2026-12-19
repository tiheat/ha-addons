"""Valida config.yaml de add-ons e repository.yaml com o schema do Supervisor.

Recusa chave repetida, que o PyYAML e o Supervisor aceitam sem avisar
(fica valendo a ultima). Usa o mesmo codigo que o Supervisor roda ao ler o repositorio
(supervisor.apps.validate.SCHEMA_APP_CONFIG), entao um arquivo recusado aqui
some da loja do Home Assistant. Avisos de obsolescencia do Supervisor saem
como aviso, sem falhar.

Rode por scripts/validate-config.sh, que instala o Supervisor fixado.
Uso: validate_config.py <arquivo>...
"""

import logging
import os
import sys

import voluptuous as vol
import yaml
from voluptuous.humanize import humanize_error

from supervisor.apps.validate import SCHEMA_APP_CONFIG
from supervisor.store.validate import SCHEMA_REPOSITORY_CONFIG

GITHUB = os.environ.get("GITHUB_ACTIONS") == "true"


class UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader que recusa chave repetida (o PyYAML fica com a ultima)."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f"chave repetida: {key!r}", key_node.start_mark
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def report(level: str, path: str, message: str) -> None:
    if GITHUB:
        print(f"::{level} file={path}::{message}")
    else:
        print(f"{level.upper()} {path}: {message}", file=sys.stderr)


class Advisories(logging.Handler):
    """Guarda os avisos que o schema registra no log do Supervisor."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def main(paths: list[str]) -> int:
    advisories = Advisories()
    supervisor_logger = logging.getLogger("supervisor")
    supervisor_logger.addHandler(advisories)
    supervisor_logger.propagate = False

    failed = False
    for path in paths:
        name = os.path.basename(path)
        schema = SCHEMA_REPOSITORY_CONFIG if name.startswith("repository.") else SCHEMA_APP_CONFIG
        try:
            with open(path, encoding="utf-8") as file:
                data = yaml.load(file, Loader=UniqueKeyLoader)  # noqa: S506
            advisories.messages.clear()
            schema(data)
        except yaml.YAMLError as err:
            report("error", path, f"YAML invalido: {err}")
            failed = True
            continue
        except vol.Invalid as err:
            report("error", path, humanize_error(data, err))
            failed = True
            continue
        for message in advisories.messages:
            report("warning", path, message)
        print(f"ok {path}")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
