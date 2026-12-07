# Market Deck Zero

A stock watchlist for M5Stack Cardputer Zero. Browse US, Hong Kong and mainland China A-share quotes in a watchlist, focus cards or a heatmap. Charts offer five-day, daily, weekly, monthly and yearly views, with line and candlestick styles. Cards and heatmap support optional tilt navigation. Scan the phone watchlist QR code to edit your list over the same Wi-Fi network.

![Watchlist](assets/previews/store/01-watchlist.png)
![Heatmap](assets/previews/store/03-heatmap.png)

## Install

Build the Debian package with Python 3, then copy it to the Zero and run the following command from the package directory.

```sh
python3 tools/package.py
```

```sh
sudo apt install ./pocket-market-zero_0.1.1_all.deb
```

Open **Market Deck Zero** from the launcher. The package declares its system dependencies, including pygame, qrcode, evdev and fonts. The app uses the internet for market data and uses the IMU only when tilt navigation is enabled. Quote availability and delay depend on the data source.

## Controls

| Screen | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- |
| Watchlist | Manage | Heatmap | Cards | Details | Refresh |
| Cards | Back | | | Details | Tilt |
| Heatmap | Back | Zoom in | Details | Zoom out | Tilt |
| Chart | Back | Zoom in | Style | Zoom out | Period |

Use the direction keys to select a stock. Press **Tab** on the watchlist to open settings, or hold **Esc** for 1.2 seconds to exit. English and Simplified Chinese are available in settings.

## Development

```sh
python3 -m pip install pygame-ce qrcode
python3 -m unittest discover -s tests
python3 -m pocket_market.app --scale 3
```

## 口袋行情卡

面向 M5Stack Cardputer Zero 的自选股应用。支持美股、港股、A 股、自选列表、卡牌和涨跌云图。详情页可以切换周期，以及在折线和 K 线之间切换。卡牌和云图支持可选体感。手机和 Zero 连接同一 Wi-Fi 后，可扫码管理自选。应用内可切换中英文及涨跌配色。

## License

MIT. The Cardputer ADV baseline and its original copyright notice are retained in [LICENSE](LICENSE).
