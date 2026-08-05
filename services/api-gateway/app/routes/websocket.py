"""WebSocket route for real-time orchestration status streaming."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Any

router = APIRouter()

# In-memory connection registry; production would use Redis pub/sub
_connections: dict[str, list[WebSocket]] = {}


@router.websocket("/cases/{case_id}/status")
async def case_status_ws(websocket: WebSocket, case_id: str) -> None:
    """Stream real-time orchestration status updates for a case.

    Clients connect to receive JSON messages like:
    {"event": "AGENT_STARTED", "agent": "claim_extraction", "timestamp": "..."}

    Args:
        websocket: The WebSocket connection.
        case_id: UUID of the case to subscribe to.
    """
    await websocket.accept()
    _connections.setdefault(case_id, []).append(websocket)
    try:
        while True:
            # Keep-alive: wait for client messages (ping/pong handled by framework)
            await websocket.receive_text()
    except WebSocketDisconnect:
        _connections[case_id].remove(websocket)
        if not _connections[case_id]:
            del _connections[case_id]


async def broadcast_case_event(case_id: str, event: dict[str, Any]) -> None:
    """Broadcast an event to all WebSocket subscribers of a case.

    Args:
        case_id: UUID of the case.
        event: JSON-serializable event dict.
    """
    sockets = list(_connections.get(case_id, []))
    disconnected = []
    for ws in sockets:
        try:
            await ws.send_json(event)
        except Exception:
            disconnected.append(ws)
    for ws in disconnected:
        _connections.get(case_id, []).remove(ws)
