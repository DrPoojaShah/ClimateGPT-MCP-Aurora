from setuptools import setup, find_packages
import os

# Read the contents of README file
this_directory = os.path.abspath(os.path.dirname(__file__))
with open(os.path.join(this_directory, 'README.md'), encoding='utf-8') as f:
    long_description = f.read()

# Read requirements from requirements.txt
with open(os.path.join(this_directory, 'requirements.txt'), encoding='utf-8') as f:
    requirements = [line.strip() for line in f if line.strip() and not line.startswith('#')]

setup(
    name='team-aurora-climategpt-mcp',
    version='0.1.0',
    author='Team Aurora (GMU DAEN 690)',
    description='Team Aurora: ClimateGPT MCP data integration (Global Solar Atlas and NASA POWER tools)',
    long_description=long_description,
    long_description_content_type='text/markdown',
    url='https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora',
    project_urls={
        'Bug Tracker': 'https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/issues',
        'Source Code': 'https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora',
    },
    packages=find_packages(where='src'),
    package_dir={'': 'src'},
    classifiers=[
        'Development Status :: 3 - Alpha',
        'Intended Audience :: Education',
        'Topic :: Software Development :: Libraries :: Python Modules',
        'License :: OSI Approved :: Apache Software License',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Programming Language :: Python :: 3.14',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.11',
    install_requires=requirements,
    extras_require={
        'dev': [
            'pytest>=7.4.0',
            'pytest-cov>=4.1.0',
            'black>=23.7.0',
            'flake8>=6.0.0',
            'pylint>=2.17.0',
            'sphinx>=7.0.0',
        ],
        'test': [
            'pytest>=7.4.0',
            'pytest-cov>=4.1.0',
            'pytest-mock>=3.11.0',
        ],
    },
    include_package_data=True,
    zip_safe=False,
)
