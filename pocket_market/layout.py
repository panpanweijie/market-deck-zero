"""Geometry shared by keyboard navigation and the views."""
import math

ESC_EXIT_SECONDS = 1.2
HEATMAP_TRANSITION_SECONDS = .18
HEATMAP_CLIP = (8, 42, 304, 99)

def heatmap_shape(count):
    if count == 0:
        return 0, 0
    cols = min(count, max(2, math.ceil(math.sqrt(count * 1.35))))
    return cols, math.ceil(count / cols)

def heatmap_levels(count):
    cols,rows=heatmap_shape(count)
    if not count:return [(0,0)]
    factors=(1,.83,.70,.57,.44,.33,.22,.13,0)
    return list(dict.fromkeys((max(1,math.ceil(cols*f)),max(1,math.ceil(rows*f))) for f in factors))


def heatmap_viewport(count, selected, zoom):
    cols, rows = heatmap_shape(count)
    if not cols:
        return 0, 0, 0, 0
    levels=heatmap_levels(count)
    wide,high=levels[min(max(0,zoom),len(levels)-1)]
    row, col = divmod(selected, cols)
    return (min(max(0, col - wide // 2), cols - wide),
            min(max(0, row - high // 2), rows - high), wide, high)

def heatmap_pan(origin, destination, progress):
    blend = progress * progress * (3 - 2 * progress)
    return tuple(start + (end - start) * blend for start,end in zip(origin,destination))


def heatmap_tiles(count, viewport):
    cols, _ = heatmap_shape(count)
    left, top, wide, high = viewport
    if not count:
        return
    x, y, width, height = HEATMAP_CLIP
    for row in range(math.floor(top), math.ceil(top + high)):
        for col in range(math.floor(left), math.ceil(left + wide)):
            index = row * cols + col
            if col >= cols or index >= count:
                continue
            x0 = round((col - left) * width / wide)
            y0 = round((row - top) * height / high)
            w = round((col + 1 - left) * width / wide) - x0 - 2
            h = round((row + 1 - top) * height / high) - y0 - 2
            yield index, (x + x0, y + y0, w, h)


def chart_ticks(data, period):
    """Use the actual date of a bar. For 5D, mark each visible trading session."""
    if not data:
        return []
    dates = [bar['date'][:10] for bar in data]
    if period == '5D':
        starts = [i for i,d in enumerate(dates) if i == 0 or d != dates[i-1]]
        return [(i,dates[i][5:10]) for i in starts[-5:]]
    short_year = period == 'Y' and all(date.startswith('20') for date in dates)
    if short_year:
        count = len(data) if len(data) <= 15 else min(12,len(data)//2)
    else:
        count = min(len(data), 8 if period == 'Y' else 5)
    indexes = [min(len(data)-1,int((i+.5)*len(data)/count)) for i in range(count)]
    if period == 'Y':
        labels = [dates[i][2:4] if short_year else dates[i][:4] for i in indexes]
    elif period=='M':
        labels=[dates[i][2:7].replace('-','/') for i in indexes]
    elif period=='W' and len(data)>=18:
        labels=[dates[i][2:7].replace('-','/') for i in indexes]
    else:
        labels = [dates[i][5:10] for i in indexes]
    return list(dict.fromkeys(zip(indexes,labels)))


def sessions(bars):
    """Group consecutive bars by the exchange-local date from the data source."""
    from itertools import groupby
    return [(date,list(group)) for date,group in groupby(bars,lambda b:b['date'][:10])]


def readable_candles(bars, limit=10):
    """Combine source OHLC bars to cap the number of candles per session."""
    if len(bars) <= limit:
        return bars
    count=len(bars)
    chunks=[bars[i*count//limit:(i+1)*count//limit] for i in range(limit)]
    return [{**group[0], 'low':min(b['low'] for b in group),
             'high':max(b['high'] for b in group), 'close':group[-1]['close']} for group in chunks]
