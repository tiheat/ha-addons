"""Ponto de entrada: python -m transcritor (ou /run.sh no add-on)."""

from __future__ import annotations

import argparse
import logging
import signal
import sys

from .app import TranscritorApp
from .config import ConfigError, load_config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="transcritor",
        description="Transcreve falas do Frigate pelo LiteLLM e publica sensores MQTT.",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="caminho do options.json (padrao: TRANSCTITOR_OPTIONS ou /data/options.json)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="nivel de log (padrao INFO)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="faz um ciclo de ingestao e checagem de relatorios e sai",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stdout,
    )
    log = logging.getLogger("transcritor")
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        log.error("configuracao invalida: %s", exc)
        return 2
    log.info(
        "iniciando transcritor: shadow_mode=%s db=%s",
        config.shadow_mode,
        config.db_path,
    )

    app = TranscritorApp(config)
    if args.once:
        try:
            app.run_once()
        except Exception:
            log.exception("falha no ciclo unico")
            return 1
        finally:
            app.close()
        return 0

    def handle_signal(signum: int, _frame: object) -> None:
        log.info("sinal %s recebido; encerrando", signum)
        app.stop()

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    try:
        app.run_forever()
    finally:
        app.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
