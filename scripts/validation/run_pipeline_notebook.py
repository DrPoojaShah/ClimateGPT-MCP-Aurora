"""Execute the Task78 delivery notebook using this Python environment."""

import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from jupyter_client import KernelManager


def main():
    root = Path(__file__).resolve().parents[2]
    path = root / "notebooks/03_gsa_quality_validation.ipynb"
    notebook = nbformat.read(path, as_version=4)
    manager = KernelManager(kernel_name="python3")
    manager.kernel_spec.argv = [
        sys.executable,
        "-m",
        "ipykernel_launcher",
        "-f",
        "{connection_file}",
    ]
    NotebookClient(
        notebook, km=manager, timeout=180, resources={"metadata": {"path": str(root)}}
    ).execute()
    nbformat.write(notebook, path)
    print(f"Executed {path.relative_to(root)}")


if __name__ == "__main__":
    main()
