"""Backtest API routes."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from db.base import get_db
from services.backtest import BacktestService
from api.deps import get_current_active_user, get_pagination, PaginationParams
from schemas.backtest import (
    BacktestCreate,
    BacktestResponse,
    BacktestSummary,
    BacktestResults,
    BacktestComparisonRequest,
    BacktestComparisonResponse,
)
from models.backtest import BacktestStatus
from models.user import User

router = APIRouter(prefix="/backtest", tags=["backtest"])


@router.get("", response_model=List[BacktestSummary])
async def list_backtests(
    status: Optional[List[BacktestStatus]] = Query(None),
    symbol: Optional[str] = None,
    pagination: PaginationParams = Depends(get_pagination),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """List backtest runs for current user."""
    backtest_service = BacktestService(db)
    backtests, total = await backtest_service.list_by_owner(
        current_user.id,
        status=status,
        symbol=symbol,
        page=pagination.page,
        page_size=pagination.page_size
    )
    return backtests


@router.get("/data/availability")
async def get_data_availability(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Report which symbols and date ranges have historical candle data."""
    backtest_service = BacktestService(db)
    return backtest_service.get_data_availability()


@router.post("", response_model=BacktestResponse, status_code=status.HTTP_201_CREATED)
async def create_backtest(
    backtest_data: BacktestCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new backtest run."""
    backtest_service = BacktestService(db)
    backtest = await backtest_service.create(current_user.id, backtest_data)
    return backtest


@router.get("/{backtest_id}", response_model=BacktestResponse)
async def get_backtest(
    backtest_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get backtest run by ID."""
    backtest_service = BacktestService(db)
    backtest = await backtest_service.get_by_id(backtest_id, current_user.id)
    if not backtest:
        raise HTTPException(status_code=404, detail="Backtest not found")
    return backtest


@router.get("/{backtest_id}/results", response_model=BacktestResults)
async def get_backtest_results(
    backtest_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get detailed backtest results."""
    backtest_service = BacktestService(db)
    results = await backtest_service.get_results(backtest_id, current_user.id)
    if not results:
        raise HTTPException(status_code=404, detail="Backtest not found")
    return results


@router.post("/{backtest_id}/run")
async def run_backtest(
    backtest_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Start a backtest run (runs in background)."""
    backtest_service = BacktestService(db)
    backtest = await backtest_service.get_by_id(backtest_id, current_user.id)
    if not backtest:
        raise HTTPException(status_code=404, detail="Backtest not found")

    if backtest.status == BacktestStatus.RUNNING:
        raise HTTPException(status_code=400, detail="Backtest already running")

    # Run in background
    background_tasks.add_task(backtest_service.run_backtest, backtest_id, current_user.id)

    return {"message": "Backtest started", "backtest_id": backtest_id}


@router.post("/{backtest_id}/cancel")
async def cancel_backtest(
    backtest_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Cancel a running backtest."""
    backtest_service = BacktestService(db)
    success = await backtest_service.cancel_backtest(backtest_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Backtest not found or not running")
    return {"message": "Backtest cancelled"}


@router.delete("/{backtest_id}")
async def delete_backtest(
    backtest_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete a backtest run."""
    backtest_service = BacktestService(db)
    success = await backtest_service.delete_backtest(backtest_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Backtest not found")
    return {"message": "Backtest deleted"}


@router.post("/compare", response_model=BacktestComparisonResponse)
async def compare_backtests(
    request: BacktestComparisonRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Compare multiple backtest runs."""
    backtest_service = BacktestService(db)
    comparison = await backtest_service.compare_backtests(request.backtest_ids, current_user.id)
    return comparison