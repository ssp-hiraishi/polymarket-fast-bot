"""
マーケット検索モジュール - Polymarket Gamma APIを使用してBTC 5分市場を検索
"""
import logging
import asyncio
import aiohttp
from typing import Optional, Dict, List, Tuple
from config import Config


class MarketFinder:
    """Polymarketの市場を検索・取得するクラス"""

    def __init__(self):
        self.gamma_host = Config.GAMMA_HOST
        self.timeout = Config.API_TIMEOUT
        self.logger = logging.getLogger(__name__)

    async def get_tags(self) -> List[Dict]:
        """
        利用可能なタグを取得する

        Returns:
            タグ情報のリスト
        """
        try:
            url = f"{self.gamma_host}/tags"
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        self.logger.error(f"Failed to fetch tags: {response.status}")
                        return []
                    data = await response.json()
                    return data.get("tags", [])
        except Exception as e:
            self.logger.error(f"Error fetching tags: {e}")
            return []

    async def get_crypto_tag_id(self) -> Optional[str]:
        """
        CryptoタグのIDを取得する

        Returns:
            CryptoタグのID、見つからない場合はNone
        """
        tags = await self.get_tags()
        for tag in tags:
            if tag.get("name", "").lower() == Config.CRYPTO_TAG_NAME.lower():
                self.logger.info(f"Found Crypto tag: {tag.get('id')} - {tag.get('name')}")
                return tag.get("id")
        self.logger.warning(f"Crypto tag '{Config.CRYPTO_TAG_NAME}' not found")
        return None

    async def get_active_events(self, tag_id: Optional[str] = None) -> List[Dict]:
        """
        アクティブなイベントを取得する

        Args:
            tag_id: フィルタリングするタグID（オプション）

        Returns:
            イベント情報のリスト
        """
        try:
            params = {"active": "true", "closed": "false"}
            if tag_id:
                params["tag_id"] = tag_id

            url = f"{self.gamma_host}/events"
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                async with session.get(url, params=params) as response:
                    if response.status != 200:
                        self.logger.error(f"Failed to fetch events: {response.status}")
                        return []
                    data = await response.json()
                    return data.get("events", [])
        except Exception as e:
            self.logger.error(f"Error fetching events: {e}")
            return []

    async def get_markets(self, slug: Optional[str] = None, event_id: Optional[str] = None) -> List[Dict]:
        """
        市場情報を取得する

        Args:
            slug: 市場のslug（オプション）
            event_id: イベントID（オプション）

        Returns:
            市場情報のリスト
        """
        try:
            params = {}
            if slug:
                params["slug"] = slug
            if event_id:
                params["event_id"] = event_id

            url = f"{self.gamma_host}/markets"
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                async with session.get(url, params=params) as response:
                    if response.status != 200:
                        self.logger.error(f"Failed to fetch markets: {response.status}")
                        return []
                    data = await response.json()
                    return data.get("markets", [])
        except Exception as e:
            self.logger.error(f"Error fetching markets: {e}")
            return []

    async def find_btc_5min_market(self) -> Optional[Dict]:
        """
        BTC 5分市場を検索する

        Returns:
            市場情報、見つからない場合はNone
        """
        self.logger.info("Searching for BTC 5-minute market...")

        # まずslugで直接検索
        if Config.BTC_MARKET_SLUG:
            markets = await self.get_markets(slug=Config.BTC_MARKET_SLUG)
            if markets:
                for market in markets:
                    if self._is_btc_5min_market(market):
                        self.logger.info(f"Found BTC 5min market by slug: {market.get('question')}")
                        return market

        # Cryptoタグで検索
        crypto_tag_id = await self.get_crypto_tag_id()
        events = await self.get_active_events(tag_id=crypto_tag_id)

        for event in events:
            markets = await self.get_markets(event_id=event.get("id"))
            for market in markets:
                if self._is_btc_5min_market(market):
                    self.logger.info(f"Found BTC 5min market: {market.get('question')}")
                    return market

        self.logger.warning("BTC 5-minute market not found")
        return None

    def _is_btc_5min_market(self, market: Dict) -> bool:
        """
        マーケットがBTC 5分市場かどうかを判定する

        Args:
            market: マーケット情報

        Returns:
            BTC 5分市場の場合True
        """
        question = market.get("question", "").lower()
        tags = market.get("tags", [])

        # キーワードで判定
        btc_keywords = ["btc", "bitcoin", "btc/usdt"]
        time_keywords = ["5 min", "5min", "5 minute"]

        has_btc = any(keyword in question for keyword in btc_keywords)
        has_time = any(keyword in question for keyword in time_keywords)
        has_crypto_tag = any(tag.get("name", "").lower() == "crypto" for tag in tags)

        return has_btc and (has_time or has_crypto_tag)

    def extract_token_ids(self, market: Dict) -> Optional[Tuple[str, str]]:
        """
        マーケットからclobTokenIdsを抽出する

        Args:
            market: マーケット情報

        Returns:
            (YESトークンID, NOトークンID)のタプル、見つからない場合はNone
        """
        token_ids = market.get("clobTokenIds")
        if not token_ids or len(token_ids) < 2:
            self.logger.error(f"Invalid clobTokenIds in market: {token_ids}")
            return None

        yes_token_id = token_ids[0]
        no_token_id = token_ids[1]

        self.logger.info(f"Extracted token IDs - YES: {yes_token_id}, NO: {no_token_id}")
        return yes_token_id, no_token_id


# テスト用
async def main():
    logging.basicConfig(level=logging.DEBUG)
    finder = MarketFinder()

    # BTC 5分市場を検索
    market = await finder.find_btc_5min_market()
    if market:
        print(f"\nFound Market:")
        print(f"  Question: {market.get('question')}")
        print(f"  ID: {market.get('id')}")
        print(f"  Slug: {market.get('slug')}")

        token_ids = finder.extract_token_ids(market)
        if token_ids:
            print(f"  YES Token ID: {token_ids[0]}")
            print(f"  NO Token ID: {token_ids[1]}")
    else:
        print("BTC 5-minute market not found!")


if __name__ == "__main__":
    asyncio.run(main())
