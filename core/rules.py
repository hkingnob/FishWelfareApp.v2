from __future__ import annotations

import functools
from dataclasses import dataclass
from typing import Optional, Dict, Any, List, Tuple

import yaml


@dataclass
class Band:
    label: str
    min: Optional[float]
    min_inclusive: bool
    max: Optional[float]
    max_inclusive: bool
    action: str
    when: Optional[str] = None  # e.g., "morning" or "evening" for DO

    def matches(self, value: float, when: Optional[str] = None) -> bool:
        # If band is time-specific, require match
        if self.when and when and self.when != when:
            return False
        if self.min is not None:
            if self.min_inclusive:
                if value < self.min:
                    return False
            else:
                if value <= self.min:
                    return False
        if self.max is not None:
            if self.max_inclusive:
                if value > self.max:
                    return False
            else:
                if value >= self.max:
                    return False
        return True


class CARules:
    def __init__(self, data: Dict[str, Any]) -> None:
        self.data = data
        self.meta = data.get("meta", {})
        self.units = data.get("units", {})
        self.validation = data.get("validation", {})
        self.rules = data.get("rules", {})
        self._validate_schema()

        # Pre-compile bands
        self._ph_bands: List[Band] = []
        for b in self.rules.get("ph", {}).get("bands", []):
            self._ph_bands.append(Band(
                label=b.get("label", ""),
                min=b.get("min", None),
                min_inclusive=bool(b.get("min_inclusive", True)),
                max=b.get("max", None),
                max_inclusive=bool(b.get("max_inclusive", True)),
                action=b.get("action", "").strip(),
            ))
        self._do_bands: List[Band] = []
        for b in self.rules.get("do", {}).get("bands", []):
            self._do_bands.append(Band(
                label=b.get("label", ""),
                min=b.get("min", None),
                min_inclusive=bool(b.get("min_inclusive", True)),
                max=b.get("max", None),
                max_inclusive=bool(b.get("max_inclusive", True)),
                action=b.get("action", "").strip(),
                when=b.get("when"),
            ))
        self._ammonia_bands: List[Band] = []
        for b in self.rules.get("ammonia", {}).get("bands", []):
            self._ammonia_bands.append(Band(
                label=b.get("label", ""),
                min=b.get("min", None),
                min_inclusive=bool(b.get("min_inclusive", True)),
                max=b.get("max", None),
                max_inclusive=bool(b.get("max_inclusive", True)),
                action=b.get("action", "").strip(),
                when=b.get("when"),
            ))

    def _validate_schema(self) -> None:
        if "rules" not in self.data or "ph" not in self.data["rules"]:
            raise ValueError("rules.ph is required in ca_rules.yaml")
        if "validation" not in self.data or "ph" not in self.data["validation"]:
            raise ValueError("validation.ph is required in ca_rules.yaml")
        for band in self.data["rules"]["ph"].get("bands", []):
            if "action" not in band:
                raise ValueError("Each pH band must include an 'action' field.")
        # DO is optional but if present ensure structure
        if "do" in self.data.get("rules", {}):
            for band in self.data["rules"]["do"].get("bands", []):
                if "action" not in band:
                    raise ValueError("Each DO band must include an 'action' field.")
        if "ammonia" in self.data.get("rules", {}):
            for band in self.data["rules"]["ammonia"].get("bands", []):
                if "action" not in band:
                    raise ValueError("Each Ammonia band must include an 'action' field.")

    def _validate_ph_value(self, value: float) -> None:
        phv = self.validation.get("ph", {})
        min_v = phv.get("min", 0.0)
        max_v = phv.get("max", 14.0)
        if value is None:
            raise ValueError("pH value is required.")
        if value < min_v or value > max_v:
            raise ValueError(f"Unrealistic pH value: {value}. Expected between {min_v} and {max_v}.")

    def _validate_do_value(self, value: float) -> None:
        dov = self.validation.get("do", {})
        min_v = dov.get("min", 0.0)
        max_v = dov.get("max", 20.0)
        if value is None:
            raise ValueError("DO value is required.")
        if value < min_v or value > max_v:
            raise ValueError(f"Unrealistic DO value: {value}. Expected between {min_v} and {max_v} mg/L.")

    def _validate_ammonia_value(self, value: float) -> None:
        av = self.validation.get("ammonia", {})
        min_v = av.get("min", 0.0)
        max_v = av.get("max", 5.0)
        if value is None:
            raise ValueError("Ammonia value is required.")
        if value < min_v or value > max_v:
            raise ValueError(f"Unrealistic Ammonia value: {value}. Expected between {min_v} and {max_v} mg/L.")

    def advise_ph(self, ph: float) -> Dict[str, Any]:
        self._validate_ph_value(ph)
        for band in self._ph_bands:
            if band.matches(ph):
                return {
                    "parameter": "pH",
                    "input_value": ph,
                    "unit": self.units.get("ph", "pH units"),
                    "band": band.label,
                    "action": band.action,
                    "source": {
                        "title": self.meta.get("source_title", ""),
                        "version": self.meta.get("version", ""),
                        "file_hint": self.meta.get("source_file_hint", ""),
                        "species_scope": self.meta.get("species_scope", ""),
                        "parameter_scope": self.meta.get("parameter_scope", ""),
                    },
                }
        # If no band matched, raise a controlled error rather than guessing
        raise ValueError(f"No corrective action band matched for pH={ph}. Please check ca_rules.yaml.")

    def advise_do(self, do_value: float, when: Optional[str]) -> Dict[str, Any]:
        self._validate_do_value(do_value)
        # Normalize when
        w = (when or "").strip().lower() or None
        for band in self._do_bands:
            if band.matches(do_value, when=w):
                return {
                    "parameter": "DO",
                    "input_value": do_value,
                    "unit": self.units.get("do", "mg/L"),
                    "band": band.label,
                    "action": band.action,
                    "source": {
                        "title": self.meta.get("source_title", ""),
                        "version": self.meta.get("version", ""),
                        "file_hint": self.meta.get("source_file_hint", ""),
                        "species_scope": self.meta.get("species_scope", ""),
                        "parameter_scope": self.meta.get("parameter_scope", ""),
                    },
                }
        # If no time-specific band matched, try without when (fallback)
        for band in self._do_bands:
            if band.matches(do_value, when=None):
                return {
                    "parameter": "DO",
                    "input_value": do_value,
                    "unit": self.units.get("do", "mg/L"),
                    "band": band.label,
                    "action": band.action,
                    "source": {
                        "title": self.meta.get("source_title", ""),
                        "version": self.meta.get("version", ""),
                        "file_hint": self.meta.get("source_file_hint", ""),
                        "species_scope": self.meta.get("species_scope", ""),
                        "parameter_scope": self.meta.get("parameter_scope", ""),
                    },
                }
        raise ValueError(f"No corrective action band matched for DO={do_value} (when={w}). Please check ca_rules.yaml.")

    def advise_ammonia(self, nh3: float) -> Dict[str, Any]:
        self._validate_ammonia_value(nh3)
        for band in self._ammonia_bands:
            if band.matches(nh3):
                return {
                    "parameter": "Ammonia",
                    "input_value": nh3,
                    "unit": self.units.get("ammonia", "mg/L"),
                    "band": band.label,
                    "action": band.action,
                    "source": {
                        "title": self.meta.get("source_title", ""),
                        "version": self.meta.get("version", ""),
                        "file_hint": self.meta.get("source_file_hint", ""),
                        "species_scope": self.meta.get("species_scope", ""),
                        "parameter_scope": self.meta.get("parameter_scope", ""),
                    },
                }
        raise ValueError(f"No corrective action band matched for Ammonia={nh3}. Please check ca_rules.yaml.")

    def advise(self, ph: Optional[float] = None, do: Optional[float] = None, time_of_day: Optional[str] = None, ammonia: Optional[float] = None) -> Dict[str, Any]:
        parts: List[str] = []
        actions: List[str] = []
        inputs: Dict[str, Any] = {}

        src = {
            "title": self.meta.get("source_title", ""),
            "version": self.meta.get("version", ""),
            "file_hint": self.meta.get("source_file_hint", ""),
            "species_scope": self.meta.get("species_scope", ""),
            "parameter_scope": self.meta.get("parameter_scope", ""),
        }

        if ph is not None:
            ph_res = self.advise_ph(ph)
            parts.append(f"pH: {ph_res['band']}")
            actions.append("### pH\n" + ph_res["action"])  # keep markdown/bullets as-is
            inputs["ph"] = ph

        if do is not None:
            do_res = self.advise_do(do, time_of_day)
            suffix = ""
            if time_of_day:
                suffix = f" ({time_of_day.lower()})"
            parts.append(f"DO{suffix}: {do_res['band']}")
            actions.append("### DO\n" + do_res["action"])  # keep markdown/bullets as-is
            inputs["do"] = do
            if time_of_day:
                inputs["time_of_day"] = time_of_day

        if ammonia is not None:
            nh3_res = self.advise_ammonia(ammonia)
            parts.append(f"Ammonia: {nh3_res['band']}")
            actions.append("### Ammonia\n" + nh3_res["action"])
            inputs["ammonia"] = ammonia

        if not parts:
            raise ValueError("No inputs provided. Provide at least one of: ph, do, ammonia.")

        # Compose final band string and actions
        band_summary = "; ".join(parts)
        action_text = "\n\n".join(actions).strip()

        return {
            "band": band_summary,
            "action": action_text,
            "source": src,
            "input_values": inputs,
        }

    @staticmethod
    @functools.lru_cache(maxsize=1)
    def from_file(path: str) -> "CARules":
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return CARules(data)
