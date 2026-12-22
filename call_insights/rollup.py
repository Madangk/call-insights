"""Roll call-level extractions up into deal-level health, risks and themes."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, List

from .extract import Call
from .schema import ELEMENTS, normalise_competitor


@dataclass
class Deal:
    name: str
    calls: List[Call] = field(default_factory=list)
    extractions: List[Dict] = field(default_factory=list)

    @property
    def latest(self) -> Dict:
        return self.extractions[-1]

    def totals(self) -> List[int]:
        return [sum(x["meddpicc"][e]["score"] for e in ELEMENTS) for x in self.extractions]

    @property
    def status(self) -> str:
        t = self.totals()[-1]
        return "Strong" if t >= 17 else "Developing" if t >= 10 else "Early or at risk"

    def risks(self) -> List[str]:
        """Rules applied on top of what the model flagged, so the same deal always gets the same checks."""
        x, m = self.latest, self.latest["meddpicc"]
        out = []
        if len(self.calls) >= 2 and m["economic_buyer"]["score"] <= 1:
            out.append(f"No access to the economic buyer after {len(self.calls)} calls")
        if not any(n.get("due") for n in x["next_steps"]):
            out.append("No next step with an agreed date")
        if m["paper_process"]["score"] <= 1:
            out.append("Paper process (security, legal, procurement) not mapped")
        if m["champion"]["score"] <= 1:
            out.append("No confirmed champion")
        if x["buyer_sentiment"] == "negative":
            out.append("Buyer sentiment is negative")
        if len(self.extractions) >= 2:
            before = {normalise_competitor(c) for c in self.extractions[-2]["competitors"]}
            new = [c for c in self.latest["competitors"] if normalise_competitor(c) not in before]
            if new:
                out.append(f"New competitor in the latest call: {', '.join(new)}")
            delta = self.totals()[-1] - self.totals()[-2]
            if delta < 0:
                out.append(f"MEDDPICC score fell by {-delta} since the last call")
        return out


def build_deals(calls: List[Call], extractions: Dict[str, Dict]) -> List[Deal]:
    deals: Dict[str, Deal] = {}
    for c in calls:  # calls are already sorted by deal and date
        d = deals.setdefault(c.deal, Deal(c.deal))
        d.calls.append(c)
        d.extractions.append(extractions[c.id])
    return sorted(deals.values(), key=lambda d: (-len(d.risks()), d.name))


def themes(deals: List[Deal]) -> Dict[str, Counter]:
    obj, comp = Counter(), Counter()
    for d in deals:
        for x in d.extractions:
            obj.update(o["category"] for o in x["objections"])
        comp.update({normalise_competitor(c) for x in d.extractions for c in x["competitors"]})  # once per deal
    return {"objections": obj, "competitors": comp}
