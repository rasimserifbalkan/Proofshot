"""When is a page "loaded" for evidence (decision 2026-09-29, measured in D1/D2).

The browser's own load event is not used: on heavy pages (live feeds, ads) it may never come (D1: bbc.com
did not fire it in 45 s). Instead: DOMContentLoaded + SESSIZLIK seconds without network events, with an
upper limit. Which condition ended the wait goes into the capture metadata and the report.

Pure state machine: the caller feeds events and the clock; nothing here waits or reads a clock.
"""

from dataclasses import dataclass

SESSIZLIK = 1.5    # s without network events
UST_SINIR = 45.0   # s, configurable per capture

SESSIZ = "sessiz"          # DOMContentLoaded and the network went quiet
UST_SINIRA_TAKILDI = "ust_sinir"  # limit reached: the page may not be fully loaded (said in the report)


@dataclass
class Yukleme:
    baslangic: float
    ust_sinir: float = UST_SINIR
    sessizlik: float = SESSIZLIK
    dom_hazir: bool = False
    son_ag: float = None

    def __post_init__(self):
        self.son_ag = self.baslangic

    def olay(self, yontem, simdi):
        """Feed one CDP event name at time `simdi`."""
        if yontem == "Page.domContentEventFired":
            self.dom_hazir = True
        if yontem.startswith("Network."):
            self.son_ag = simdi

    def bitti_mi(self, simdi):
        """None while waiting, else the end condition (SESSIZ or UST_SINIRA_TAKILDI)."""
        if self.dom_hazir and simdi - self.son_ag >= self.sessizlik:
            return SESSIZ
        if simdi - self.baslangic >= self.ust_sinir:
            return UST_SINIRA_TAKILDI
        return None
