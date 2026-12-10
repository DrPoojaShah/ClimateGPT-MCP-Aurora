from setuptools import setup, find_packages
import os

# Read the contents of README file
this_directory = os.path.abspath(os.path.dirname(__file__))
with open(os.path.join(this_directory, "README.md"), encoding="utf-8") as f:
    long_description = f.read()

# Read requirements from requirements.txt
with open(os.path.join(this_directory, "requirements.txt"), encoding="utf-8") as f:
    requirements = [
        line.strip() for line in f if line.strip() and not line.startswith("#")
    ]

setup(
    name="team-aurora-climategpt-mcp",
    version="1.0.0",
    author="Team Aurora (GMU DAEN 690)",
    description="Team Aurora: ClimateGPT MCP data integration (Global Solar Atlas and NASA POWER tools)",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora",
    project_urls={
        "Bug Tracker": "https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/issues",
        "Source Code": "https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora",
    },
    # Import path is src.<package> (for example src.mcp.server), so the top-level
    # package is src. Mapping src/ to the root would install a top-level "mcp"
    # that shadows the MCP SDK.
    packages=find_packages(include=["src", "src.*"]),
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: Education",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "License :: OSI Approved :: Apache Software License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.12",
        "Operating System :: POSIX :: Linux",
        "Operating System :: MacOS",
    ],
    python_requires=">=3.12",
    install_requires=requirements,
    extras_require={
        # Same pinned QA tools as the VM CI runner (requirements-dev.txt).
        "dev": [
            line.strip()
            for line in open(
                os.path.join(this_directory, "scripts", "ci", "tools.txt"),
                encoding="utf-8",
            )
            if line.strip() and not line.startswith("#")
        ],
    },
    include_package_data=True,
    zip_safe=False,
)
