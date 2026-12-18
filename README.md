# Lighter Trading SaaS

A complete SaaS-style web application for the Lighter perpetuals trading bot with browser-based GUI, including paper trading, backtesting, live monitoring, and strategy management.

## Features

- **User Authentication & Multi-tenancy** - JWT-based auth with refresh tokens, role-based access control
- **Strategy Configuration UI** - Visual builder for all trading parameters from `.env`
- **Paper Trading Dashboard** - Real-time position monitoring with WebSocket updates
- **Backtesting Engine** - Historical data simulation with detailed analytics and comparison reports
- **Live Trading Controls** - Start/stop bots, view logs, manage configurations
- **Real-time Updates** - WebSocket for live position/PnL updates
- **PostgreSQL + Redis** - Production-ready data layer with caching and background tasks

## Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Frontend      │────▶│    Backend      │────▶│   PostgreSQL    │
│   (React + TS)  │     │   (FastAPI)     │     │   (Primary DB)  │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                               │      │
                               ▼      ▼
                        ┌─────────────────┐     ┌─────────────────┐
                        │     Redis       │     │   Lighter API   │
                        │ (Cache + Queue) │     │  (Perp DEX)     │
                        └─────────────────┘     └─────────────────┘
```

## Tech Stack

### Backend
- **FastAPI** - Modern, fast web framework
- **SQLAlchemy 2.0** - Async ORM with Pydantic v2 integration
- **Pydantic v2** - Data validation and settings management
- **APScheduler** - Background task scheduling
- **Celery + Redis** - Distributed task queue
- **WebSockets** - Real-time communication
- **Alembic** - Database migrations

### Frontend
- **React 18 + TypeScript** - Type-safe component development
- **Vite** - Fast build tool and dev server
- **Tailwind CSS** - Utility-first styling
- **React Query** - Server state management
- **React Hook Form + Zod** - Form handling and validation
- **Recharts** - Data visualization
- **Lucide React** - Beautiful icons

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Node.js 20+ (for local frontend development)
- Python 3.12+ (for local backend development)

### Development with Docker Compose

```bash
# Clone and navigate
cd lighter_saas

# Copy environment file
cp .env.example .env.development

# Start all services
docker-compose -f docker-compose.yml --profile dev up -d

# Access:
# Frontend: http://localhost:5173
# Backend API: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

### Local Development (without Docker)

#### Backend
```bash
cd backend

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set up environment
cp ../.env.example .env
# Edit .env with your settings

# Run migrations
alembic upgrade head

# Start server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

#### Frontend
```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

### Production Deployment

```bash
# Configure production environment
cp .env.example .env
# Edit .env with production values (SECRET_KEY, DATABASE_URL, etc.)

# Start production stack
docker-compose -f docker-compose.yml --profile prod up -d

# With worker services
docker-compose -f docker-compose.yml --profile prod --profile worker up -d
```

## Project Structure

```
lighter_saas/
├── backend/                    # FastAPI backend
│   ├── api/                   # API routes
│   │   └── v1/               # API version 1
│   ├── core/                 # Core configuration
│   ├── db/                   # Database setup
│   ├── models/               # SQLAlchemy models
│   ├── schemas/              # Pydantic schemas
│   ├── services/             # Business logic
│   ├── main.py              # Application entry
│   ├── requirements.txt      # Python dependencies
│   └── Dockerfile           # Backend container
├── frontend/                  # React frontend
│   ├── src/
│   │   ├── components/      # Reusable UI components
│   │   ├── context/         # React contexts
│   │   ├── pages/           # Page components
│   │   ├── services/        # API services
│   │   ├── types/           # TypeScript types
│   │   └── utils/           # Utility functions
│   ├── package.json         # Node dependencies
│   ├── Dockerfile.dev       # Dev container
│   └── Dockerfile.prod      # Production container
├── docker/
│   └── nginx/              # Nginx configurations
├── data/                   # Historical candle data
├── docker-compose.yml      # Service orchestration
├── .env.example           # Environment template
└── README.md
```

## API Endpoints

