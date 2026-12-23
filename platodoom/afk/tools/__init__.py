"""Public exports for progressive-disclosure `platodoom.afk.tools`."""

from platodoom.afk.tools.cli import TOOLS_SUBCOMMANDS, run_tools_cli
from platodoom.afk.tools.env_wiring import (
    AFK_TOOLS_HINT_MARKER,
    AFK_TOOLS_PROMPT_HINT,
    append_tool_discovery_hint,
    build_agent_child_env,
    resolve_canonical_factory_bin,
)
from platodoom.afk.tools.mcp_session import (
    allocate_session_socket_path,
    call_mcp_session,
    get_mcp_sessions_status,
    start_mcp_session,
    stop_mcp_session,
    teardown_turn_sessions,
)
from platodoom.afk.tools.redact import (
    assert_clean_output,
    inspect_credential_status,
    redact_argv,
    redact_env_map,
    redact_headers_map,
    redact_mcp_server_config,
    redact_text,
)
from platodoom.afk.tools.turn_state import (
    MAX_STATEFUL_SERVERS_PER_TURN,
    StatefulCapExceededError,
    disable_mcp_in_turn_state,
    enable_mcp_in_turn_state,
    merge_effective_allowed_mcp_servers,
    read_turn_state,
    resolve_turn_state_path,
)

__all__ = [
    "AFK_TOOLS_HINT_MARKER",
    "AFK_TOOLS_PROMPT_HINT",
    "MAX_STATEFUL_SERVERS_PER_TURN",
    "StatefulCapExceededError",
    "TOOLS_SUBCOMMANDS",
    "allocate_session_socket_path",
    "append_tool_discovery_hint",
    "assert_clean_output",
    "build_agent_child_env",
    "call_mcp_session",
    "disable_mcp_in_turn_state",
    "enable_mcp_in_turn_state",
    "get_mcp_sessions_status",
    "inspect_credential_status",
    "merge_effective_allowed_mcp_servers",
    "read_turn_state",
    "redact_argv",
    "redact_env_map",
    "redact_headers_map",
    "redact_mcp_server_config",
    "redact_text",
    "resolve_canonical_factory_bin",
    "resolve_turn_state_path",
    "run_tools_cli",
    "start_mcp_session",
    "stop_mcp_session",
    "teardown_turn_sessions",
]
