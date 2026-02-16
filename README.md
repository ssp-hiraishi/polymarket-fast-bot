# Polymarket BTC 5分アービトラージBot

BinanceのBTC価格をリアルタイムで監視し、Polymarketの5分BTC市場での価格乖離を検出して自動取引を行うアービトラージBotです。

## 概要

このBotは以下の戦略を実行します：

1. **価格監視**: Binance WebSocketからBTC/USDT価格をリアルタイム取得
2. **オッズ取得**: Polymarket CLOB APIから5分BTC市場のオッズを取得
3. **アービトラージ検出**: 外部価格とPolymarketオッズの乖離を検出
4. **自動注文**: 機会がある場合、自動的に「Up」または「Down」に注文
5. **決済**: 5分後に市場が決済され、利益が反映

## 機能

- ✅ Binance WebSocketによるリアルタイム価格監視
- ✅ Polymarket Gamma APIによる市場検索
- ✅ Polymarket CLOB APIによる注文実行
- ✅ 自動アービトラージ検出
- ✅ ドライランモード（テストモード）
- ✅ 詳細なログ出力
- ✅ 取引履歴の記録

## インストール

### 1. リポジトリのクローン

```bash
cd C:\Users\maziko\clawd\polymarket-fast-bot
```

### 2. Python 3.9+ をインストール

[Python公式サイト](https://www.python.org/)からPython 3.9以上をインストールしてください。

### 3. 依存パッケージのインストール

```bash
pip install -r requirements.txt
```

### 4. 環境変数の設定

`.env.example`をコピーして`.env`を作成し、必要な情報を入力してください。

```bash
cp .env.example .env
```

`.env`ファイルに以下を設定：

```env
# ウォレット情報
PRIVATE_KEY=your_private_key_here
POLY_ADDRESS=0xYourPolymarketAddress

# API認証情報
POLYMARKET_API_KEY=your_api_key
POLYMARKET_SECRET=your_secret
POLYMARKET_PASSPHRASE=your_passphrase

# トレード設定
TRADE_AMOUNT=5.0
PRICE_CHANGE_THRESHOLD=0.001
DRY_RUN=true
```

## 環境変数の説明

| 変数名 | 説明 | デフォルト値 |
|--------|------|-------------|
| `PRIVATE_KEY` | Polygonウォレットのプライベートキー | 必須 |
| `POLY_ADDRESS` | Polymarketアドレス | 必須 |
| `POLYMARKET_API_KEY` | Polymarket APIキー | 自動生成可能 |
| `POLYMARKET_SECRET` | Polymarket APIシークレット | 自動生成可能 |
| `POLYMARKET_PASSPHRASE` | Polymarket APIパスフレーズ | 自動生成可能 |
| `TRADE_AMOUNT` | 1回のトレード金額（USDC） | 5.0 |
| `PRICE_CHANGE_THRESHOLD` | 価格変動閾値（0.001=0.1%） | 0.001 |
| `MIN_ODDS` | 最小オッズ | 0.1 |
| `MAX_ODDS` | 最大オッズ | 0.9 |
| `DRY_RUN` | テストモード（true/false） | true |
| `LOG_LEVEL` | ログレベル | INFO |

## 使い方

### ドライランモードでテスト

実際の注文を出さずに動作を確認できます。

```bash
python bot.py
```

### 本番実行

`.env`ファイルの`DRY_RUN=false`に設定して実行。

```bash
python bot.py
```

### 市場検索のテスト

BTC 5分市場が正しく検索できるか確認します。

```bash
python market_finder.py
```

### 価格フィードのテスト

Binance WebSocketからBTC価格を取得できるか確認します。

```bash
python price_feed.py
```

### 設定の確認

環境変数と設定値を確認します。

```bash
python config.py
```

## ファイル構成

```
polymarket-fast-bot/
├── bot.py              # メインBot
├── config.py           # 設定ファイル
├── market_finder.py    # マーケット検索モジュール
├── price_feed.py       # 価格フィードモジュール
├── requirements.txt    # 依存パッケージ
├── .env.example        # 環境変数テンプレート
├── .env                # 環境変数設定（作成必要）
├── .gitignore          # Git無視ファイル
├── README.md           # このファイル
└── trade_log.txt       # 取引ログ（自動生成）
```

## 取引戦略

Botは以下のロジックでアービトラージ機会を検出します：

1. **価格変動検知**: BTC価格が閾値（デフォルト0.1%）以上変動した瞬間を検知
2. **方向判定**: 上昇か下降かを判定
3. **オッズチェック**: Polymarketの5分市場のオッズを取得
4. **乖離検出**: 外部価格とPolymarketオッズに乖離があるか判定
5. **注文実行**:
   - 上昇時: YES（Up）を安いオッズで購入
   - 下降時: NO（Down）を安いオッズで購入

## ログと履歴

### コンソールログ

Botは詳細なログをコンソールに出力します。ログレベルは`LOG_LEVEL`で設定できます。

### 取引ログ

`trade_log.txt`ファイルに全ての取引記録が保存されます。

形式：
```
[YYYY-MM-DD HH:MM:SS] STATUS | SIDE @ ODDS | Amount: $AMOUNT
```

例：
```
[2026-02-16 10:30:15] FILLED | YES @ 0.4500 | Amount: $5.00
[2026-02-16 10:35:20] DRY_RUN | NO @ 0.5500 | Amount: $5.00
```

## セキュリティの注意

- `.env`ファイルにはプライベートキーが含まれます。**絶対にGitにコミットしないでください**
- プライベートキーを共有しないでください
- 小額でテストしてから本番運用を開始してください
- Polymarketは非カストディアル（自己責任管理）です。損失はご自身で負担してください

## 注意事項

- Botは自動で注文を出します。必ず`DRY_RUN=true`でテストしてから本番実行してください
- PolymarketのAPIにはレート制限があります。`ORDER_COOLDOWN`で注文間隔を調整してください
- ネットワーク接続が不安定な場合、再接続を試みます
- 決済はオラクル（UMA）によって行われます。結果反映には時間がかかる場合があります

## トラブルシューティング

### 「API credentials not found」エラー

- プライベートキーが正しく設定されているか確認してください
- Polymarketに接続済みのウォレットを使用してください
- API認証情報を`.env`ファイルに設定してください

### 「BTC 5-minute market not found」エラー

- 市場がアクティブか確認してください
- `BTC_MARKET_SLUG`を手動で設定してみてください
- Cryptoタグ名が正しいか確認してください

### 注文が実行されない

- `DRY_RUN=true`になっていないか確認してください
- `MIN_ODDS`/`MAX_ODDS`の範囲内か確認してください
- `MAX_POSITIONS`に達していないか確認してください
- `ORDER_COOLDOWN`待機時間を確認してください

## リソース

- [Polymarket公式ドキュメント](https://docs.polymarket.com)
- [py-clob-client GitHub](https://github.com/Polymarket/py-clob-client)
- [Polymarket Discord](https://discord.gg/polymarket)

## 免責事項

このBotは教育的目的で提供されています。使用によるいかなる損失に対しても責任を負いかねます。ご自身の責任で使用してください。

## ライセンス

MIT License
