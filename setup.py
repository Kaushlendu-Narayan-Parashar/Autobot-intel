"""
Setup script for initializing the project.
Run once after cloning to set up all necessary components.
"""

import os
import subprocess
from pathlib import Path


def setup_project():
    """Initialize the project."""
    print("🚀 Setting up AI Web Agent project...")
    
    # Create directories
    directories = [
        "data/outputs",
        "data/screenshots",
        "logs",
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
        print(f"✓ Created directory: {directory}")
    
    # Check Python version
    import sys
    if sys.version_info < (3, 8):
        print("❌ Python 3.8+ required")
        return False
    
    print(f"✓ Python {sys.version_info.major}.{sys.version_info.minor}")
    
    # Install dependencies
    print("\n📦 Installing dependencies...")
    try:
        subprocess.run(
            ["pip", "install", "-r", "requirements.txt"],
            check=True,
            capture_output=True
        )
        print("✓ Dependencies installed")
    except subprocess.CalledProcessError:
        print("❌ Failed to install dependencies")
        return False
    
    # Install Playwright browsers
    print("\n🌐 Installing Playwright browsers...")
    try:
        subprocess.run(
            ["playwright", "install", "chromium"],
            check=True,
            capture_output=True
        )
        print("✓ Playwright browsers installed")
    except subprocess.CalledProcessError:
        print("⚠️  Playwright browser installation had issues")
    
    # Check for .env file
    if not Path(".env").exists():
        print("\n⚙️  Creating .env from template...")
        if Path("env.example").exists():
            import shutil
            shutil.copy("env.example", ".env")
            print("✓ Created .env file - please configure your API key")
        else:
            print("⚠️  env.example not found")
    
    print("\n✅ Setup complete!")
    print("\nNext steps:")
    print("1. Edit .env file and add your OpenAI API key")
    print("2. Run: python run.py --task 'your task' --url 'https://example.com'")
    print("3. Or start the API: python run.py serve")
    
    return True


if __name__ == "__main__":
    setup_project()
