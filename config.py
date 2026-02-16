"""
設定ファイル - Polymarket BTC 5分アービトラージBot
環境変数からAPI情報を読み込み、Botの動作パラメータを管理
"""
import os
from dotenv import load_dotenv
from typing import Optional

load_dotenv()


class Config:
    """Botの設定を管理するクラス"""

    # ========== Polymarket API 設定 ==========
    PRIVATE_KEY: str = os.getenv("PRIVATE_KEY", "")
    POLY_ADDRESS: str = os.getenv("POLY_ADDRESS", "")
    POLYMARKET_API_KEY: str = os.getenv("POLYMARKET_API_KEY", "")
    POLYMARKET_SECRET: str = os.getenv("POLYMARKET_SECRET", "")
    POLYMARKET_PASSPHRASE: str = os.getenv("POLYMARKET_PASSPHRASE", "")
    FUNDER_ADDRESS: str = os.getenv("FUNDER_ADDRESS", "")

    # ========== APIエンドポイント ==========
    CLOB_HOST: str = "https://clob.polymarket.com"
    GAMMA_HOST: str = "https://gamma-api.polymarket.com"
    CLOB_WS_URL: str = "wss://ws-subscriptions-clob.polymarket.com/ws/"
    CHAIN_ID: int = 137  # Polygon Mainnet

    # ========== Binance WebSocket設定 ==========
    BINANCE_WS_URL: str = "wss://stream.binance.com:9443/ws/btcusdt@trade"

    # ========== トレードパラメータ ==========
    TRADE_AMOUNT: float = float(os.getenv("TRADE_AMOUNT", "5.0"))  # 1回のトレード金額（USDC）
    PRICE_CHANGE_THRESHOLD: float = float(os.getenv("PRICE_CHANGE_THRESHOLD", "0.001"))  # 価格変動閾値（0.1%）
    MIN_ODDS: float = float(os.getenv("MIN_ODDS", "0.1"))  # 最小オッズ（これ以下なら注文しない）
    MAX_ODDS: float = float(os.getenv("MAX_ODDS", "0.9"))  # 最大オッズ（これ以上なら注文しない）
    TICK_SIZE: str = os.getenv("TICK_SIZE", "0.01")  # 価格刻み

    # ========== Bot動作モード ==========
    DRY_RUN: bool = os.getenv("DRY_RUN", "true").lower() in ("true", "1", "yes")  # テストモード
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")  # ログレベル（DEBUG, INFO, WARNING, ERROR）

    # ========== マーケット検索 ==========
    BTC_MARKET_SLUG: str = os.getenv("BTC_MARKET_SLUG", "btc-5-minute-bullish")  # BTC 5分市場のslug
    CRYPTO_TAG_NAME: str = "Crypto"

    # ========== タイムアウト設定 ==========
    API_TIMEOUT: int = int(os.getenv("API_TIMEOUT", "10"))  # APIリクエストタイムアウト（秒）
    WS_TIMEOUT: int = int(os.getenv("WS_TIMEOUT", "30"))  # WebSocketタイムアウト（秒）

    # ========== 注文制限 ==========
    MAX_POSITIONS: int = int(os.getenv("MAX_POSITIONS", "3"))  # 最大同時ポジション数
    ORDER_COOLDOWN: int = int(os.getenv("ORDER_COOLDOWN", "60"))  # 注文間隔（秒）

    @classmethod
    def validate(cls) -> bool:
        """設定値を検証する"""
        required_vars = [
            ("PRIVATE_KEY", cls.PRIVATE_KEY),
            ("POLY_ADDRESS", cls.POLY_ADDRESS),
        ]

        for name, value in required_vars:
            if not value:
                print(f"ERROR: {name} is not set in .env file")
                return False

        if cls.TRADE_AMOUNT <= 0:
            print(f"ERROR: TRADE_AMOUNT must be positive, got {cls.TRADE_AMOUNT}")
            return False

        if not (0 <= cls.PRICE_CHANGE_THRESHOLD <= 1):
            print(f"ERROR: PRICE_CHANGE_THRESHOLD must be between 0 and 1, got {cls.PRICE_CHANGE_THRESHOLD}")
            return False

        return True

    @classmethod
    def print_config(cls) -> None:
        """設定を出力する（機密情報はマスク）"""
        mask = lambda x: x[:8] + "..." + x[-4:] if len(x) > 12 else "***"
        print("=" * 50)
        print("Bot Configuration")
        print("=" * 50)
        print(f"DRY_RUN: {cls.DRY_RUN}")
        print(f"TRADE_AMOUNT: {cls.TRADE_AMOUNT} USDC")
        print(f"PRICE_CHANGE_THRESHOLD: {cls.PRICE_CHANGE_THRESHOLD * 100:.2f}%")
        print(f"MIN_ODDS: {cls.MIN_ODDS}")
        print(f"MAX_ODDS: {cls.MAX_ODDS}")
        print(f"PRIVATE_KEY: {mask(cls.PRIVATE_KEY)}")
        print(f"POLY_ADDRESS: {cls.POLY_ADDRESS}")
        print(f"LOG_LEVEL: {cls.LOG_LEVEL}")
        print(f"MAX_POSITIONS: {cls.MAX_POSITIONS}")
        print(f"ORDER_COOLDOWN: {cls.ORDER_COOLDOWN} seconds")
        print("=" * 50)


# 設定検証
if __name__ == "__main__":
    if Config.validate():
        Config.print_config()
    else:
        print("Configuration validation failed!")
        exit(1)
