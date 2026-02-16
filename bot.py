"""
Polymarket BTC 5分アービトラージBot
BinanceのBTC価格監視とPolymarket CLOB APIを活用した自動取引
"""
import logging
import asyncio
import time
import os
from datetime import datetime
from typing import Optional, Dict, List
from decimal import Decimal

from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON

from config import Config
from market_finder import MarketFinder
from price_feed import PriceFeed


class ArbitrageBot:
    """BTC 5分市場のアービトラージBot"""

    def __init__(self):
        self.config = Config
        self.logger = self._setup_logging()

        # 市場情報
        self.market: Optional[Dict] = None
        self.yes_token_id: Optional[str] = None
        self.no_token_id: Optional[str] = None

        # 価格フィード
        self.price_feed = PriceFeed()
        self.price_feed.add_callback(self._on_price_change)

        # Polymarketクライアント
        self.client: Optional[ClobClient] = None
        self.api_creds: Optional[Dict] = None

        # トレード管理
        self.positions: List[Dict] = []
        self.last_order_time: float = 0

        # 統計
        self.stats = {
            "total_trades": 0,
            "winning_trades": 0,
            "losing_trades": 0,
            "total_pnl": 0.0
        }

    def _setup_logging(self) -> logging.Logger:
        """ログ設定を行う"""
        log_level = getattr(logging, self.config.LOG_LEVEL.upper(), logging.INFO)

        logging.basicConfig(
            level=log_level,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )

        return logging.getLogger(__name__)

    async def initialize(self) -> bool:
        """
        Botを初期化する

        Returns:
            初期化成功時True
        """
        self.logger.info("=" * 60)
        self.logger.info("Polymarket BTC 5-Minute Arbitrage Bot")
        self.logger.info("=" * 60)

        # 設定表示
        self.config.print_config()

        # Polymarketクライアントの初期化
        if not await self._init_polymarket_client():
            self.logger.error("Failed to initialize Polymarket client")
            return False

        # 市場の検索
        if not await self._find_market():
            self.logger.error("Failed to find BTC 5-minute market")
            return False

        self.logger.info("✓ Bot initialized successfully")
        return True

    async def _init_polymarket_client(self) -> bool:
        """
        Polymarket CLOBクライアントを初期化する

        Returns:
            初期化成功時True
        """
        try:
            self.logger.info("Initializing Polymarket CLOB client...")

            # L1認証で初期化
            self.client = ClobClient(
                host=self.config.CLOB_HOST,
                chain_id=self.config.CHAIN_ID,
                key=self.config.PRIVATE_KEY
            )

            # API認証情報を作成
            try:
                self.api_creds = await self.client.create_or_derive_api_key()
                self.logger.info("✓ API credentials created/derived")

                # クライアントをL2認証で再初期化
                self.client = ClobClient(
                    host=self.config.CLOB_HOST,
                    chain_id=self.config.CHAIN_ID,
                    key=self.config.PRIVATE_KEY,
                    creds=self.api_creds,
                    signature_type=0,
                    funder=self.config.FUNDER_ADDRESS
                )
            except Exception as e:
                self.logger.warning(f"Could not derive API credentials: {e}")
                self.logger.info("Using existing credentials from environment")

                # 環境変数から既存の認証情報を使用
                self.client = ClobClient(
                    host=self.config.CLOB_HOST,
                    chain_id=self.config.CHAIN_ID,
                    key=self.config.PRIVATE_KEY,
                    creds={
                        "public_key": self.config.POLYMARKET_API_KEY,
                        "private_key": self.config.POLYMARKET_SECRET,
                        "passphrase": self.config.POLYMARKET_PASSPHRASE
                    },
                    signature_type=0
                )

            self.logger.info("✓ Polymarket client initialized")
            return True

        except Exception as e:
            self.logger.error(f"Failed to initialize Polymarket client: {e}")
            return False

    async def _find_market(self) -> bool:
        """
        BTC 5分市場を検索する

        Returns:
            検索成功時True
        """
        finder = MarketFinder()
        self.market = await finder.find_btc_5min_market()

        if not self.market:
            return False

        # Token IDsを抽出
        token_ids = finder.extract_token_ids(self.market)
        if token_ids:
            self.yes_token_id, self.no_token_id = token_ids
            self.logger.info(f"Market ID: {self.market.get('id')}")
            self.logger.info(f"Question: {self.market.get('question')}")
            return True

        return False

    async def _on_price_change(self, price: float, direction: str) -> None:
        """
        価格変動時のコールバック

        Args:
            price: 現在のBTC価格
            direction: 価格の方向（UP/DOWN/NEUTRAL）
        """
        if direction == "NEUTRAL":
            return

        # 注文間隔チェック
        if time.time() - self.last_order_time < self.config.ORDER_COOLDOWN:
            return

        # ポジション数チェック
        if len(self.positions) >= self.config.MAX_POSITIONS:
            self.logger.debug(f"Max positions reached ({self.config.MAX_POSITIONS})")
            return

        # オッズチェック
        odds = await self._get_market_odds()
        if not odds:
            self.logger.warning("Could not fetch market odds")
            return

        self.logger.info(f"Price: ${price:,.2f} | Direction: {direction} | Odds YES: {odds['yes']:.4f} | Odds NO: {odds['no']:.4f}")

        # アービトラージ機会の判定
        await self._check_arbitrage_opportunity(direction, odds)

    async def _get_market_odds(self) -> Optional[Dict[str, float]]:
        """
        市場のオッズを取得する

        Returns:
            {'yes': float, 'no': float}、取得失敗時None
        """
        try:
            # YESトークンの価格を取得
            yes_price = await self._get_price(self.yes_token_id)
            # NOトークンの価格を取得
            no_price = await self._get_price(self.no_token_id)

            if yes_price is None or no_price is None:
                return None

            return {
                "yes": yes_price,
                "no": no_price
            }

        except Exception as e:
            self.logger.error(f"Error fetching market odds: {e}")
            return None

    async def _get_price(self, token_id: str) -> Optional[float]:
        """
        トークンの現在価格を取得する

        Args:
            token_id: トークンID

        Returns:
            価格、取得失敗時None
        """
        try:
            price_response = await self.client.get_price(token_id=token_id)
            return float(price_response.get("price", 0))

        except Exception as e:
            self.logger.error(f"Error fetching price for {token_id}: {e}")
            return None

    async def _check_arbitrage_opportunity(self, direction: str, odds: Dict[str, float]) -> None:
        """
        アービトラージ機会をチェックして取引を実行する

        Args:
            direction: 価格の方向（UP/DOWN）
            odds: 市場オッズ {'yes': float, 'no': float}
        """
        yes_odds = odds["yes"]
        no_odds = odds["no"]

        # 価格変動とオッズの乖離を判定
        if direction == "UP":
            # BTCが上昇しているのに、YESのオッズがまだ低いならチャンス
            target_odds = yes_odds
            if target_odds < self.config.MIN_ODDS or target_odds > self.config.MAX_ODDS:
                self.logger.debug(f"YES odds {target_odds:.4f} outside range [{self.config.MIN_ODDS}, {self.config.MAX_ODDS}]")
                return

            await self._execute_trade("YES", target_odds)

        elif direction == "DOWN":
            # BTCが下降しているのに、NOのオッズがまだ低いならチャンス
            target_odds = no_odds
            if target_odds < self.config.MIN_ODDS or target_odds > self.config.MAX_ODDS:
                self.logger.debug(f"NO odds {target_odds:.4f} outside range [{self.config.MIN_ODDS}, {self.config.MAX_ODDS}]")
                return

            await self._execute_trade("NO", target_odds)

    async def _execute_trade(self, side: str, odds: float) -> None:
        """
        取引を実行する

        Args:
            side: 'YES' or 'NO'
            odds: 注文オッズ
        """
        if self.config.DRY_RUN:
            self.logger.info(f"[DRY RUN] Would place {side} order at {odds:.4f}")
            self._log_trade(side, odds, "DRY_RUN")
            return

        try:
            # トークンID選択
            token_id = self.yes_token_id if side == "YES" else self.no_token_id

            # 注文パラメータ
            order_args = {
                "token_id": token_id,
                "price": odds,
                "size": int(self.config.TRADE_AMOUNT),  # USDCを整数（セント単位）に変換
                "side": "BUY"
            }

            # 注文投稿
            self.logger.info(f"Placing {side} order at {odds:.4f} for ${self.config.TRADE_AMOUNT}")
            order = await self.client.create_and_post_order(
                order_args,
                {"tick_size": self.config.TICK_SIZE, "neg_risk": False}
            )

            self.logger.info(f"✓ Order placed successfully: {order}")

            # 注文間隔更新
            self.last_order_time = time.time()

            # ポジション記録
            self.positions.append({
                "side": side,
                "price": odds,
                "amount": self.config.TRADE_AMOUNT,
                "timestamp": datetime.now().isoformat(),
                "order": order
            })

            # 取引ログ
            self._log_trade(side, odds, "FILLED")

        except Exception as e:
            self.logger.error(f"Failed to place order: {e}")
            self._log_trade(side, odds, "ERROR", str(e))

    def _log_trade(self, side: str, odds: float, status: str, error: Optional[str] = None) -> None:
        """
        取引ログを記録する

        Args:
            side: 'YES' or 'NO'
            odds: 注文オッズ
            status: ステータス（FILLED, ERROR, DRY_RUN）
            error: エラーメッセージ（オプション）
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        log_line = f"[{timestamp}] {status} | {side} @ {odds:.4f} | Amount: ${self.config.TRADE_AMOUNT}"
        if error:
            log_line += f" | Error: {error}"

        # ログファイルに追記
        log_file = "trade_log.txt"
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(log_line + "\n")

        self.logger.info(f"Trade logged: {log_line}")

    async def run(self) -> None:
        """Botを実行する"""
        self.logger.info("Starting bot...")

        try:
            # 価格フィードを別タスクで実行
            feed_task = asyncio.create_task(self.price_feed.connect())

            # メインループ
            while True:
                await asyncio.sleep(1)

                # ポジションの状態チェック（必要に応じて実装）

        except KeyboardInterrupt:
            self.logger.info("Received interrupt signal")
        except Exception as e:
            self.logger.error(f"Bot error: {e}")
        finally:
            self.logger.info("Stopping bot...")
            self.price_feed.stop()

            # タスクのキャンセルを待機
            tasks = asyncio.all_tasks()
            for task in tasks:
                task.cancel()
            try:
                await asyncio.gather(*tasks, return_exceptions=True)
            except:
                pass

            self._print_summary()

    def _print_summary(self) -> None:
        """実行サマリーを表示する"""
        self.logger.info("=" * 60)
        self.logger.info("Bot Execution Summary")
        self.logger.info("=" * 60)
        self.logger.info(f"Total Trades: {self.stats['total_trades']}")
        self.logger.info(f"Winning Trades: {self.stats['winning_trades']}")
        self.logger.info(f"Losing Trades: {self.stats['losing_trades']}")
        self.logger.info(f"Total PnL: ${self.stats['total_pnl']:.2f}")
        self.logger.info("=" * 60)


async def main():
    """メイン関数"""
    bot = ArbitrageBot()

    # 初期化
    if not await bot.initialize():
        print("Failed to initialize bot. Check logs for details.")
        return

    # 実行
    await bot.run()


if __name__ == "__main__":
    asyncio.run(main())
