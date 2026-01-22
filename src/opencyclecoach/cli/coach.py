"""Main CLI orchestrator for the training coach."""

import click


@click.command()
@click.option(
    "--profile",
    type=str,
    help="Profile name to load from data/profiles/",
)
def main(profile: str | None) -> None:
    """OpenCycleCoach - AI-powered cycling training plan generator."""
    click.echo("OpenCycleCoach CLI - Coming soon!")
    if profile:
        click.echo(f"Profile: {profile}")


if __name__ == "__main__":
    main()
