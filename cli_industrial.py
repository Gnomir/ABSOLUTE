#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. — Industrial Module CLI Utility
RealityForge Ω-7 MAXIMA

Usage:
    python cli_industrial.py pharma screen --compounds compounds.json
    python cli_industrial.py logistics route --locations locations.json
    python cli_industrial.py finance fraud --transactions transactions.json
    python cli_industrial.py government budget --departments departments.json
    python cli_industrial.py defense threat --events events.json

Author: Inventor Mironov Mykhailo Viktorovych
Mission: 60% of revenue → Come Back Alive Foundation (Ukrainian Armed Forces)
"""

import os
import sys
import json
import time
import typer
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any, Union
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box
from rich.markdown import Markdown
from rich.text import Text
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('cli_industrial.log', mode='a')
    ]
)
logger = logging.getLogger(__name__)

console = Console()

# ── Typer app hierarchy ────────────────────────────────────────────────────────
app = typer.Typer(
    name="industrial",
    help="A.B.S.O.L.U.T.E. Industrial Module CLI Utility",
    add_completion=False,
    rich_markup_mode="rich",
    invoke_without_command=True,
)

pharma_app = typer.Typer(help="Pharma module commands")
logistics_app = typer.Typer(help="Logistics module commands")
finance_app = typer.Typer(help="Finance module commands")
government_app = typer.Typer(help="Government module commands")
defense_app = typer.Typer(help="Defense module commands")
climate_app = typer.Typer(help="Climate module commands")

app.add_typer(pharma_app, name="pharma")
app.add_typer(logistics_app, name="logistics")
app.add_typer(finance_app, name="finance")
app.add_typer(government_app, name="government")
app.add_typer(defense_app, name="defense")
app.add_typer(climate_app, name="climate")

# ── Configuration ─────────────────────────────────────────────────────────────
CONFIG = {
    "api_base_url": os.getenv("ABSOLUTE_API_URL", "http://localhost:8000"),
    "license_key": os.getenv("ABSOLUTE_LICENSE_KEY", "UNLIMITED-TEST-KEY-DEV"),
    "timeout": int(os.getenv("ABSOLUTE_TIMEOUT", "30")),
    "max_retries": int(os.getenv("ABSOLUTE_MAX_RETRIES", "3")),
}

# ── Helper functions ─────────────────────────────────────────────────────────


def _get_api_url(endpoint: str) -> str:
    """Build API URL from endpoint."""
    return f"{CONFIG['api_base_url']}{endpoint}"


def _api_call(method: str, endpoint: str, body: Optional[Dict] = None,
              headers: Optional[Dict] = None, timeout: Optional[int] = None) -> Dict[str, Any]:
    """Make API call to A.B.S.O.L.U.T.E. server with retry logic."""
    import requests
    import time

    # Use configured timeout or default
    timeout_val = timeout if timeout is not None else CONFIG['timeout']

    # Default headers
    default_headers = {
        "Content-Type": "application/json",
        "X-License-Key": CONFIG['license_key']
    }
    if headers:
        default_headers.update(headers)

    url = _get_api_url(endpoint)

    # Retry logic
    last_exception = None
    for attempt in range(CONFIG['max_retries'] + 1):
        try:
            if method.upper() == "GET":
                r = requests.get(url, headers=default_headers,
                                 timeout=timeout_val)
            elif method.upper() == "POST":
                r = requests.post(
                    url, json=body, headers=default_headers, timeout=timeout_val)
            else:
                raise ValueError(f"Unsupported method: {method}")

            # Handle HTTP status codes
            if r.status_code == 200:
                try:
                    return r.json()
                except ValueError as e:
                    raise Exception(
                        f"Invalid JSON response: {e}. Response text: {r.text[:200]}")
            elif r.status_code in [400, 401, 403, 422]:
                # Client errors
                try:
                    error_data = r.json()
                    error_msg = error_data.get("detail", r.text)
                except ValueError:
                    error_msg = r.text
                raise Exception(f"API Error {r.status_code}: {error_msg}")
            elif r.status_code >= 500:
                # Server errors
                try:
                    error_data = r.json()
                    error_msg = error_data.get("detail", r.text)
                except ValueError:
                    error_msg = r.text
                raise Exception(f"Server Error {r.status_code}: {error_msg}")
            else:
                # Other HTTP errors
                raise Exception(f"HTTP Error {r.status_code}: {r.text}")

        except requests.exceptions.Timeout:
            last_exception = f"Request timeout ({timeout_val}s): {url}"
        except requests.exceptions.ConnectionError:
            last_exception = f"Connection failed: {url}. Check if A.B.S.O.L.U.T.E. server is running at {CONFIG['api_base_url']}"
        except requests.exceptions.RequestException as e:
            last_exception = f"Network Error: {e}"

        # Wait before retry (exponential backoff)
        if attempt < CONFIG['max_retries']:
            wait_time = min(2 ** attempt, 10)  # max 10 seconds
            logger.info(
                f"Attempt {attempt + 1} failed: {last_exception}. Retrying in {wait_time}s...")
            time.sleep(wait_time)

    # All retries failed
    raise Exception(
        f"All {CONFIG['max_retries'] + 1} attempts failed: {last_exception}")


def _print_result(result: Dict[str, Any], title: str):
    """Print API result in formatted table."""
    tbl = Table(title=title, box=box.ROUNDED)
    tbl.add_column("Key", style="cyan", min_width=20)
    tbl.add_column("Value", style="green")

    for key, value in result.items():
        if isinstance(value, (dict, list)):
            tbl.add_row(str(key), f"[dim]{type(value).__name__}[/dim]")
        else:
            tbl.add_row(str(key), str(value))

    console.print(tbl)


def _print_capabilities(capabilities: Dict[str, Any]):
    """Print module capabilities in formatted table."""
    tbl = Table(title="Module Capabilities", box=box.ROUNDED)
    tbl.add_column("Endpoint", style="cyan")
    tbl.add_column("Name", style="yellow")
    tbl.add_column("Description", style="green")

    for cap in capabilities.get("capabilities", []):
        tbl.add_row(
            cap.get("endpoint", "N/A"),
            cap.get("name", "N/A"),
            cap.get("description", "N/A")[:50] +
            ("..." if len(cap.get("description", "")) > 50 else "")
        )

    console.print(tbl)

    # Print engine info
    engines = capabilities.get("engines", {})
    if engines:
        console.print(Panel(f"\n[bold]Engine Architecture:[/bold]\n" +
                            "\n".join(
                                [f"• {info['name']} ({info['qubit_range']})" for info in engines.values()]),
                      border_style="cyan"))


def _validate_json_file(file_path: Path, expected_keys: Optional[List[str]] = None) -> Dict[str, Any]:
    """Validate and load JSON file with comprehensive error handling."""
    try:
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        content = file_path.read_text()
        data = json.loads(content)

        if not isinstance(data, (list, dict)):
            raise ValueError(
                f"JSON file must contain a JSON object or array, got {type(data).__name__}")

        # Validate expected keys if provided
        if expected_keys and isinstance(data, dict):
            missing_keys = [key for key in expected_keys if key not in data]
            if missing_keys:
                raise ValueError(
                    f"Missing required keys in JSON: {missing_keys}")

        return data

    except json.JSONDecodeError as e:
        raise ValueError(
            f"Invalid JSON in {file_path}: {e} at line {e.lineno}, column {e.colno}")
    except Exception as e:
        raise ValueError(f"Error reading {file_path}: {e}")


def _format_duration(seconds: float) -> str:
    """Format duration for display."""
    if seconds < 1:
        return f"{seconds * 1000:.1f}ms"
    return f"{seconds:.3f}s"

# ── Pharma Module Commands ─────────────────────────────────────────────────────


@pharma_app.command()
def capabilities():
    """Show pharma module capabilities."""
    try:
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Fetching capabilities...", total=None)
            result = _api_call("GET", "/api/v1/pharma/capabilities")
            progress.update(task, completed=True)

        _print_capabilities(result)

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Capabilities fetch failed: {e}")
        raise typer.Exit(1)


@pharma_app.command()
def screen(
    compounds: Path = typer.Option(..., "--compounds",
                                   help="JSON file with compound list"),
    target_protein: str = typer.Option(
        "EGFR", "--target", help="Target protein name"),
    binding_threshold_kcal: float = typer.Option(
        -10.0, "--threshold", help="Binding threshold in kcal/mol"),
):
    """Run virtual drug screening on compound library."""
    try:
        # Validate and load compounds
        compounds_data = _validate_json_file(compounds)

        if not isinstance(compounds_data, list):
            raise ValueError(
                "Compounds JSON must be an array of compound objects")

        console.print(Panel(f"[bold cyan]Virtual Drug Screening[/bold cyan]\n" +
                            f"Compounds: {len(compounds_data)}\n" +
                            f"Target: {target_protein}\n" +
                            f"Threshold: {binding_threshold_kcal} kcal/mol",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task("[cyan]Running screening...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/pharma/screen",
                {
                    "compounds": compounds_data,
                    "target_protein": target_protein,
                    "binding_threshold_kcal": binding_threshold_kcal
                }
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Screening Results")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Screening failed: {e}")
        raise typer.Exit(1)


@pharma_app.command()
def fold(
    sequence: str = typer.Argument(...,
                                   help="Protein sequence (e.g., MKTAYIAKQRQISFVKSHFSRQ)"),
    ph: float = typer.Option(7.4, "--ph", help="pH value"),
    temperature_k: float = typer.Option(
        310.0, "--temp", help="Temperature in Kelvin"),
    include_dynamics: bool = typer.Option(
        False, "--dynamics", help="Include molecular dynamics simulation"),
):
    """Run protein folding simulation."""
    try:
        if len(sequence) < 10:
            console.print(
                f"[bold yellow]⚠ Warning:[/bold yellow] Protein sequence is very short ({len(sequence)} residues). Minimum recommended: 10.")

        console.print(Panel(f"[bold cyan]Protein Folding[/bold cyan]\n" +
                            f"Sequence length: {len(sequence)} residues\n" +
                            f"pH: {ph}, Temperature: {temperature_k}K\n" +
                            f"Dynamics: {'Yes' if include_dynamics else 'No'}",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task("[cyan]Running folding...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/pharma/fold",
                {
                    "sequence": sequence,
                    "ph": ph,
                    "temperature_k": temperature_k,
                    "include_dynamics": include_dynamics
                }
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Folding Results")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Folding failed: {e}")
        raise typer.Exit(1)


@pharma_app.command()
def vqe(
    molecule: str = typer.Argument(...,
                                   help="Molecule formula (e.g., H2, LiH, H2O)"),
    basis_set: str = typer.Option(
        "sto-3g", "--basis", help="Basis set: sto-3g | 6-31g | cc-pvdz"),
    max_iterations: int = typer.Option(
        100, "--max-iters", help="Maximum iterations"),
):
    """Run Variational Quantum Eigensolver for molecular energy calculation."""
    try:
        console.print(Panel(f"[bold cyan]VQE Simulation[/bold cyan]\n" +
                            f"Molecule: {molecule}\n" +
                            f"Basis Set: {basis_set}\n" +
                            f"Max Iterations: {max_iterations}",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task("[cyan]Running VQE...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/pharma/vqe",
                {
                    "molecule": molecule,
                    "basis_set": basis_set,
                    "max_iterations": max_iterations
                }
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "VQE Results")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"VQE failed: {e}")
        raise typer.Exit(1)

# ── Logistics Module Commands ──────────────────────────────────────────────────


@logistics_app.command()
def capabilities():
    """Show logistics module capabilities."""
    try:
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Fetching capabilities...", total=None)
            result = _api_call("GET", "/api/v1/logistics/capabilities")
            progress.update(task, completed=True)

        _print_capabilities(result)

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Logistics capabilities fetch failed: {e}")
        raise typer.Exit(1)


@logistics_app.command()
def route(
    locations: Path = typer.Option(..., "--locations",
                                   help="JSON file with location coordinates"),
    vehicles: int = typer.Option(10, "--vehicles", help="Number of vehicles"),
    max_stops_per_vehicle: Optional[int] = typer.Option(
        None, "--max-stops", help="Maximum stops per vehicle"),
    optimize_for: str = typer.Option(
        "balanced", "--optimize", help="Optimization target: time | fuel | balanced"),
):
    """Optimize vehicle routing for delivery points."""
    try:
        # Validate optimize_for parameter
        if optimize_for not in ["time", "fuel", "balanced"]:
            console.print(
                f"[bold red]✗ Error:[/bold red] optimize_for must be one of: time, fuel, balanced (got '{optimize_for}')")
            raise typer.Exit(1)

        # Validate and load locations
        locations_data = _validate_json_file(
            locations, expected_keys=["lat", "lon"])

        if not isinstance(locations_data, list):
            raise ValueError(
                "Locations JSON must be an array of location objects")

        console.print(Panel(f"[bold cyan]Route Optimization[/bold cyan]\n" +
                            f"Locations: {len(locations_data)}\n" +
                            f"Vehicles: {vehicles}\n" +
                            f"Max Stops per Vehicle: {max_stops_per_vehicle or 'unlimited'}\n" +
                            f"Optimize For: {optimize_for}",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task("[cyan]Optimizing route...", total=None)
            api_body = {
                "locations": locations_data,
                "num_vehicles": vehicles,
                "optimize_for": optimize_for
            }
            if max_stops_per_vehicle is not None:
                api_body["max_stops_per_vehicle"] = max_stops_per_vehicle

            result = _api_call(
                "POST",
                "/api/v1/logistics/route",
                api_body
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Route Optimization")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Route optimization failed: {e}")
        raise typer.Exit(1)


@logistics_app.command()
def forecast(
    history: Path = typer.Option(..., "--history",
                                 help="JSON file with historical demand data"),
    horizon_periods: int = typer.Option(
        12, "--horizon", help="Forecast horizon in periods"),
):
    """Generate demand forecasts."""
    try:
        # Validate and load history
        history_data = _validate_json_file(
            history, expected_keys=["period", "value"])

        if not isinstance(history_data, list):
            raise ValueError("History JSON must be an array of demand points")

        console.print(Panel(f"[bold cyan]Demand Forecasting[/bold cyan]\n" +
                            f"History Points: {len(history_data)}\n" +
                            f"Horizon: {horizon_periods} periods",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Generating forecast...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/logistics/forecast",
                {
                    "history": history_data,
                    "horizon_periods": horizon_periods
                }
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Forecast Results")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Forecast failed: {e}")
        raise typer.Exit(1)

# ── Finance Module Commands ────────────────────────────────────────────────────


@finance_app.command()
def capabilities():
    """Show finance module capabilities."""
    try:
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Fetching capabilities...", total=None)
            result = _api_call("GET", "/api/v1/finance/capabilities")
            progress.update(task, completed=True)

        _print_capabilities(result)

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Finance capabilities fetch failed: {e}")
        raise typer.Exit(1)


@finance_app.command()
def fraud(
    transactions: Path = typer.Option(..., "--transactions",
                                      help="JSON file with transaction data"),
):
    """Detect fraudulent transactions."""
    try:
        # Validate and load transactions
        transactions_data = _validate_json_file(
            transactions, expected_keys=["tx_id", "amount"])

        if not isinstance(transactions_data, list):
            raise ValueError(
                "Transactions JSON must be an array of transaction objects")

        console.print(Panel(f"[bold cyan]Fraud Detection[/bold cyan]\n" +
                            f"Transactions: {len(transactions_data)}",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task("[cyan]Detecting fraud...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/finance/fraud",
                {"transactions": transactions_data}
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Fraud Detection")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Fraud detection failed: {e}")
        raise typer.Exit(1)


@finance_app.command()
def portfolio(
    assets: Path = typer.Option(..., "--assets",
                                help="JSON file with asset data"),
    risk_tolerance: float = typer.Option(
        0.05, "--risk", help="Risk tolerance (0.0-1.0)"),
):
    """Optimize investment portfolio."""
    try:
        # Validate and load assets
        assets_data = _validate_json_file(
            assets, expected_keys=["symbol", "expected_return_pct"])

        if not isinstance(assets_data, list):
            raise ValueError("Assets JSON must be an array of asset objects")

        console.print(Panel(f"[bold cyan]Portfolio Optimization[/bold cyan]\n" +
                            f"Assets: {len(assets_data)}\n" +
                            f"Risk Tolerance: {risk_tolerance}",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Optimizing portfolio...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/finance/portfolio",
                {
                    "assets": assets_data,
                    "risk_tolerance": risk_tolerance
                }
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Portfolio Optimization")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Portfolio optimization failed: {e}")
        raise typer.Exit(1)

# ── Government Module Commands ─────────────────────────────────────────────────


@government_app.command()
def capabilities():
    """Show government module capabilities."""
    try:
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Fetching capabilities...", total=None)
            result = _api_call("GET", "/api/v1/government/capabilities")
            progress.update(task, completed=True)

        _print_capabilities(result)

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Government capabilities fetch failed: {e}")
        raise typer.Exit(1)


@government_app.command()
def budget(
    departments: Path = typer.Option(..., "--departments",
                                     help="JSON file with department budget data"),
):
    """Optimize public budget allocation."""
    try:
        # Validate and load departments
        departments_data = _validate_json_file(departments, expected_keys=[
                                               "department", "current_allocation"])

        if not isinstance(departments_data, list):
            raise ValueError(
                "Departments JSON must be an array of department objects")

        console.print(Panel(f"[bold cyan]Budget Allocation[/bold cyan]\n" +
                            f"Departments: {len(departments_data)}",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task("[cyan]Optimizing budget...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/government/budget",
                {"departments": departments_data}
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Budget Allocation")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Budget optimization failed: {e}")
        raise typer.Exit(1)


@government_app.command()
def emergency(
    incidents: Path = typer.Option(..., "--incidents",
                                   help="JSON file with incident data"),
    units: Path = typer.Option(..., "--units",
                               help="JSON file with emergency unit data"),
):
    """Optimize emergency response dispatch."""
    try:
        # Validate and load incidents and units
        incidents_data = _validate_json_file(
            incidents, expected_keys=["incident_id", "incident_type"])
        units_data = _validate_json_file(
            units, expected_keys=["unit_id", "unit_type"])

        if not isinstance(incidents_data, list):
            raise ValueError(
                "Incidents JSON must be an array of incident objects")
        if not isinstance(units_data, list):
            raise ValueError("Units JSON must be an array of unit objects")

        console.print(Panel(f"[bold cyan]Emergency Dispatch[/bold cyan]\n" +
                            f"Incidents: {len(incidents_data)}\n" +
                            f"Units: {len(units_data)}",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Dispatching emergency response...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/government/emergency",
                {
                    "incidents": incidents_data,
                    "units": units_data
                }
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Emergency Dispatch")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Emergency dispatch failed: {e}")
        raise typer.Exit(1)

# ── Defense Module Commands ───────────────────────────────────────────────────


@defense_app.command()
def capabilities():
    """Show defense module capabilities."""
    try:
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Fetching capabilities...", total=None)
            result = _api_call("GET", "/api/v1/defense/capabilities")
            progress.update(task, completed=True)

        _print_capabilities(result)

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Defense capabilities fetch failed: {e}")
        raise typer.Exit(1)


@defense_app.command()
def threat(
    events: Path = typer.Option(..., "--events",
                                help="JSON file with network event data"),
):
    """Detect network threats."""
    try:
        # Validate and load events
        events_data = _validate_json_file(
            events, expected_keys=["event_id", "source_ip"])

        if not isinstance(events_data, list):
            raise ValueError("Events JSON must be an array of event objects")

        console.print(Panel(f"[bold cyan]Threat Detection[/bold cyan]\n" +
                            f"Events: {len(events_data)}",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task("[cyan]Detecting threats...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/defense/threat",
                {"events": events_data}
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Threat Detection")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Threat detection failed: {e}")
        raise typer.Exit(1)


@defense_app.command()
def crypto(
    algorithms: str = typer.Argument(
        ..., help="Comma-separated algorithms to assess (e.g., RSA,AES,ECC)"),
):
    """Assess cryptographic algorithm resistance to quantum attacks."""
    try:
        alg_list = [alg.strip() for alg in algorithms.split(",")]

        console.print(Panel(f"[bold cyan]Cryptographic Assessment[/bold cyan]\n" +
                            f"Algorithms: {', '.join(alg_list)}",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Assessing cryptography...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/defense/crypto",
                {"algorithms": alg_list}
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Cryptographic Assessment")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Cryptography assessment failed: {e}")
        raise typer.Exit(1)

# ── Climate Module Commands ──────────────────────────────────────────────────


@climate_app.command()
def capabilities():
    """Show climate module capabilities."""
    try:
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Fetching capabilities...", total=None)
            result = _api_call("GET", "/api/v1/climate/capabilities")
            progress.update(task, completed=True)

        _print_capabilities(result)

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Climate capabilities fetch failed: {e}")
        raise typer.Exit(1)


@climate_app.command()
def predict(
    region: str = typer.Argument(
        ..., help="Geographic region (e.g., gulf_stream, caribbean, bay_of_bengal)"),
    horizon_hours: int = typer.Option(
        72, "--horizon", help="Prediction horizon in hours (1-168)"),
    disaster_types: str = typer.Option(
        "hurricane,flood,wildfire", "--disasters", help="Comma-separated disaster types"),
    resolution_km: float = typer.Option(
        5.0, "--resolution", help="Spatial resolution in kilometers"),
    confidence_threshold: float = typer.Option(
        0.97, "--confidence", help="Confidence threshold (0.0-1.0)"),
):
    """Run climate prediction and early warning assessment."""
    try:
        # Validate parameters
        if horizon_hours < 1 or horizon_hours > 168:
            console.print(
                f"[bold red]✗ Error:[/bold red] horizon_hours must be between 1 and 168 (got {horizon_hours})")
            raise typer.Exit(1)

        if confidence_threshold < 0.0 or confidence_threshold > 1.0:
            console.print(
                f"[bold red]✗ Error:[/bold red] confidence_threshold must be between 0.0 and 1.0 (got {confidence_threshold})")
            raise typer.Exit(1)

        # Parse disaster types
        disaster_list = [d.strip() for d in disaster_types.split(",")]

        console.print(Panel(f"[bold cyan]Climate Prediction & Early Warning[/bold cyan]\n" +
                            f"Region: {region}\n" +
                            f"Horizon: {horizon_hours} hours\n" +
                            f"Disaster Types: {', '.join(disaster_list)}\n" +
                            f"Resolution: {resolution_km} km\n" +
                            f"Confidence: {confidence_threshold}",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task("[cyan]Running prediction...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/climate/predict",
                {
                    "region": region,
                    "horizon_hours": horizon_hours,
                    "disaster_types": disaster_list,
                    "resolution_km": resolution_km,
                    "confidence_threshold": confidence_threshold
                }
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Prediction Results")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Climate prediction failed: {e}")
        raise typer.Exit(1)


@climate_app.command()
def ocean_turbulence(
    coordinates: str = typer.Argument(
        ..., help="Ocean coordinates as 'lat,lon' (e.g., '25.5,-70.3')"),
    depth_m: float = typer.Option(
        100.0, "--depth", help="Ocean depth in meters"),
    time_window_hours: int = typer.Option(
        24, "--window", help="Time window in hours"),
):
    """Analyze ocean turbulence for maritime safety and climate modeling."""
    try:
        # Parse coordinates
        try:
            lat, lon = [float(x.strip()) for x in coordinates.split(",")]
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("Coordinates out of range")
        except ValueError:
            console.print(
                f"[bold red]✗ Error:[/bold red] Invalid coordinates format. Use 'lat,lon' (e.g., '25.5,-70.3')")
            raise typer.Exit(1)

        console.print(Panel(f"[bold cyan]Ocean Turbulence Analysis[/bold cyan]\n" +
                            f"Coordinates: {lat:.4f}°, {lon:.4f}°\n" +
                            f"Depth: {depth_m}m\n" +
                            f"Time Window: {time_window_hours} hours",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Analyzing turbulence...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/climate/ocean-turbulence",
                {
                    "coordinates": {"latitude": lat, "longitude": lon},
                    "depth_m": depth_m,
                    "time_window_hours": time_window_hours
                }
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Turbulence Analysis Results")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Ocean turbulence analysis failed: {e}")
        raise typer.Exit(1)


@climate_app.command()
def urban_heat(
    city_coordinates: str = typer.Argument(
        ..., help="City coordinates as 'lat,lon' (e.g., '40.7128,-74.0060')"),
    city_area_km2: float = typer.Option(
        100.0, "--area", help="City area in square kilometers"),
    building_density: float = typer.Option(
        0.6, "--density", help="Building density (0.0-1.0)"),
    vegetation_fraction: float = typer.Option(
        0.25, "--vegetation", help="Vegetation fraction (0.0-1.0)"),
):
    """Model urban heat island effect and propose mitigation strategies."""
    try:
        # Parse coordinates
        try:
            lat, lon = [float(x.strip()) for x in city_coordinates.split(",")]
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("Coordinates out of range")
        except ValueError:
            console.print(
                f"[bold red]✗ Error:[/bold red] Invalid coordinates format. Use 'lat,lon' (e.g., '40.7128,-74.0060')")
            raise typer.Exit(1)

        # Validate fractions
        if not (0.0 <= building_density <= 1.0):
            console.print(
                f"[bold red]✗ Error:[/bold red] building_density must be between 0.0 and 1.0")
            raise typer.Exit(1)

        if not (0.0 <= vegetation_fraction <= 1.0):
            console.print(
                f"[bold red]✗ Error:[/bold red] vegetation_fraction must be between 0.0 and 1.0")
            raise typer.Exit(1)

        console.print(Panel(f"[bold cyan]Urban Heat Island Analysis[/bold cyan]\n" +
                            f"City: {lat:.4f}°, {lon:.4f}°\n" +
                            f"Area: {city_area_km2} km²\n" +
                            f"Building Density: {building_density*100:.0f}%\n" +
                            f"Vegetation: {vegetation_fraction*100:.0f}%",
                            border_style="cyan"))

        # Make API call
        t0 = time.time()
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            task = progress.add_task(
                "[cyan]Modeling heat island...", total=None)
            result = _api_call(
                "POST",
                "/api/v1/climate/urban-heat",
                {
                    "city_coordinates": {"latitude": lat, "longitude": lon},
                    "city_area_km2": city_area_km2,
                    "building_density": building_density,
                    "vegetation_fraction": vegetation_fraction
                }
            )
            progress.update(task, completed=True)

        elapsed = time.time() - t0

        console.print(
            f"\n[green]✓ Completed in {_format_duration(elapsed)}[/green]")
        _print_result(result, "Urban Heat Analysis Results")

    except Exception as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        logger.error(f"Urban heat analysis failed: {e}")
        raise typer.Exit(1)

# ── Main entry point ──────────────────────────────────────────────────────────


@app.callback()
def main(
    ctx: typer.Context,
    verbose: bool = typer.Option(
        False, "--verbose", help="Enable verbose output"),
    config: Optional[Path] = typer.Option(
        None, "--config", help="Configuration file path"),
):
    """A.B.S.O.L.U.T.E. Industrial Module CLI Utility"""
    if config and config.exists():
        try:
            config_data = json.loads(config.read_text())
            CONFIG.update(config_data)
        except Exception as e:
            console.print(
                "[bold red]✗ Error loading config:[/bold red] " + str(e))

    if ctx.invoked_subcommand is None:
        console.print(Panel(
            "[bold cyan]A.B.S.O.L.U.T.E. Industrial Module CLI Utility[/bold cyan]\n\n"
            "Quick start:\n"
            "  industrial pharma capabilities\n"
            "  industrial logistics route --locations locations.json\n"
            "  industrial finance fraud --transactions transactions.json\n"
            "  industrial government budget --departments departments.json\n"
            "  industrial defense threat --events events.json\n"
            "  industrial climate predict gulf_stream --horizon 72\n\n"
            "Available modules: pharma, logistics, finance, government, defense, climate\n\n"
            f"Configuration: API={CONFIG['api_base_url']}, License={CONFIG['license_key'][:10]}...",
            border_style="cyan",
        ))
        raise typer.Exit()


if __name__ == "__main__":
    app()
