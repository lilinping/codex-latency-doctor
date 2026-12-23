"""Choose a compatible next request from the local catalog. Never submit a turn."""
import json
import re
from datetime import datetime, timezone

from .incidents import classify

MODEL = re.compile(r"gpt-(\d{1,2})(?:\.(\d{1,2}))?-([a-z][a-z0-9-]{0,30})")


def route(home, error, model, effort, modalities=("text",), exclude=()):
    if classify(error) != "capacity" or "policy_capacity_unavailable" in error.lower():
        return {"status": "not_model_capacity"}
    source = MODEL.fullmatch(model)
    if not source or effort not in ("minimal", "low", "medium", "high", "xhigh", "max", "ultra", "persistent"):
        return {"status": "unknown_request"}
    try:
        path = home / "models_cache.json"
        if path.stat().st_size > 32 * 1024 * 1024:
            return {"status": "catalog_unavailable"}
        data = json.loads(path.read_bytes())
        age = datetime.now(timezone.utc) - datetime.fromisoformat(data["fetched_at"])
        if not 0 <= age.total_seconds() <= 86400:
            return {"status": "refresh_catalog"}
        models = {m["slug"]: m for m in data["models"]}
        original = models[model]
        choices = []
        for slug, item in models.items():
            match = MODEL.fullmatch(slug)
            if (not match or slug == model or slug in exclude or match[1] != source[1]
                    or item.get("visibility") != "list"
                    or effort not in [level["effort"] for level in item["supported_reasoning_levels"]]
                    or not set(modalities).issubset(item["input_modalities"])
                    or item["context_window"] < original["context_window"]):
                continue
            distance = abs(int(match[2] or 0) - int(source[2] or 0))
            choices.append((distance, match[3] != source[3], item.get("priority", 999), slug))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return {"status": "catalog_unavailable"}
    if not choices:
        return {"status": "no_compatible_model"}
    return {"status": "selected", "model": min(choices)[-1], "effort": effort,
            "modalities": list(modalities), "availability": "unverified", "applied": False}
