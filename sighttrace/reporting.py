"""A small unified report model shared by every SightTrace tool."""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone

LEVELS = {"info": 0, "low": 1, "medium": 2, "high": 3}
_COLORS = {"info": "\033[36m", "low": "\033[32m", "medium": "\033[33m", "high": "\033[31m"}
_RESET = "\033[0m"


@dataclass
class Finding:
    level: str              # info | low | medium | high
    title: str
    detail: str = ""
    data: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.level not in LEVELS:
            self.level = "info"


@dataclass
class Report:
    tool: str
    target: str = ""
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    findings: list[Finding] = field(default_factory=list)
    summary: dict = field(default_factory=dict)

    def add(self, level: str, title: str, detail: str = "", **data) -> "Finding":
        f = Finding(level=level, title=title, detail=detail, data=data)
        self.findings.append(f)
        return f

    def highest(self) -> str:
        return max((f.level for f in self.findings), key=lambda l: LEVELS[l], default="info")

    def to_dict(self) -> dict:
        d = asdict(self)
        d["highest_level"] = self.highest()
        return d

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, default=str)

    def to_markdown(self) -> str:
        lines = [f"# SightTrace — {self.tool}", ""]
        if self.target:
            lines.append(f"**Target:** `{self.target}`  ")
        lines.append(f"**Run at:** {self.started_at}  ")
        lines.append(f"**Highest level:** {self.highest()}")
        lines.append("")
        if self.summary:
            lines.append("## Summary")
            for k, v in self.summary.items():
                lines.append(f"- **{k}:** {v}")
            lines.append("")
        lines.append("## Findings")
        if not self.findings:
            lines.append("_No findings._")
        for f in sorted(self.findings, key=lambda x: -LEVELS[x.level]):
            lines.append(f"### [{f.level.upper()}] {f.title}")
            if f.detail:
                lines.append(f.detail)
            for k, v in f.data.items():
                lines.append(f"- {k}: `{v}`")
            lines.append("")
        return "\n".join(lines)

    def print_console(self, use_color: bool = True) -> None:
        header = f"== SightTrace :: {self.tool}" + (f" :: {self.target}" if self.target else "")
        print(header)
        for k, v in self.summary.items():
            print(f"   {k}: {v}")
        for f in sorted(self.findings, key=lambda x: -LEVELS[x.level]):
            tag = f.level.upper().rjust(6)
            if use_color:
                tag = _COLORS.get(f.level, "") + tag + _RESET
            print(f" [{tag}] {f.title}")
            if f.detail:
                for line in f.detail.splitlines():
                    print(f"          {line}")
        print(f"   highest: {self.highest()}  -  {len(self.findings)} finding(s)")
