"""The composition root of the MiraBox Stream Dock plugin: wires the adapters into the application.

Stream Dock starts the plugin as:

    docker-plugin.exe -port <port> -pluginUUID <uuid> -registerEvent <event> -info <json>

Test and development switches: DOCKER_PLUGIN_SIMULATOR (invented containers, see adapters/engine/simulator.py) and
PLUGIN_LOG_DIR.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from time import sleep  # a name of this module: tests replace it here, not in the shared time module

from .adapters.engine import transport
from .adapters.engine.client import DockerEngine
from .adapters.engine.simulator import SimulatedEngine
from .adapters.engine.unsupported import NoEngine
from .adapters.streamdock.actions import Services, action_factory
from .adapters.streamdock.runtime import Logger, Plugin, log, setup_logging
from .application.commands import Commands
from .application.monitor import Monitor
from .application.ports import Engine, Log

SIMULATOR_ENV = "DOCKER_PLUGIN_SIMULATOR"


def choose_engine(environ: Mapping[str, str], system: str, logger: Log) -> Engine:
    if script := environ.get(SIMULATOR_ENV):
        logger.info("containers: the simulator (invented)")
        return SimulatedEngine(script)
    if system == "win32":
        return DockerEngine(transport.connect_pipe())
    if system == "darwin":
        return DockerEngine(transport.connect_unix())
    return NoEngine(system, logger)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Docker plugin (Stream Dock starts it)")
    parser.add_argument("-port", type=int, required=True, help="Stream Dock's WebSocket port")
    parser.add_argument("-pluginUUID", required=True, help="the plugin's id for this session")
    parser.add_argument("-registerEvent", required=True, help="the event that registers the plugin")
    parser.add_argument("-info", required=True, help="Stream Dock and device information (JSON)")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None, startup_delay: float = 1.0) -> None:
    setup_logging()
    try:
        args = parse_args(argv)
    except SystemExit:
        # A windowed executable has no console for argparse's message: leave one in logs/plugin.log.
        log.error("started without Stream Dock's arguments; Stream Dock starts this program, it is not run by hand")
        raise
    log.info("plugin start")
    sleep(startup_delay)  # as the SDK does: give Stream Dock a moment before connecting
    engine = choose_engine(os.environ, sys.platform, Logger())
    monitor = Monitor(engine, Logger())
    create = action_factory(Services(monitor, Commands(engine, monitor, Logger())))
    plugin = Plugin(args.port, args.pluginUUID, args.registerEvent, create, on_wake=monitor.read_now)
    monitor.start()
    plugin.start()
    plugin.stopped.wait()
    monitor.stop()
    log.info("plugin stopped")
