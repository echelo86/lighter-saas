"""WebSocket manager for real-time updates."""
import asyncio
import json
import logging
from typing import Dict, List, Set, Optional, Any
from datetime import datetime
from fastapi import WebSocket, WebSocketDisconnect
from jose import jwt, JWTError

from core.config import settings
from schemas.websocket import WSMessage, WSMessageType, create_ws_message, WSChannels

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self):
        # user_id -> set of websockets
        self.user_connections: Dict[int, Set[WebSocket]] = {}
        # websocket -> user_id
        self.connection_user: Dict[WebSocket, int] = {}
        # websocket -> subscribed channels
        self.connection_channels: Dict[WebSocket, Set[str]] = {}

    async def connect(self, websocket: WebSocket, user_id: int) -> None:
        """Register a new connection."""
        await websocket.accept()

        if user_id not in self.user_connections:
            self.user_connections[user_id] = set()
        self.user_connections[user_id].add(websocket)
        self.connection_user[websocket] = user_id
        self.connection_channels[websocket] = {WSChannels.NOTIFICATIONS}

        # Send connected message
        await self.send_personal_message(
            create_ws_message(WSMessageType.CONNECTED, {"user_id": user_id}),
            websocket
        )

    def disconnect(self, websocket: WebSocket) -> None:
        """Unregister a connection."""
        user_id = self.connection_user.pop(websocket, None)
        if user_id and user_id in self.user_connections:
            self.user_connections[user_id].discard(websocket)
            if not self.user_connections[user_id]:
                del self.user_connections[user_id]

        self.connection_channels.pop(websocket, None)

    async def send_personal_message(self, message: WSMessage, websocket: WebSocket) -> bool:
        """Send message to a specific websocket."""
        try:
            await websocket.send_text(message.model_dump_json())
            return True
        except Exception as e:
            logger.error(f"Error sending personal message: {e}")
            return False

    async def send_to_user(self, user_id: int, message: WSMessage) -> int:
        """Send message to all connections of a user."""
        if user_id not in self.user_connections:
            return 0

        sent = 0
        dead_connections = []

        for websocket in self.user_connections[user_id]:
            if await self.send_personal_message(message, websocket):
                sent += 1
            else:
                dead_connections.append(websocket)

        # Clean up dead connections
        for ws in dead_connections:
            self.disconnect(ws)

        return sent

    async def broadcast(self, message: WSMessage, channel: Optional[str] = None) -> int:
        """Broadcast message to all connections, optionally filtered by channel."""
        sent = 0
        dead_connections = []

        for user_id, connections in self.user_connections.items():
            for websocket in connections:
                # Check channel subscription
                if channel and channel not in self.connection_channels.get(websocket, set()):
                    continue

                if await self.send_personal_message(message, websocket):
                    sent += 1
                else:
                    dead_connections.append(websocket)

        for ws in dead_connections:
            self.disconnect(ws)

        return sent

    async def subscribe(self, websocket: WebSocket, channels: List[str]) -> None:
        """Subscribe connection to channels."""
        if websocket in self.connection_channels:
            self.connection_channels[websocket].update(channels)

    async def unsubscribe(self, websocket: WebSocket, channels: List[str]) -> None:
        """Unsubscribe connection from channels."""
        if websocket in self.connection_channels:
            self.connection_channels[websocket].difference_update(channels)

    def get_user_connections(self, user_id: int) -> List[WebSocket]:
        """Get all connections for a user."""
        return list(self.user_connections.get(user_id, set()))

    def get_connection_count(self) -> int:
        """Get total connection count."""
        return sum(len(conns) for conns in self.user_connections.values())

    def get_user_count(self) -> int:
        """Get connected user count."""
        return len(self.user_connections)


