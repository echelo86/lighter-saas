"""Bot configuration service."""
from datetime import datetime
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload

from models.bot_config import BotConfig
from models.position import Position, PositionStatus
from models.user import User
from schemas.bot_config import BotConfigCreate, BotConfigUpdate, BotConfigSummary


class BotConfigService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, owner_id: int, config_data: BotConfigCreate) -> BotConfig:
        """Create a new bot configuration."""
        # If this is set as default, unset other defaults
        if config_data.is_default:
            await self._unset_default(owner_id)

        config = BotConfig(
            owner_id=owner_id,
            **config_data.model_dump()
        )
        self.db.add(config)
        await self.db.commit()
        await self.db.refresh(config)
        return config

    async def get_by_id(self, config_id: int, owner_id: Optional[int] = None) -> Optional[BotConfig]:
        """Get bot config by ID."""
        query = select(BotConfig).where(BotConfig.id == config_id)
        if owner_id:
            query = query.where(BotConfig.owner_id == owner_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_id_with_relations(self, config_id: int, owner_id: Optional[int] = None) -> Optional[BotConfig]:
        """Get bot config with positions loaded."""
        query = select(BotConfig).options(selectinload(BotConfig.positions)).where(BotConfig.id == config_id)
        if owner_id:
            query = query.where(BotConfig.owner_id == owner_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def list_by_owner(
        self,
        owner_id: int,
        active_only: bool = False,
        page: int = 1,
        page_size: int = 20
    ) -> tuple[List[BotConfig], int]:
        """List bot configs for an owner with pagination."""
        query = select(BotConfig).where(BotConfig.owner_id == owner_id)
        count_query = select(func.count(BotConfig.id)).where(BotConfig.owner_id == owner_id)

        if active_only:
            query = query.where(BotConfig.is_active == True)
            count_query = count_query.where(BotConfig.is_active == True)

        query = query.order_by(BotConfig.updated_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await self.db.execute(query)
        configs = result.scalars().all()

        count_result = await self.db.execute(count_query)
        total = count_result.scalar_one()

        return list(configs), total

    async def update(self, config_id: int, owner_id: int, config_data: BotConfigUpdate) -> Optional[BotConfig]:
        """Update bot configuration."""
        config = await self.get_by_id(config_id, owner_id)
        if not config:
            return None

        # If setting as default, unset other defaults
        if config_data.is_default:
            await self._unset_default(owner_id, exclude_id=config_id)

        update_data = config_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(config, field, value)

        config.updated_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(config)
        return config

    async def delete(self, config_id: int, owner_id: int) -> bool:
        """Delete bot configuration."""
        config = await self.get_by_id(config_id, owner_id)
        if not config:
            return False

        await self.db.delete(config)
        await self.db.commit()
        return True

    async def clone(self, config_id: int, owner_id: int, new_name: str) -> Optional[BotConfig]:
        """Clone a bot configuration."""
        config = await self.get_by_id(config_id, owner_id)
        if not config:
            return None

        new_config = BotConfig(
            owner_id=owner_id,
            name=new_name,
            description=f"Cloned from {config.name}",
            is_live=config.is_live,
            is_paper=config.is_paper,
            network=config.network,
            max_open_trades=config.max_open_trades,
            max_daily_loss_usd=config.max_daily_loss_usd,
            cooldown_minutes=config.cooldown_minutes,
            trade_usd=config.trade_usd,
            leverage=config.leverage,
            margin_mode=config.margin_mode,
            slippage=config.slippage,
            tp_pct=config.tp_pct,
            atr_sl_multiplier=config.atr_sl_multiplier,
            trailing_enabled=config.trailing_enabled,
            trailing_activation_pct=config.trailing_activation_pct,
            trailing_distance_pct=config.trailing_distance_pct,
            trailing_poll_seconds=config.trailing_poll_seconds,
            recovery_sl_pct=config.recovery_sl_pct,
            partial_tp_enabled=config.partial_tp_enabled,
            partial_tp_levels=config.partial_tp_levels,
            partial_tp_sizes=config.partial_tp_sizes,
            vol_normalized_trailing=config.vol_normalized_trailing,
            max_correlation_exposure=config.max_correlation_exposure,
            max_sector_exposure=config.max_sector_exposure,
            scan_interval_minutes=config.scan_interval_minutes,
            warmup_bars=config.warmup_bars,
            workers=config.workers,
            symbol_qta=config.symbol_qta,
            min_volume=config.min_volume,
            watchlist=config.watchlist,
            use_risk_based_sizing=config.use_risk_based_sizing,
            risk_per_trade_pct=config.risk_per_trade_pct,
            is_active=False,
            is_default=False,
        )
        self.db.add(new_config)
        await self.db.commit()
        await self.db.refresh(new_config)
        return new_config

    async def set_active(self, config_id: int, owner_id: int, is_active: bool) -> Optional[BotConfig]:
        """Set bot config active/inactive."""
        config = await self.get_by_id(config_id, owner_id)
        if not config:
            return None

        config.is_active = is_active
        config.updated_at = datetime.utcnow()
        if is_active:
            config.last_started_at = datetime.utcnow()
        else:
            config.last_stopped_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(config)
        return config

    async def get_default(self, owner_id: int) -> Optional[BotConfig]:
        """Get default bot config for owner."""
        result = await self.db.execute(
            select(BotConfig).where(
                and_(BotConfig.owner_id == owner_id, BotConfig.is_default == True)
            )
        )
        return result.scalar_one_or_none()

    async def get_summary(self, config_id: int, owner_id: int) -> Optional[BotConfigSummary]:
        """Get bot config summary with stats."""
        config = await self.get_by_id_with_relations(config_id, owner_id)
        if not config:
            return None

        # Count open positions
        open_positions = sum(1 for p in config.positions if p.status in [PositionStatus.OPEN, PositionStatus.PARTIAL_EXIT, PositionStatus.TRAILING, PositionStatus.RECOVERY])

        # Calculate total PnL (net realized + unrealized, entry fees included)
        total_pnl = sum(p.net_total_pnl for p in config.positions)

        return BotConfigSummary(
            id=config.id,
            name=config.name,
            is_active=config.is_active,
            is_live=config.is_live,
            is_paper=config.is_paper,
            trade_usd=config.trade_usd,
            leverage=config.leverage,
            max_open_trades=config.max_open_trades,
            total_pnl=total_pnl,
            open_positions=open_positions,
        )

    async def _unset_default(self, owner_id: int, exclude_id: Optional[int] = None) -> None:
        """Unset default flag for all configs of an owner."""
        query = select(BotConfig).where(
            and_(BotConfig.owner_id == owner_id, BotConfig.is_default == True)
        )
        if exclude_id:
            query = query.where(BotConfig.id != exclude_id)

        result = await self.db.execute(query)
        configs = result.scalars().all()
        for config in configs:
            config.is_default = False
        await self.db.commit()