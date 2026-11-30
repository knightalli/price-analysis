import time
from datetime import datetime, timezone


class ReportBuilder:
    """Формирует отчет"""

    def __init__(self):
        self.report = {
            "generated_at": None,
            "status": "ok",
            "products": [],
            "unmatched": [],
            "warnings": [],
            "summary": {},
        }
        self._t0 = None

    def __enter__(self):
        self.report["generated_at"] = datetime.now(timezone.utc).isoformat()
        self._t0 = time.monotonic()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.report["summary"] = {
            "matched": len(self.report["products"]),
            "dumping": sum(1 for product in self.report["products"]
                           if product["status"] == "dumping"),
            "market_down": sum(1 for product in self.report["products"]
                               if product["status"] == "market_down"),
            "market_up": sum(1 for product in self.report["products"]
                             if product["status"] == "market_up"),
            "duration_ms": round((time.monotonic() - self._t0) * 1000),
        }
        if exc is not None:
            self.report["status"] = "error"
            self.report["error"] = str(exc)
        return False