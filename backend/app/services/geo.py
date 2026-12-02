"""Buluşma noktasından herkese açık bölgeyi (ilçe ve merkezi) bulur (FR-13).

Tam nokta yalnızca organizatör ve onaylı katılımcılara gösterilir; diğer herkes bölgeyi
görür ve mesafeler bölgenin merkezinden ölçülür. Bu yüzden döndürülen merkez, noktanın
kendisinden değil sabit bir listeden gelir: kullanıcı noktayı birkaç kez değiştirse de
aynı ilçe için aynı merkez döner.

İlk sürüm dış servise bağlı değildir: İstanbul ilçelerinin yaklaşık merkezlerinden en
yakını seçilir. İlçe sınırına yakın noktalarda komşu ilçe seçilebilir; bu, gizlilik
açısından sorun değildir (yine bir bölge merkezi döner). Gerçek ters geocoding (ör.
Nominatim) gerekirse aynı `resolve_public_area` arayüzünün arkasına eklenebilir (R-02).
"""

import math
from dataclasses import dataclass

ISTANBUL = "İstanbul"
EARTH_RADIUS_KM = 6371.0
# En yakın ilçe merkezi bundan uzaktaysa nokta İstanbul dışında sayılır.
MAX_DISTRICT_DISTANCE_KM = 25.0
# İstanbul dışında bölge, yaklaşık 11 km'lik ızgara hücresidir.
GRID_DEGREES = 0.1
OTHER_AREA = "Diğer"


@dataclass(frozen=True)
class PublicArea:
    district: str
    city: str
    center_lat: float
    center_lng: float


# İlçe merkezleri (yaklaşık, yerleşim merkezine göre).
_ISTANBUL_DISTRICTS: tuple[tuple[str, float, float], ...] = (
    ("Adalar", 40.8760, 29.0910),
    ("Arnavutköy", 41.1840, 28.7400),
    ("Ataşehir", 40.9840, 29.1060),
    ("Avcılar", 40.9790, 28.7210),
    ("Bağcılar", 41.0390, 28.8560),
    ("Bahçelievler", 40.9980, 28.8610),
    ("Bakırköy", 40.9800, 28.8730),
    ("Başakşehir", 41.0930, 28.8020),
    ("Bayrampaşa", 41.0460, 28.9120),
    ("Beşiktaş", 41.0430, 29.0070),
    ("Beykoz", 41.1340, 29.0920),
    ("Beylikdüzü", 40.9820, 28.6400),
    ("Beyoğlu", 41.0370, 28.9770),
    ("Büyükçekmece", 41.0210, 28.5850),
    ("Çatalca", 41.1430, 28.4610),
    ("Çekmeköy", 41.0350, 29.1770),
    ("Esenler", 41.0430, 28.8760),
    ("Esenyurt", 41.0340, 28.6800),
    ("Eyüpsultan", 41.0480, 28.9340),
    ("Fatih", 41.0190, 28.9400),
    ("Gaziosmanpaşa", 41.0640, 28.9120),
    ("Güngören", 41.0220, 28.8730),
    ("Kadıköy", 40.9900, 29.0290),
    ("Kağıthane", 41.0810, 28.9730),
    ("Kartal", 40.8900, 29.1900),
    ("Küçükçekmece", 41.0000, 28.7800),
    ("Maltepe", 40.9350, 29.1550),
    ("Pendik", 40.8770, 29.2580),
    ("Sancaktepe", 41.0020, 29.2310),
    ("Sarıyer", 41.1670, 29.0500),
    ("Silivri", 41.0740, 28.2470),
    ("Sultanbeyli", 40.9680, 29.2630),
    ("Sultangazi", 41.1060, 28.8680),
    ("Şile", 41.1760, 29.6130),
    ("Şişli", 41.0600, 28.9870),
    ("Tuzla", 40.8160, 29.3000),
    ("Ümraniye", 41.0160, 29.1240),
    ("Üsküdar", 41.0230, 29.0150),
    ("Zeytinburnu", 40.9940, 28.9040),
)


