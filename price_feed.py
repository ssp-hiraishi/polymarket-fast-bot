"""
価格フィードモジュール - Binance WebSocketからBTC価格をリアルタイム取得
"""
import logging
import asyncio
import websockets
import json
import time
from typing import Optional, Callable, Awaitable
from config import Config


class PriceFeed:
    """BTC価格をリアルタイムで監視するクラス"""

    def __init__(self):
        self.ws_url = Config.BINANCE_WS_URL
        self.current_price: float = 0.0
        self.prev_price: float = 0.0
        self.price_change_percent: float = 0.0
        self.price_direction: str = "NEUTRAL"  # UP, DOWN, NEUTRAL
        self.last_update_time: float = 0
        self.logger = logging.getLogger(__name__)
        self._running = False
        self._callbacks: list[Callable[[float, str], Awaitable[None]]] = []

    def add_callback(self, callback: Callable[[float, str], Awaitable[None]]) -> None:
        """
        価格更新時のコールバックを追加する

        Args:
            callback: コールバック関数（価格, 方向）を受け取る
        """
        self._callbacks.append(callback)

    def remove_callback(self, callback: Callable[[float, str], Awaitable[None]]) -> None:
        """
        コールバックを削除する

        Args:
            callback: 削除するコールバック関数
        """
        if callback in self._callbacks:
            self._callbacks.remove(callback)

    async def connect(self) -> None:
        """WebSocketに接続して価格ストリームを開始する"""
        self._running = True
        self.logger.info(f"Connecting to Binance WebSocket: {self.ws_url}")

        while self._running:
            try:
                async with websockets.connect(
                    self.ws_url,
                    ping_interval=20,
                    ping_timeout=Config.WS_TIMEOUT,
                    close_timeout=Config.WS_TIMEOUT
                ) as ws:
                    self.logger.info("Connected to Binance WebSocket")

                    # 初期接続メッセージ
                    await ws.send(json.dumps({
                        "method": "SUBSCRIBE",
                        "params": ["btcusdt@trade"],
                        "id": 1
                    }))

                    # 価格ストリームを受信
                    async for message in ws:
                        if not self._running:
                            break

                        await self._process_message(message)

            except websockets.exceptions.ConnectionClosed as e:
                self.logger.warning(f"WebSocket connection closed: {e}")
                if self._running:
                    await asyncio.sleep(5)  # 再接続待機
            except Exception as e:
                self.logger.error(f"WebSocket error: {e}")
                if self._running:
                    await asyncio.sleep(5)  # 再接続待機

    async def _process_message(self, message: str) -> None:
        """
        受信したメッセージを処理する

        Args:
            message: WebSocketメッセージ（JSON文字列）
        """
        try:
            data = json.loads(message)

            # トレードデータから価格を抽出
            if "p" in data:  # 価格フィールド
                price = float(data["p"])
                await self._update_price(price)

        except json.JSONDecodeError as e:
            self.logger.error(f"JSON decode error: {e}")
        except Exception as e:
            self.logger.error(f"Error processing message: {e}")

    async def _update_price(self, price: float) -> None:
        """
        価格を更新して変動を検知する

        Args:
            price: 新しい価格
        """
        self.prev_price = self.current_price
        self.current_price = price
        self.last_update_time = time.time()

        # 価格変動を計算
        if self.prev_price > 0:
            change = self.current_price - self.prev_price
            self.price_change_percent = (change / self.prev_price) * 100

            # 方向を判定
            if abs(self.price_change_percent) >= Config.PRICE_CHANGE_THRESHOLD * 100:
                if self.price_change_percent > 0:
                    self.price_direction = "UP"
                else:
                    self.price_direction = "DOWN"
            else:
                self.price_direction = "NEUTRAL"
        else:
            self.price_change_percent = 0.0
            self.price_direction = "NEUTRAL"

        # 価格ログ出力（DEBUGレベル）
        self.logger.debug(
            f"Price: ${self.current_price:,.2f} "
            f"Change: {self.price_change_percent:+.3f}% "
            f"Direction: {self.price_direction}"
        )

        # コールバックを実行（非同期）
        for callback in self._callbacks:
            try:
                await callback(self.current_price, self.price_direction)
            except Exception as e:
                self.logger.error(f"Error in callback: {e}")

    def stop(self) -> None:
        """価格フィードを停止する"""
        self.logger.info("Stopping price feed...")
        self._running = False

    def get_current_price(self) -> float:
        """現在のBTC価格を取得する"""
        return self.current_price

    def get_price_change_percent(self) -> float:
        """価格変動率（%）を取得する"""
        return self.price_change_percent

    def get_price_direction(self) -> str:
        """価格の方向（UP/DOWN/NEUTRAL）を取得する"""
        return self.price_direction

    def is_significant_change(self) -> bool:
        """
        有意な価格変動があったかどうかを判定する

        Returns:
            閾値以上の変動があればTrue
        """
        return abs(self.price_change_percent) >= Config.PRICE_CHANGE_THRESHOLD * 100


# テスト用
async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    feed = PriceFeed()

    # コールバックを追加
    async def on_price_update(price: float, direction: str):
        if direction != "NEUTRAL":
            print(f"📊 BTC Price: ${price:,.2f} | Direction: {direction} | Change: {feed.price_change_percent:+.3f}%")

    feed.add_callback(on_price_update)

    # 接続開始
    print("Starting BTC price feed (Ctrl+C to stop)...")
    try:
        await feed.connect()
    except KeyboardInterrupt:
        print("\nStopping...")
        feed.stop()


if __name__ == "__main__":
    asyncio.run(main())