class WebSocketManager:
    def __init__(self):
        self.manager = ConnectionManager()
        self._auth_cache: Dict[str, int] = {}  # token -> user_id

    async def authenticate_websocket(self, websocket: WebSocket, token: str) -> Optional[int]:
        """Authenticate websocket connection."""
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
            user_id = int(payload.get("sub", 0))
            if user_id:
                self._auth_cache[token] = user_id
                return user_id
        except JWTError:
            pass
        return None

    async def handle_connection(self, websocket: WebSocket, token: str) -> None:
        """Handle new websocket connection."""
        user_id = await self.authenticate_websocket(websocket, token)
        if not user_id:
            await websocket.close(code=4001, reason="Authentication failed")
            return

        await self.manager.connect(websocket, user_id)

        try:
            while True:
                data = await websocket.receive_text()
                await self.handle_message(websocket, user_id, data)
        except WebSocketDisconnect:
            pass
        except Exception as e:
            logger.error(f"WebSocket error: {e}")
        finally:
            self.manager.disconnect(websocket)

    async def handle_message(self, websocket: WebSocket, user_id: int, data: str) -> None:
        """Handle incoming websocket message."""
        try:
            message = json.loads(data)
            msg_type = message.get("type")
            payload = message.get("payload", {})

            if msg_type == "ping":
                await self.manager.send_personal_message(
                    create_ws_message(WSMessageType.PONG, {"timestamp": datetime.utcnow().timestamp()}),
                    websocket
                )
            elif msg_type == "subscribe":
                channels = payload.get("channels", [])
                await self.manager.subscribe(websocket, channels)
                await self.manager.send_personal_message(
                    create_ws_message(WSMessageType.AUTH_SUCCESS, {"subscribed": list(self.manager.connection_channels.get(websocket, []))}),
                    websocket
                )
            elif msg_type == "unsubscribe":
                channels = payload.get("channels", [])
                await self.manager.unsubscribe(websocket, channels)
            else:
                logger.warning(f"Unknown message type: {msg_type}")

        except json.JSONDecodeError:
            await self.manager.send_personal_message(
                create_ws_message(WSMessageType.ERROR, {"message": "Invalid JSON"}),
                websocket
            )
        except Exception as e:
            logger.error(f"Error handling message: {e}")

    # Convenience methods for sending updates

    async def send_position_update(self, user_id: int, position_data: dict) -> int:
        """Send position update to user."""
        message = create_ws_message(WSMessageType.POSITION_UPDATED, position_data)
        return await self.manager.send_to_user(user_id, message)

    async def send_position_opened(self, user_id: int, position_data: dict) -> int:
        """Send position opened notification."""
        message = create_ws_message(WSMessageType.POSITION_OPENED, position_data)
        return await self.manager.send_to_user(user_id, message)

    async def send_position_closed(self, user_id: int, position_data: dict) -> int:
        """Send position closed notification."""
        message = create_ws_message(WSMessageType.POSITION_CLOSED, position_data)
        return await self.manager.send_to_user(user_id, message)

    async def send_trade_update(self, user_id: int, trade_data: dict) -> int:
        """Send trade update."""
        message = create_ws_message(WSMessageType.TRADE_FILLED, trade_data)
        return await self.manager.send_to_user(user_id, message)

    async def send_bot_status(self, user_id: int, bot_config_id: int, status: str, data: dict = None) -> int:
        """Send bot status update."""
        payload = {"bot_config_id": bot_config_id, "status": status}
        if data:
            payload.update(data)

        if status == "started":
            msg_type = WSMessageType.BOT_CONFIG_STARTED
        elif status == "stopped":
            msg_type = WSMessageType.BOT_CONFIG_STOPPED
        else:
            msg_type = WSMessageType.BOT_CONFIG_UPDATED

        message = create_ws_message(msg_type, payload)
        return await self.manager.send_to_user(user_id, message)

    async def send_backtest_progress(self, user_id: int, backtest_id: int, progress: float, current_bar: int, total_bars: int) -> int:
        """Send backtest progress update."""
        message = create_ws_message(
            WSMessageType.BACKTEST_PROGRESS,
            {
                "backtest_id": backtest_id,
                "progress": progress,
                "current_bar": current_bar,
                "total_bars": total_bars,
            }
        )
        return await self.manager.send_to_user(user_id, message)

    async def send_backtest_completed(self, user_id: int, backtest_data: dict) -> int:
        """Send backtest completed notification."""
        message = create_ws_message(WSMessageType.BACKTEST_COMPLETED, backtest_data)
        return await self.manager.send_to_user(user_id, message)

    async def send_notification(self, user_id: int, title: str, message: str, level: str = "info") -> int:
        """Send notification to user."""
        ws_message = create_ws_message(
            WSMessageType.NOTIFICATION,
            {
                "title": title,
                "message": message,
                "level": level,
                "timestamp": datetime.utcnow().isoformat(),
            }
        )
        return await self.manager.send_to_user(user_id, ws_message)

    async def send_alert(self, user_id: int, alert_type: str, data: dict) -> int:
        """Send alert to user."""
        message = create_ws_message(
            WSMessageType.ALERT,
            {
                "alert_type": alert_type,
                "data": data,
                "timestamp": datetime.utcnow().isoformat(),
            }
        )
        return await self.manager.send_to_user(user_id, message)

    async def broadcast_market_update(self, symbol: str, data: dict) -> int:
        """Broadcast market data update to all subscribed users."""
        message = create_ws_message(WSMessageType.TICKER_UPDATE, {"symbol": symbol, **data})
        return await self.manager.broadcast(message, WSChannels.MARKET_DATA)

    def get_stats(self) -> dict:
        """Get connection stats."""
        return {
            "total_connections": self.manager.get_connection_count(),
            "connected_users": self.manager.get_user_count(),
        }


# Global instance
ws_manager = WebSocketManager()