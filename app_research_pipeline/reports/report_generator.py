"""Generate Markdown and HTML daily reports."""
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..storage.models import Competitor, DailyReport, Opportunity, RawItem
from ..utils.logger import get_logger

logger = get_logger(__name__)

_TEMPLATES_DIR = Path(__file__).parent / "templates"


class ReportGenerator:
    def __init__(self, output_dir: str, llm_model: str = "local-vllm"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.llm_model = llm_model
        self._env = Environment(
            loader=FileSystemLoader(str(_TEMPLATES_DIR)),
            autoescape=select_autoescape(["html"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def generate(
        self,
        run_date: str,
        opportunities: list[Opportunity],
        competitors: list[Competitor],
        raw_items: list[RawItem],
        pain_points_count: int,
        market_analysis: dict[str, Any],
    ) -> DailyReport:
        # Source counts
        source_counts: dict[str, int] = {}
        for item in raw_items:
            source_counts[item.source.value] = (
                source_counts.get(item.source.value, 0) + 1
            )

        ctx = {
            "run_date": run_date,
            "generated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M"),
            "llm_model": self.llm_model,
            "opportunities": opportunities,
            "competitors": competitors,
            "market": market_analysis,
            "source_counts": source_counts,
            "stats": {
                "total_items": len(raw_items),
                "pain_points": pain_points_count,
                "opportunities": len(opportunities),
            },
        }

        md_path = self._write_markdown(run_date, ctx)
        html_path = self._write_html(run_date, md_path)

        report = DailyReport(
            run_date=run_date,
            total_items_collected=len(raw_items),
            total_pain_points=pain_points_count,
            total_opportunities=len(opportunities),
            top_opportunities=opportunities[:5],
            top_competitors_analyzed=competitors[:10],
            trending_categories=market_analysis.get("trending_categories", []),
            key_insights=market_analysis.get("key_insights", []),
            markdown_path=str(md_path),
            html_path=str(html_path),
        )

        logger.info("Report written → %s", md_path)
        return report

    def _write_markdown(self, run_date: str, ctx: dict) -> Path:
        tmpl = self._env.get_template("daily_report.md.j2")
        md = tmpl.render(**ctx)
        path = self.output_dir / f"report_{run_date}.md"
        path.write_text(md, encoding="utf-8")
        return path

    def _write_html(self, run_date: str, md_path: Path) -> Path:
        """Convert markdown to HTML if markdown lib is available, else copy raw."""
        html_path = self.output_dir / f"report_{run_date}.html"
        md_text = md_path.read_text(encoding="utf-8")
        try:
            import markdown as md_lib  # type: ignore
            body = md_lib.markdown(
                md_text,
                extensions=["tables", "fenced_code", "toc"],
            )
            html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>iOS App Report — {run_date}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            max-width: 960px; margin: 40px auto; padding: 0 20px;
            color: #1d1d1f; line-height: 1.6; }}
    h1 {{ color: #0071e3; }} h2 {{ color: #1d1d1f; border-bottom: 2px solid #e5e5e7; }}
    h3 {{ color: #333; }} blockquote {{ border-left: 4px solid #0071e3;
            padding-left: 16px; color: #555; font-style: italic; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #e5e5e7; padding: 8px 12px; }}
    th {{ background: #f5f5f7; }} code {{ background: #f5f5f7; padding: 2px 6px;
            border-radius: 4px; }} pre code {{ display: block; padding: 16px; }}
    .score-high {{ color: #30d158; font-weight: bold; }}
    .score-mid  {{ color: #ff9f0a; font-weight: bold; }}
    .score-low  {{ color: #ff453a; }}
  </style>
</head>
<body>
{body}
</body>
</html>"""
        except ImportError:
            html = f"<html><body><pre>{md_text}</pre></body></html>"

        html_path.write_text(html, encoding="utf-8")
        return html_path

    def print_summary(self, report: DailyReport):
        """Rich console summary."""
        try:
            from rich.console import Console
            from rich.table import Table
            from rich.panel import Panel

            console = Console()
            console.print(
                Panel(
                    f"[bold green]iOS App Research Pipeline — {report.run_date}[/]\n"
                    f"Items collected: {report.total_items_collected} | "
                    f"Pain points: {report.total_pain_points} | "
                    f"Opportunities: {report.total_opportunities}",
                    title="Daily Run Complete",
                )
            )

            table = Table(title="Top Opportunities", show_lines=True)
            table.add_column("#", style="dim", width=3)
            table.add_column("App Concept", style="bold cyan")
            table.add_column("Category")
            table.add_column("Score", justify="center")
            table.add_column("Model")
            table.add_column("Revenue Potential")

            for i, opp in enumerate(report.top_opportunities, 1):
                score_str = f"{opp.overall_score:.1f}"
                color = (
                    "green" if opp.overall_score >= 7
                    else "yellow" if opp.overall_score >= 5.5
                    else "red"
                )
                table.add_row(
                    str(i),
                    opp.title,
                    opp.category,
                    f"[{color}]{score_str}[/]",
                    opp.recommended_model,
                    opp.revenue_potential or "—",
                )

            console.print(table)
            console.print(f"\n[dim]Reports saved to:[/] {report.markdown_path}")
        except ImportError:
            print(f"\n=== iOS App Research — {report.run_date} ===")
            print(f"Collected: {report.total_items_collected} items")
            print(f"Opportunities found: {report.total_opportunities}")
            for i, opp in enumerate(report.top_opportunities, 1):
                print(f"  {i}. {opp.title} — Score: {opp.overall_score:.1f}")
            print(f"\nReport: {report.markdown_path}\n")