# Geniş ilçelerde merkez tek başına yetmez (ör. İTÜ Ayazağa Sarıyer'dedir ama Kağıthane
# merkezine daha yakındır). Bu noktalar yalnızca ilçeyi bulmak için kullanılır; yanıtta
# her zaman ilçenin yukarıdaki merkezi döner.
_EXTRA_ANCHORS: tuple[tuple[str, float, float], ...] = (
    ("Sarıyer", 41.1100, 29.0200),  # Maslak / Ayazağa
    ("Sarıyer", 41.1130, 29.0570),  # İstinye
    ("Sarıyer", 41.1780, 28.9850),  # Bahçeköy / Belgrad Ormanı
    ("Sarıyer", 41.1950, 29.0300),  # Zekeriyaköy
    ("Sarıyer", 41.2300, 29.0300),  # Kilyos
    ("Beşiktaş", 41.0800, 29.0100),  # Levent / Etiler
    ("Eyüpsultan", 41.1800, 28.8900),  # Göktürk
    ("Eyüpsultan", 41.1600, 28.9200),  # Kemerburgaz
    ("Beykoz", 41.0950, 29.0900),  # Kavacık
    ("Beykoz", 41.1700, 29.2000),  # Riva yolu
    ("Arnavutköy", 41.2500, 28.7300),  # İstanbul Havalimanı çevresi
    ("Şile", 41.1300, 29.8500),  # Ağva
    ("Çatalca", 41.2800, 28.4500),  # Karadeniz kıyısı
    ("Silivri", 41.1500, 28.1500),
    ("Tuzla", 40.8500, 29.3800),  # Aydınlı / Orhanlı
)

_CENTERS: dict[str, tuple[float, float]] = {
    name: (lat, lng) for name, lat, lng in _ISTANBUL_DISTRICTS
}


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """İki nokta arasındaki büyük daire mesafesi (haversine)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


@dataclass(frozen=True)
class BoundingBox:
    min_lat: float
    max_lat: float
    # Kutu kutba ya da ±180° boylamına ulaşıyorsa None: boylam sınırı yok.
    lng_range: tuple[float, float] | None


def bounding_box(lat: float, lng: float, radius_km: float) -> BoundingBox:
    """Dairenin tamamını içeren enlem/boylam kutusu; aramada haversine'den önce daraltır."""
    # Kayan nokta hatası dairenin kenarını kesmesin diye kutu çok az büyütülür.
    angle = radius_km / EARTH_RADIUS_KM * 1.000001
    d_lat = math.degrees(angle)
    min_lat, max_lat = lat - d_lat, lat + d_lat
    if min_lat <= -90 or max_lat >= 90:
        return BoundingBox(min_lat, max_lat, None)
    d_lng = math.degrees(math.asin(min(math.sin(angle) / math.cos(math.radians(lat)), 1.0)))
    lng_range = (lng - d_lng, lng + d_lng)
    if lng_range[0] < -180 or lng_range[1] > 180:
        return BoundingBox(min_lat, max_lat, None)
    return BoundingBox(min_lat, max_lat, lng_range)


def _grid_center(value: float) -> float:
    return round((math.floor(value / GRID_DEGREES) + 0.5) * GRID_DEGREES, 4)


def _nearest_anchor(lat: float, lng: float) -> tuple[str, float]:
    """En yakın ilçe merkezi veya referans noktasının ilçesi ve uzaklığı (km)."""
    return min(
        (
            (name, distance_km(lat, lng, anchor_lat, anchor_lng))
            for name, anchor_lat, anchor_lng in (*_ISTANBUL_DISTRICTS, *_EXTRA_ANCHORS)
        ),
        key=lambda item: item[1],
    )


def resolve_public_area(lat: float, lng: float) -> PublicArea:
    name, km = _nearest_anchor(lat, lng)
    if km <= MAX_DISTRICT_DISTANCE_KM:
        center_lat, center_lng = _CENTERS[name]
        return PublicArea(name, ISTANBUL, center_lat, center_lng)
    return PublicArea(OTHER_AREA, OTHER_AREA, _grid_center(lat), _grid_center(lng))
