"""天气查询工具：优先用高德天气（国内直连），失败回退 Open-Meteo。

数据源策略：
1. 高德天气 `/v3/weather/weatherInfo`（需 AMAP_API_KEY，国内直连，未来 4 天预报）
2. Open-Meteo（开源免费、无需 key，但国内网络经常不可达）
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool

from ..config import settings
from ._http import http_get
from .geocode import geocode_address as _geocode_tool

# WMO weather code → 中文描述（Open-Meteo fallback 用）
_WEATHER_CODE_ZH = {
    0: "晴",
    1: "多云", 2: "局部多云", 3: "阴",
    45: "雾", 48: "凇雾",
    51: "小毛毛雨", 53: "中等毛毛雨", 55: "大毛毛雨",
    56: "冻毛毛雨", 57: "大冻毛毛雨",
    61: "小雨", 63: "中雨", 65: "大雨",
    66: "冻雨", 67: "大冻雨",
    71: "小雪", 73: "中雪", 75: "大雪",
    77: "雪粒",
    80: "阵雨", 81: "中阵雨", 82: "强阵雨",
    85: "阵雪", 86: "强阵雪",
    95: "雷阵雨", 96: "雷阵雨伴小冰雹", 99: "雷阵雨伴大冰雹",
}


def _weather_code_text(code: int | None) -> str:
    if code is None:
        return "未知"
    return _WEATHER_CODE_ZH.get(int(code), f"代码 {code}")


def _weather_amap(adcode: str | None, city: str | None, days: int) -> dict[str, Any] | None:
    """高德天气查询：https://lbs.amap.com/api/webservice/guide/api/weatherinfo"""
    if not settings.has_amap:
        return None
    location = adcode or city
    if not location:
        return None
    res = http_get(
        "https://restapi.amap.com/v3/weather/weatherInfo",
        params={
            "key": settings.AMAP_API_KEY,
            "city": location,
            "extensions": "all",
        },
    )
    if not res["ok"]:
        return None
    data = res["data"]
    if data.get("status") != "1" or not data.get("forecasts"):
        return None
    casts = data["forecasts"][0].get("casts", [])[:days]
    forecast = []
    for c in casts:
        day, night = c.get("dayweather", ""), c.get("nightweather", "")
        weather = f"{day}转{night}" if day and night and day != night else (day or night or "未知")
        forecast.append({
            "date": c.get("date"),
            "weather": weather,
            "t_max": c.get("daytemp"),
            "t_min": c.get("nighttemp"),
            "wind": c.get("daywind"),
            "precipitation_mm": None,  # 高德天气不直接给降水量
        })
    return {
        "source": "amap",
        "forecast": forecast,
        "days": len(forecast),
    }


def _forecast_open_meteo(lat: float, lon: float, days: int) -> dict[str, Any] | None:
    """Open-Meteo 预报（海外数据源，国内可能不可达）。"""
    res = http_get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "daily": "weathercode,temperature_2m_max,temperature_2m_min,precipitation_sum",
            "timezone": "Asia/Shanghai",
            "forecast_days": days,
        },
    )
    if not res["ok"]:
        return None
    daily = res["data"].get("daily", {})
    dates = daily.get("time", [])
    codes = daily.get("weathercode", [])
    tmax = daily.get("temperature_2m_max", [])
    tmin = daily.get("temperature_2m_min", [])
    rain = daily.get("precipitation_sum", [])
    forecast = []
    for i, date in enumerate(dates):
        forecast.append({
            "date": date,
            "weather": _weather_code_text(codes[i] if i < len(codes) else None),
            "t_max": tmax[i] if i < len(tmax) else None,
            "t_min": tmin[i] if i < len(tmin) else None,
            "precipitation_mm": rain[i] if i < len(rain) else None,
        })
    return {"source": "open-meteo", "forecast": forecast, "days": len(forecast)}


@tool("get_weather_forecast", return_direct=False)
def get_weather_forecast(
    location: str,
    days: int = 3,
) -> dict[str, Any]:
    """查询某个地点未来 N 天的天气预报。

    Args:
        location: 地名或地址，例如 "成都"、"杭州西湖"。会先内部地理编码。
        days: 预报天数，1~7。默认 3 天。

    Returns:
        含 location / forecast 的字典：
            forecast: List[{date, weather, t_max, t_min, precipitation_mm}]
        失败时返回 {"error": "..."}。
    """
    days = max(1, min(int(days or 3), 7))

    # 1) 地理编码（高德优先，返回 adcode / 经纬度）
    geo = _geocode_tool.invoke({"address": location})
    if "error" in geo:
        return {"error": f"地理编码失败：{geo['error']}", "location": location}

    lat, lon = geo["latitude"], geo["longitude"]

    # 2) 高德天气优先（国内直连，未来 4 天）
    amap = _weather_amap(geo.get("adcode"), geo.get("city"), days)
    if amap:
        amap["location"] = geo.get("formatted_address", location)
        amap["longitude"] = lon
        amap["latitude"] = lat
        return amap

    # 3) 回退 Open-Meteo
    om = _forecast_open_meteo(lat, lon, days)
    if om:
        om["location"] = geo.get("formatted_address", location)
        om["longitude"] = lon
        om["latitude"] = lat
        return om

    return {
        "error": "天气查询失败：高德天气与 Open-Meteo 均不可用。",
        "location": location,
    }
