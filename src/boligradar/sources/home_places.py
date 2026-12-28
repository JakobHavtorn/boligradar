"""Where home.dk keeps the homes of a municipality or a town. Its links hold no postcodes and no codes."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable

from boligradar.sources.base import PageChanged

# The part of the link for each official municipality code. Seen in home's sitemap on 27 December 2026.
MUNICIPALITY_PATHS = {
    "101": "region-hovedstaden/koebenhavn-kommune",
    "147": "region-hovedstaden/frederiksberg-kommune",
    "151": "region-hovedstaden/ballerup-kommune",
    "153": "region-hovedstaden/broendby-kommune",
    "155": "region-hovedstaden/dragoer-kommune",
    "157": "region-hovedstaden/gentofte-kommune",
    "159": "region-hovedstaden/gladsaxe-kommune",
    "161": "region-hovedstaden/glostrup-kommune",
    "163": "region-hovedstaden/herlev-kommune",
    "165": "region-hovedstaden/albertslund-kommune",
    "167": "region-hovedstaden/hvidovre-kommune",
    "169": "region-hovedstaden/hoeje-taastrup-kommune",
    "173": "region-hovedstaden/lyngby-taarbaek-kommune",
    "175": "region-hovedstaden/roedovre-kommune",
    "183": "region-hovedstaden/ishoej-kommune",
    "185": "region-hovedstaden/taarnby-kommune",
    "187": "region-hovedstaden/vallensbaek-kommune",
    "190": "region-hovedstaden/furesoe-kommune",
    "201": "region-hovedstaden/alleroed-kommune",
    "210": "region-hovedstaden/fredensborg-kommune",
    "217": "region-hovedstaden/helsingoer-kommune",
    "219": "region-hovedstaden/hilleroed-kommune",
    "223": "region-hovedstaden/hoersholm-kommune",
    "230": "region-hovedstaden/rudersdal-kommune",
    "240": "region-hovedstaden/egedal-kommune",
    "250": "region-hovedstaden/frederikssund-kommune",
    "253": "region-sjaelland/greve-kommune",
    "259": "region-sjaelland/koege-kommune",
    "260": "region-hovedstaden/halsnaes-kommune",
    "265": "region-sjaelland/roskilde-kommune",
    "269": "region-sjaelland/solroed-kommune",
    "270": "region-hovedstaden/gribskov-kommune",
    "306": "region-sjaelland/odsherred-kommune",
    "316": "region-sjaelland/holbaek-kommune",
    "320": "region-sjaelland/faxe-kommune",
    "326": "region-sjaelland/kalundborg-kommune",
    "329": "region-sjaelland/ringsted-kommune",
    "330": "region-sjaelland/slagelse-kommune",
    "336": "region-sjaelland/stevns-kommune",
    "340": "region-sjaelland/soroe-kommune",
    "350": "region-sjaelland/lejre-kommune",
    "360": "region-sjaelland/lolland-kommune",
    "370": "region-sjaelland/naestved-kommune",
    "376": "region-sjaelland/guldborgsund-kommune",
    "390": "region-sjaelland/vordingborg-kommune",
    "400": "region-hovedstaden/bornholm-kommune",
    "410": "region-syddanmark/middelfart-kommune",
    "420": "region-syddanmark/assens-kommune",
    "430": "region-syddanmark/faaborg-midtfyn-kommune",
    "440": "region-syddanmark/kerteminde-kommune",
    "450": "region-syddanmark/nyborg-kommune",
    "461": "region-syddanmark/odense-kommune",
    "479": "region-syddanmark/svendborg-kommune",
    "480": "region-syddanmark/nordfyns-kommune",
    "482": "region-syddanmark/langeland-kommune",
    "492": "region-syddanmark/aeroe-kommune",
    "510": "region-syddanmark/haderslev-kommune",
    "530": "region-syddanmark/billund-kommune",
    "540": "region-syddanmark/soenderborg-kommune",
    "550": "region-syddanmark/toender-kommune",
    "561": "region-syddanmark/esbjerg-kommune",
    "563": "region-syddanmark/fanoe-kommune",
    "573": "region-syddanmark/varde-kommune",
    "575": "region-syddanmark/vejen-kommune",
    "580": "region-syddanmark/aabenraa-kommune",
    "607": "region-syddanmark/fredericia-kommune",
    "615": "region-midtjylland/horsens-kommune",
    "621": "region-syddanmark/kolding-kommune",
    "630": "region-syddanmark/vejle-kommune",
    "657": "region-midtjylland/herning-kommune",
    "661": "region-midtjylland/holstebro-kommune",
    "665": "region-midtjylland/lemvig-kommune",
    "671": "region-midtjylland/struer-kommune",
    "706": "region-midtjylland/syddjurs-kommune",
    "707": "region-midtjylland/norddjurs-kommune",
    "710": "region-midtjylland/favrskov-kommune",
    "727": "region-midtjylland/odder-kommune",
    "730": "region-midtjylland/randers-kommune",
    "740": "region-midtjylland/silkeborg-kommune",
    "741": "region-midtjylland/samsoe-kommune",
    "746": "region-midtjylland/skanderborg-kommune",
    "751": "region-midtjylland/aarhus-kommune",
    "756": "region-midtjylland/ikast-brande-kommune",
    "760": "region-midtjylland/ringkoebing-skjern-kommune",
    "766": "region-midtjylland/hedensted-kommune",
    "773": "region-nordjylland/morsoe-kommune",
    "779": "region-midtjylland/skive-kommune",
    "787": "region-nordjylland/thisted-kommune",
    "791": "region-midtjylland/viborg-kommune",
    "810": "region-nordjylland/broenderslev-kommune",
    "813": "region-nordjylland/frederikshavn-kommune",
    "820": "region-nordjylland/vesthimmerlands-kommune",
    "825": "region-nordjylland/laesoe-kommune",
    "840": "region-nordjylland/rebild-kommune",
    "846": "region-nordjylland/mariagerfjord-kommune",
    "849": "region-nordjylland/jammerbugt-kommune",
    "851": "region-nordjylland/aalborg-kommune",
    "860": "region-nordjylland/hjoerring-kommune",
}
# In the middle of Copenhagen, a postcode is one street. Each block is one town: København K, København V and
# Frederiksberg C. So a street without a case of home has the town of its neighbours.
_ONE_TOWN = (range(1000, 1500), range(1500, 1800), range(1800, 2000))
_SITEMAP_LINK = re.compile(r"<loc>\s*https://home\.dk(/sitemaps/[^<\s]+)\s*</loc>")
_TOWN = re.compile(r"/til-salg/[^/<\s]+/((?:region-[^/<\s]+)/(?:[^/<\s]+-kommune)/([^/<\s]+))/")
_CASE_PLACE = re.compile(r"-(\d{4})-([a-z][a-z-]*)/sag-\d+/?$")


def parse_sitemap_index(text: str) -> list[str]:
    """The paths of the sitemaps that a sitemap lists."""
    paths = _SITEMAP_LINK.findall(text)
    if not paths:
        raise PageChanged("home's list of sitemaps", "a link to a sitemap")
    return paths


def parse_towns(text: str) -> dict[str, set[str]]:
    """The paths of each town. A town that crosses a border has one for each municipality."""
    towns = defaultdict(set)
    for path, town in _TOWN.findall(text):
        towns[town].add(path)
    if not towns:
        raise PageChanged("home's sitemap of towns", "a link to a town")
    return dict(towns)


def towns_of(postcode: str, case_links: Iterable[str]) -> set[str]:
    """The town of a postcode, from the links of home's own cases, which hold both."""
    block = next((one for one in _ONE_TOWN if int(postcode) in one), (int(postcode),))
    places = (match for link in case_links if (match := _CASE_PLACE.search(link)))
    return {match[2] for match in places if int(match[1]) in block}
