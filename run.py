from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

from kryl.config import AppConfig, create_default_config_interactively, load_config
from kryl.pipeline import Pipeline


def configure_console_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the KRYL daily intelligence brief.")
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml")
    parser.add_argument("--dry-run", action="store_true", help="Render brief and print summary without sending email")
    parser.add_argument("--dev-mode", action="store_true", help="Use local cache instead of making Apify API calls")
    parser.add_argument("--setup", action="store_true", help="Create a starter config.yaml interactively")
    return parser.parse_args()


def main() -> int:
    configure_console_encoding()
    args = parse_args()
    load_dotenv()

    config_path = Path(args.config)
    if args.setup:
        create_default_config_interactively(config_path)
        print(f"Wrote starter config to {config_path}")
        return 0

    config: AppConfig = load_config(config_path)
    if args.dev_mode:
        config.settings.dev_mode = True
    
    output = Pipeline(config).run(dry_run=args.dry_run)

    print(f"KRYL brief: {len(output.signals)} signals, {len(output.hype_topics)} Hype Radar topics")
    print(f"HTML: {output.html_path}")
    if args.dry_run:
        for item in output.signals:
            print(f"- {item.section.upper()} [{item.confidence:.2f}] {item.title} ({item.platform})")
            print(f"  Takeaway: {item.reader_takeaway or item.action_angle}")
        for topic in output.hype_topics:
            print(f"- HYPE RADAR [{topic.status}] {topic.title}")
            print(f"  Creator angle: {topic.creator_angle}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
