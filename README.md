# Market Deck Zero

A stock watchlist for M5Stack Cardputer Zero. Browse US, Hong Kong and mainland China A-share quotes in a watchlist, focus cards or a heatmap. Charts offer five-day, daily, weekly, monthly and yearly views, with line and candlestick styles. Cards and heatmap support optional tilt navigation. Scan the phone watchlist QR code to edit your list over the same Wi-Fi network.

## Screenshots

| Watchlist · 自选 | Cards · 卡牌 |
| :---: | :---: |
| ![Watchlist with price and percent change](assets/previews/store/01-watchlist.png) | ![Stock focus card with neighboring cards](assets/previews/store/02-cards.png) |

| Heatmap · 自选云图 | Phone watchlist · 扫码管理 |
| :---: | :---: |
| ![Heatmap with the selected stock and percent change](assets/previews/store/03-heatmap.png) | ![Phone watchlist QR code screen](assets/previews/store/04-phone-import.png) |

| Chart periods · 切换周期 | Chart style · 切换样式 |
| :---: | :---: |
| ![Weekly candlestick chart and period tabs](assets/previews/store/05-chart-periods.png) | ![Daily line chart and chart style button](assets/previews/store/06-chart-styles.png) |

The screenshots use example quotes and a demo QR code.

## What's new in 0.1.2

- Refined four-way heatmap tilt navigation and deferred new quote requests during selection animations.
- Improved US pre-market quote layout in the watchlist, cards, and chart. The heatmap shows regular-session quotes.
- Improved card transitions, including returning to the center when tilt is turned off.

## Install

On the Zero, install or update from the [Cardputer Zero Store](https://cardputer.cc/#/apps/PWJJ) using share code **PWJJ**.

To build locally, run the Python 3 build command, then copy the package to the Zero and run the following command from the directory containing the .deb. The build writes the package to `dist/`.

```sh
python3 tools/package.py
```

```sh
sudo apt install ./pocket-market-zero_0.1.2_all.deb
```

Open **Market Deck Zero** from the launcher. The package declares its system dependencies, including pygame, qrcode, evdev and fonts. The app uses the internet for market data and uses the IMU only when tilt navigation is enabled. Quote availability and delay depend on the data source.

## Controls and shortcuts

### Bottom-row actions

| Screen | `4` | `5` | `6` | `7` | `8` |
| --- | --- | --- | --- | --- | --- |
| Watchlist 自选 | Manage | Heatmap | Cards | Details | Refresh |
| Cards 卡牌 | Back | | | Details | Toggle tilt |
| Heatmap 云图 | Back | Zoom in | Details | Zoom out | Toggle tilt |
| Chart 详情 | Back | Zoom in | Swap line / candles | Zoom out | Cycle period |
| Settings 设置 | Back | | Set / open | | Help |
| Wi-Fi 无线网络 | Back | Rescan | Join | Next network | Hidden network |

### Navigation

- Direction keys move the selection. Outside typing fields, `F` / `X` / `Z` / `C` also work as up / down / left / right. On the Zero, the corresponding hardware shortcuts are `Fn+F`, `Fn+X`, `Fn+Z`, and `Fn+C`.
- Short-press **Esc** to go back. From the watchlist, it opens an exit confirmation. Hold **Esc** for **1.2 seconds** to return to the launcher.
- From the watchlist, **Tab** opens Settings. Use **6** or **Enter** to activate the selected setting and **8** to open Help. **B** sleeps the screen.

### Watchlist and search

- Press **1**, **2**, or **3** to open the corresponding stock in the current three-row page. **Enter** opens the selected stock.
- Open **4 · Manage** for Search and add, Phone watchlist, Edit symbols, and Remove selected. Use **6** or **Enter** to open the selected action.
- In Search, **Tab** switches between English and Chinese input. **Enter** searches or adds the highlighted result. Use **1–3** to pick a pinyin candidate, **Space** for the first candidate, or **Left / Right** to page through candidates.

### Cards and heatmap

- In Cards, the direction keys step through stocks. Hold a direction key to scroll faster. Press **8** to toggle tilt, or **R** to open guided tilt calibration.
- In Heatmap, the direction keys move through the grid. Press **8** to toggle four-way tilt and **U** to refresh. The selected symbol and its change are shown in the top-right corner.
- With tilt enabled, return to your natural holding angle to stop moving. Cards and Heatmap remember their tilt settings separately.

### Charts and phone editing

- Charts cycle through **5D → D → W → M → Y** with **8** or **Tab**. Press **6**, **Enter**, or **Space** to switch between line and candlesticks. Press **U** to refresh and **D** to remove the selected stock after confirmation. Direction keys switch stocks.
- On the same Wi-Fi network, open **Manage → Phone watchlist** and scan the QR code. Add, remove, or reorder stocks on the phone, then save to update the device.
- In Settings, change the interface language, rise/fall colors, local time zone, refresh interval, brightness, and screen timeout.

## Development

```sh
python3 -m pip install pygame-ce qrcode
python3 -m unittest discover -s tests
python3 -m pocket_market.app --scale 3
```

## 口袋行情卡

面向 M5Stack Cardputer Zero 的自选股应用。支持美股、港股、A 股、自选列表、卡牌和涨跌云图。详情页可以切换周期，以及在折线和 K 线之间切换。卡牌和云图支持可选体感。手机和 Zero 连接同一 Wi-Fi 后，可扫码管理自选。应用内可切换中英文及涨跌配色。

- 自选页按 **4** 管理，**5** 打开云图，**6** 打开卡牌，**7** 看详情，**8** 刷新。按 **1–3** 可直接打开当前页的三只股票。
- 卡牌和云图按 **8** 分别开关体感。卡牌按 **R** 校准，云图按 **U** 刷新。详情页按 **8** 切换周期，按 **6** 切换折线或 K 线。
- 首页按 **Tab** 打开设置。短按 **Esc** 返回，长按 **1.2 秒**回到启动器。手机扫码入口在「管理 → 手机管理自选」。

### 0.1.2 更新

- 优化云图四向体感，切格动画期间暂缓发起新行情请求。
- 调整自选、卡牌和详情页的美股盘前显示。云图显示常规行情。
- 优化卡牌切换，滑动中关闭体感会回到居中位置。
- 商店分享码为 **PWJJ**，可直接在设备上搜索并更新。

## License

MIT. The Cardputer ADV baseline and its original copyright notice are retained in [LICENSE](LICENSE).
