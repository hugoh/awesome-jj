"""Entry points: generate, check, export-site-data, discover, releases, stars, redirects,
discovery-report."""

from __future__ import annotations

import argparse
import asyncio
import sys
import traceback


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="awesome-jj")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("generate", help="Render README.md from data/entries.yaml")
    subparsers.add_parser(
        "check", help="Exit non-zero if README.md is out of sync with entries.yaml"
    )
    export_parser = subparsers.add_parser(
        "export-site-data", help="Write the per-page site context (JSON) the Astro site renders"
    )
    export_parser.add_argument(
        "output", nargs="?", help="JSON file to write (default: astro/src/data/site.json)"
    )
    subparsers.add_parser("discover", help="Sweep for new candidates and stale existing entries")
    subparsers.add_parser("releases", help="Check for new releases among listed repos")
    subparsers.add_parser("stars", help="Refresh star snapshot and report notable movers")
    subparsers.add_parser(
        "media", help="Sweep HN/Reddit/YouTube for popular new jj articles and videos"
    )
    redirects_parser = subparsers.add_parser(
        "redirects", help="Diff lychee's redirects against known/accepted ones"
    )
    redirects_parser.add_argument(
        "inputs", nargs="*", help="Files to check (default: the standard doc set)"
    )
    subparsers.add_parser(
        "discovery-report",
        help=(
            "Run discover+releases+stars+redirects, print the combined report. "
            "Exits 0 if something was found, 1 (like grep) if nothing was, 2 if a sweep crashed."
        ),
    )

    args = parser.parse_args(argv)

    if args.command == "generate":
        from awesome_jj_tools.generate import generate

        generate()
        return 0

    if args.command == "check":
        from awesome_jj_tools.generate import check

        if check():
            return 0
        print(
            "README.md or last-updated.json is out of sync with data/entries.yaml — "
            "run `awesome-jj generate`.",
            file=sys.stderr,
        )
        return 1

    if args.command == "export-site-data":
        from pathlib import Path

        from awesome_jj_tools.site import DEFAULT_SITE_DATA_PATH, export_site_data

        export_site_data(Path(args.output) if args.output else DEFAULT_SITE_DATA_PATH)
        return 0

    if args.command in ("discover", "releases", "stars", "media"):
        import importlib

        run = importlib.import_module(f"awesome_jj_tools.{args.command}").run
        report, _has_findings = asyncio.run(run())
        print(report)
        return 0

    if args.command == "redirects":
        from awesome_jj_tools.redirects import run

        report, _has_findings = run(args.inputs or None)
        print(report)
        return 0

    if args.command == "discovery-report":
        try:
            return asyncio.run(_discovery_report())
        except Exception:
            traceback.print_exc()
            return 2

    return 1


async def _discovery_report() -> int:
    from asyncgh import GitHubClient

    from awesome_jj_tools.discover import fetch_repo_infos
    from awesome_jj_tools.discover import run as discover_run
    from awesome_jj_tools.entries import github_repos, load_entries
    from awesome_jj_tools.media import run as media_run
    from awesome_jj_tools.redirects import run as redirects_run
    from awesome_jj_tools.releases import run as releases_run
    from awesome_jj_tools.stars import run as stars_run

    async with GitHubClient() as github:
        repo_infos = await fetch_repo_infos(github, github_repos(load_entries()))

    discover_text, discover_found = await discover_run(repo_infos=repo_infos)
    media_text, media_found = await media_run()
    releases_text, releases_found = await releases_run()
    stars_text, stars_found = await stars_run(repo_infos=repo_infos)
    redirects_text, redirects_found = redirects_run()

    print("\n\n".join([discover_text, media_text, releases_text, stars_text, redirects_text]))
    return (
        0
        if (discover_found or media_found or releases_found or stars_found or redirects_found)
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
