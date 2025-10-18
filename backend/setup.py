#!/usr/bin/env python
"""Quick setup script for the Vehicle Inventory System."""

import os
import sys
import subprocess
from pathlib import Path


def run_command(cmd, description):
    """Run a shell command with error handling."""
    print(f"\n{description}...")
    try:
        subprocess.run(cmd, shell=True, check=True)
        print(f"✓ {description} completed")
    except subprocess.CalledProcessError as e:
        print(f"✗ {description} failed: {e}")
        return False
    return True


def main():
    """Main setup function."""
    print("=" * 60)
    print("Vehicle Inventory System - Setup Script")
    print("=" * 60)

    # Check Python version
    if sys.version_info < (3, 9):
        print("Error: Python 3.9+ is required")
        sys.exit(1)

    backend_dir = Path(__file__).parent
    os.chdir(backend_dir)

    # Create virtual environment
    if not Path("venv").exists():
        if not run_command("python -m venv venv", "Creating virtual environment"):
            sys.exit(1)

    # Determine activation script based on OS
    if sys.platform == "win32":
        activate_cmd = "venv\\Scripts\\activate"
        pip_cmd = "venv\\Scripts\\pip"
    else:
        activate_cmd = "source venv/bin/activate"
        pip_cmd = "venv/bin/pip"

    # Install dependencies
    if not run_command(f"{pip_cmd} install -r requirements.txt", "Installing dependencies"):
        sys.exit(1)

    # Create .env file if it doesn't exist
    if not Path(".env").exists():
        print("\nCreating .env file from template...")
        if Path(".env.example").exists():
            with open(".env.example", "r") as src, open(".env", "w") as dst:
                dst.write(src.read())
            print("✓ Created .env file - Please update with your configuration")
        else:
            print("✗ .env.example not found")

    # Create logs directory
    Path("logs").mkdir(exist_ok=True)
    print("✓ Created logs directory")

    print("\n" + "=" * 60)
    print("Setup completed successfully!")
    print("=" * 60)
    print("\nNext steps:")
    print(f"1. Activate virtual environment: {activate_cmd}")
    print("2. Update .env file with your configuration")
    print("3. Create database: createdb vehicle_inventory")
    print("4. Run migrations: alembic upgrade head")
    print("5. Start server: uvicorn app.main:app --reload")
    print("\nAPI documentation will be available at: http://localhost:8000/api/docs")


if __name__ == "__main__":
    main()