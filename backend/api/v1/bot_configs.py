"""Bot configuration API routes."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from db.base import get_db
from services.bot_config import BotConfigService
from services.paper_trader import paper_trader_manager
from services.websocket import ws_manager
from api.deps import get_current_active_user, get_pagination, PaginationParams
from schemas.bot_config import (
    BotConfigCreate,
    BotConfigUpdate,
    BotConfigResponse,
    BotConfigSummary,
    BotConfigCloneRequest,
)
from models.user import User

router = APIRouter(prefix="/bot-configs", tags=["bot-configs"])


@router.get("", response_model=List[BotConfigSummary])
async def list_bot_configs(
    active_only: bool = False,
    pagination: PaginationParams = Depends(get_pagination),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """List bot configurations for current user."""
    bot_service = BotConfigService(db)
    configs, total = await bot_service.list_by_owner(
        current_user.id,
        active_only=active_only,
        page=pagination.page,
        page_size=pagination.page_size
    )

    summaries = []
    for config in configs:
        summary = await bot_service.get_summary(config.id, current_user.id)
        if summary:
            summaries.append(summary)

    return summaries


@router.post("", response_model=BotConfigResponse, status_code=status.HTTP_201_CREATED)
async def create_bot_config(
    config_data: BotConfigCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new bot configuration."""
    bot_service = BotConfigService(db)
    config = await bot_service.create(current_user.id, config_data)
    return config


@router.get("/default", response_model=BotConfigResponse)
async def get_default_bot_config(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get default bot configuration."""
    bot_service = BotConfigService(db)
    config = await bot_service.get_default(current_user.id)
    if not config:
        raise HTTPException(status_code=404, detail="No default configuration found")
    return config


@router.get("/{config_id}", response_model=BotConfigResponse)
async def get_bot_config(
    config_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get bot configuration by ID."""
    bot_service = BotConfigService(db)
    config = await bot_service.get_by_id(config_id, current_user.id)
    if not config:
        raise HTTPException(status_code=404, detail="Bot configuration not found")
    return config


@router.get("/{config_id}/summary", response_model=BotConfigSummary)
async def get_bot_config_summary(
    config_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get bot configuration summary with stats."""
    bot_service = BotConfigService(db)
    summary = await bot_service.get_summary(config_id, current_user.id)
    if not summary:
        raise HTTPException(status_code=404, detail="Bot configuration not found")
    return summary


@router.put("/{config_id}", response_model=BotConfigResponse)
async def update_bot_config(
    config_id: int,
    config_data: BotConfigUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Update bot configuration."""
    bot_service = BotConfigService(db)
    config = await bot_service.update(config_id, current_user.id, config_data)
    if not config:
        raise HTTPException(status_code=404, detail="Bot configuration not found")
    return config


@router.delete("/{config_id}")
async def delete_bot_config(
    config_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete bot configuration."""
    await paper_trader_manager.stop_bot(config_id)
    bot_service = BotConfigService(db)
    success = await bot_service.delete(config_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Bot configuration not found")
    return {"message": "Bot configuration deleted"}


@router.post("/{config_id}/clone", response_model=BotConfigResponse)
async def clone_bot_config(
    config_id: int,
    request: BotConfigCloneRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Clone a bot configuration."""
    bot_service = BotConfigService(db)
    config = await bot_service.clone(config_id, current_user.id, request.name)
    if not config:
        raise HTTPException(status_code=404, detail="Bot configuration not found")
    return config


@router.post("/{config_id}/activate")
async def activate_bot_config(
    config_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Activate a bot configuration and start its paper trading runner."""
    bot_service = BotConfigService(db)
    config = await bot_service.set_active(config_id, current_user.id, True)
    if not config:
        raise HTTPException(status_code=404, detail="Bot configuration not found")
    running = await paper_trader_manager.start_bot(config.id)
    await ws_manager.send_bot_status(current_user.id, config.id, "started")
    return {"message": "Bot configuration activated", "config": config, "running": running}


@router.post("/{config_id}/deactivate")
async def deactivate_bot_config(
    config_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Deactivate a bot configuration and stop its paper trading runner."""
    await paper_trader_manager.stop_bot(config_id)
    bot_service = BotConfigService(db)
    config = await bot_service.set_active(config_id, current_user.id, False)
    if not config:
        raise HTTPException(status_code=404, detail="Bot configuration not found")
    await ws_manager.send_bot_status(current_user.id, config.id, "stopped")
    return {"message": "Bot configuration deactivated", "config": config}