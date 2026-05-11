from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .epw import (
    day_summary,
    extract_epw_summary,
    load_epw,
    merge_epw_into_building_summary,
    similar_weather_days,
)
from .loader import load_epjson
from .summary import (
    build_compact_summary,
    build_llm_summary,
    build_zones_summary,
    extract_building_summary,
    filter_summary_for_zone,
    list_zone_names,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Extract EnergyPlus epJSON building and EPW weather features.")
    parser.add_argument("input_epjson", nargs="?", help="Input EnergyPlus epJSON path")
    parser.add_argument("--epw", help="Input EnergyPlus EPW weather path")
    parser.add_argument("--epw-date", help="Show EPW daily weather summary for MM-DD or YYYY-MM-DD.")
    parser.add_argument("--similar-date", help="Use an EPW date as target for similar weather day search.")
    parser.add_argument("--top-k", type=int, default=5, help="Number of similar weather days to return.")
    parser.add_argument("--dry-bulb-c", type=float, help="Target average dry bulb temperature for similar-day search.")
    parser.add_argument("--illuminance-lux", type=float, help="Target average global horizontal illuminance for similar-day search.")
    parser.add_argument("--wind-direction-deg", type=float, help="Target prevailing wind direction for similar-day search.")
    parser.add_argument("--wind-speed-m-s", type=float, help="Target average wind speed for similar-day search.")
    parser.add_argument("--relative-humidity-pct", type=float, help="Target average relative humidity for similar-day search.")
    parser.add_argument("-o", "--output", help="Output building_feature_summary.json path. Writes to stdout when omitted.")
    parser.add_argument("--only-zone", action="store_true", help="Print zone names as plaintext, one per line.")
    parser.add_argument("-zone", "--zone", dest="zone", help="Show global summary plus the selected zone only.")
    output_mode = parser.add_mutually_exclusive_group()
    output_mode.add_argument("--llm", action="store_true", help="Print compact global LLM feature payload.")
    output_mode.add_argument("--compact", action="store_true", help="Print compact global summary plus compact zone records.")
    output_mode.add_argument("--zones-summary", action="store_true", help="Print aggregate zone statistics only.")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output")
    parser.add_argument("--debug", action="store_true", help="Print extraction warnings")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.input_epjson and not args.epw:
        print("Either input_epjson or --epw is required.", file=sys.stderr)
        return 2
    epw = None
    epw_summary = None
    if args.epw:
        epw = load_epw(args.epw)
        epw_summary = extract_epw_summary(epw)
    if args.epw_date or args.similar_date or _has_similar_targets(args):
        if not epw:
            print("--epw is required for EPW date and similar-day options.", file=sys.stderr)
            return 2
        try:
            summary = _build_epw_query_output(args, epw, epw_summary)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        return _write_output(summary, args)
    if not args.input_epjson:
        return _write_output(epw_summary, args)
    model = load_epjson(args.input_epjson)
    summary = extract_building_summary(model)
    if epw_summary:
        summary = merge_epw_into_building_summary(summary, epw_summary)
    if args.only_zone:
        output_text = "\n".join(list_zone_names(summary))
        if args.output:
            Path(args.output).write_text(output_text + ("\n" if output_text else ""), encoding="utf-8")
        else:
            print(output_text)
        return 0
    if args.zone:
        try:
            summary = filter_summary_for_zone(summary, args.zone)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
    if args.llm:
        summary = build_llm_summary(summary)
    elif args.compact:
        summary = build_compact_summary(summary)
    elif args.zones_summary:
        summary = build_zones_summary(summary)
    return _write_output(summary, args)


def _write_output(summary: dict, args: argparse.Namespace) -> int:
    output_text = json.dumps(summary, indent=2 if args.pretty else None, ensure_ascii=False)
    if args.output:
        output = Path(args.output)
        output.write_text(output_text, encoding="utf-8")
    else:
        print(output_text)
    if args.debug:
        for warning in summary.get("warnings", []):
            print(f"warning: {warning}", file=sys.stderr)
    return 0


def _has_similar_targets(args: argparse.Namespace) -> bool:
    return any(
        value is not None
        for value in [
            args.dry_bulb_c,
            args.illuminance_lux,
            args.wind_direction_deg,
            args.wind_speed_m_s,
            args.relative_humidity_pct,
        ]
    )


def _build_epw_query_output(args: argparse.Namespace, epw: dict, epw_summary: dict | None) -> dict:
    output = {"weather": epw_summary}
    if args.epw_date:
        output["day"] = day_summary(epw, args.epw_date)
    if args.similar_date or _has_similar_targets(args):
        output["similar_days"] = similar_weather_days(
            epw,
            target_date=args.similar_date,
            top_k=args.top_k,
            dry_bulb_c=args.dry_bulb_c,
            illuminance_lux=args.illuminance_lux,
            wind_direction_deg=args.wind_direction_deg,
            wind_speed_m_s=args.wind_speed_m_s,
            relative_humidity_pct=args.relative_humidity_pct,
        )
    return output


if __name__ == "__main__":
    raise SystemExit(main())