### Authentication
- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - Login
- `POST /api/v1/auth/refresh` - Refresh access token
- `POST /api/v1/auth/logout` - Logout
- `GET /api/v1/auth/me` - Get current user

### Bot Configurations
- `GET /api/v1/bot-configs` - List bot configs
- `POST /api/v1/bot-configs` - Create bot config
- `GET /api/v1/bot-configs/{id}` - Get bot config
- `PUT /api/v1/bot-configs/{id}` - Update bot config
- `DELETE /api/v1/bot-configs/{id}` - Delete bot config
- `POST /api/v1/bot-configs/{id}/start` - Start bot
- `POST /api/v1/bot-configs/{id}/stop` - Stop bot

### Positions
- `GET /api/v1/positions` - List positions
- `GET /api/v1/positions/{id}` - Get position details
- `POST /api/v1/positions/{id}/close` - Close position

### Trades
- `GET /api/v1/trades` - List trades with filters

### Backtests
- `GET /api/v1/backtests` - List backtests
- `POST /api/v1/backtests` - Create backtest
- `GET /api/v1/backtests/{id}` - Get backtest results
- `POST /api/v1/backtests/{id}/run` - Run backtest
- `POST /api/v1/backtests/{id}/cancel` - Cancel running backtest
- `POST /api/v1/backtests/compare` - Compare multiple backtests
- `GET /api/v1/backtests/{id}/trades` - Get backtest trades

### Market Data
- `GET /api/v1/market-data/symbols` - List available symbols
- `GET /api/v1/market-data/candles` - Get historical candles
- `GET /api/v1/market-data/ticker` - Get current ticker

### WebSocket
- `WS /api/v1/ws` - Real-time updates (positions, trades, bot status)

## Strategy Parameters

The strategy uses fixed entry signals (cannot be changed via UI):

| Parameter | Description | Default |
|-----------|-------------|---------|
| EMA Fast/Slow | 9/21 Crossover | 9/21 |
| MACD | 12/26/9 | 12/26/9 |
| RSI Length | Momentum threshold | 14 |
| ATR Length | Volatility measurement | 14 |
| HTF Trend | EMA 50/200 on 1h/4h | Fixed |

Configurable position management:

| Parameter | Description | Default |
|-----------|-------------|---------|
| Trade USD | Position size in USD | 150 |
| Leverage | Margin leverage | 5x |
| Max Open Trades | Concurrent positions | 5 |
| Take Profit % | Profit target | 3% |
| ATR SL Multiplier | Stop loss distance | 2.0 |
| Trailing Stop | Enable trailing | Enabled |
| Trailing Activation | Price move to activate | 0.8% |
| Trailing Distance | Trail behind peak | 0.4% |
| Partial TP | Multi-level take profit | Enabled |

## Historical Data

- **Period**: October 22, 2026 - Present
- **Symbols**: 28 major crypto pairs
- **Timeframes**: 1m (raw), 5m/15m/1h/4h/1d (resampled)
- **Trades**: 1,713 historical trades analyzed
- **Location**: `./data/` directory

## Fees (Simulated)

- **Maker Fee**: 0.02% (limit orders)
- **Taker Fee**: 0.05% (market orders)
- **Funding**: Not simulated (placeholder)
- **Slippage**: Not simulated (ideal fills)

## Environment Variables

See `.env.example` for all configuration options. Key variables:

| Variable | Description | Required |
|----------|-------------|----------|
| `SECRET_KEY` | JWT signing key (32+ chars) | Yes |
| `DATABASE_URL` | PostgreSQL connection string | Yes |
| `REDIS_URL` | Redis connection string | Yes |
| `LIGHTER_NETWORK` | mainnet/testnet | Yes |
| `CORS_ORIGINS` | Allowed frontend origins | Yes |

## Development

### Running Tests
```bash
# Backend tests
cd backend
pytest -v

# Frontend tests
cd frontend
npm test
```

### Database Migrations
```bash
# Create migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

### Code Quality
```bash
# Backend
ruff check .
black .

# Frontend
npm run lint
```

## License

MIT License - see LICENSE file for details.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

## Support

For issues and feature requests, please use the GitHub issue tracker.