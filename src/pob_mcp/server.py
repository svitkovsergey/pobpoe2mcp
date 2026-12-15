"""MCP server (stdio) exposing the PoB tools.

The PoB engine runs in its own child process (see engine_host.py), so nothing
it prints can reach this process's stdout, which carries the MCP protocol.
"""
from __future__ import annotations

import functools
import inspect
import os
import sys
import threading
from importlib.metadata import version
from typing import Any  # noqa: F401 - needed when tool annotations are resolved

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from . import pob_setup
from .engine import PobEngine
from .errors import PobError
from .tools import TOOL_NAMES, PobTools

INSTRUCTIONS = """Headless Path of Building for Path of Exile 2 (PoB-PoE2 engine, real PoB calculations).
One build is held in memory. Typical flow: new_build or load_build -> search_nodes / alloc_nodes ->
search_gems / set_skills -> search_items / equip_item -> set_config -> get_stats / node_power ->
save_build or export_code. Every mutating tool recalculates the build and reports explicit errors
or warnings when PoB did not accept a node, gem or item; alloc_nodes and dealloc_nodes report per-node failures
as ok=false with `errors` and still apply the other nodes. An error from set_character, alloc_nodes, dealloc_nodes, set_skills, equip_item,
set_config or weapon_sets leaves the build as it was. If the engine had to be restarted, the next call says
that the build was lost: load it again. Unknown argument names are rejected. Persist state with save_build(xml_path).
A small in-memory patch fills gaps in PoB's data (engine_info.dataPatch lists the changes).
get_stats shows one stat set of the main skill. For a skill with several parts and a timed window use rotation_dps with a
skill profile ('cyclone' or an inline object); cyclone_dps is rotation_dps for Cyclone with a fixed setup time (setup_s).
compare_variants measures many changes at once without changing the build; optimize_tree improves the passive tree.
weapon_sets manages weapon sets 1-3 and binds socket groups to them.
On the very first start the server downloads Path of Building (about 420 MB); until that is done every tool answers
with an error that states the progress - wait a little and call again.
eval_lua (arbitrary Lua, for debugging) is offered only when the server runs with POB_MCP_EVAL=1."""

# tools that neither change the build nor write files
READ_ONLY = {"engine_info", "search_nodes", "search_gems", "search_items", "get_tree", "get_skills", "list_items",
             "list_config_options", "get_stats", "node_power", "rotation_dps", "cyclone_dps", "compare_variants"}


class Startup:
    """Prepares PoB and warms the engine up in the background.

    The MCP handshake is answered at once, and while PoB is being downloaded the tools report
    the progress instead of blocking until the client gives up.
    """

    def __init__(self, engine: PobEngine) -> None:
        self.engine = engine
        self.progress = "starting"
        self._error: str | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def begin(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._error = None
            self._thread = threading.Thread(target=self._run, name="pob-startup", daemon=True)
            self._thread.start()

    def _run(self) -> None:
        try:
            if self.engine.pob_dir is None:
                self.engine.pob_dir = pob_setup.ensure_pob(self._report)
            self.engine.start()
        except Exception as exc:  # noqa: BLE001 - shown by the next tool call
            self._error = str(exc)
            print(f"pob-mcp: start-up failed: {exc}", file=sys.stderr)

    def _report(self, text: str) -> None:
        self.progress = text
        print(f"pob-mcp: {text}", file=sys.stderr)

    def require_pob(self) -> None:
        """Raise unless PoB is in place; a failed preparation is started again."""
        if self.engine.pob_dir is not None:
            return
        error = self._error
        self.begin()
        if error:
            raise PobError(f"Path of Building could not be prepared: {error}. Trying again in the background.")
        self._thread.join(2)  # an existing installation is found at once
        if self.engine.pob_dir is None:
            raise PobError(f"Path of Building is being prepared (first start only): {self.progress}. Call again in a while.")


def build_server(tools: PobTools, startup: Startup) -> MCPServer:
    class Server(MCPServer):
        async def call_tool(self, name: str, arguments: dict[str, Any], context: Any = None) -> Any:
            # the default argument model ignores unknown names; apply the CLI's aliases and checks instead
            if name in TOOL_NAMES:
                try:
                    arguments = tools.arguments(name, arguments)
                except PobError as exc:
                    raise ToolError(str(exc)) from exc
            return await super().call_tool(name, arguments, context)

    server = Server("pob-poe2", instructions=INSTRUCTIONS, version=version("pobpoe2mcp"))

    def register(name: str) -> None:
        method = getattr(tools, name)

        @functools.wraps(method)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                startup.require_pob()
                return method(*args, **kwargs)
            except (PobError, OSError, UnicodeDecodeError) as exc:
                raise ToolError(str(exc)) from exc

        annotations = ToolAnnotations(read_only_hint=name in READ_ONLY, open_world_hint=name == "eval_lua")
        server.add_tool(wrapper, name=name, description=inspect.getdoc(method), annotations=annotations,
                        structured_output=True)

    for tool_name in TOOL_NAMES:
        if tool_name != "eval_lua" or os.environ.get("POB_MCP_EVAL") == "1":
            register(tool_name)
    return server


def main() -> None:
    tools = PobTools(PobEngine())

    startup = Startup(tools.engine)
    startup.begin()
    try:
        build_server(tools, startup).run("stdio")
    finally:
        tools.engine.close()


if __name__ == "__main__":
    main()
