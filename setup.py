from setuptools import setup, find_packages

setup(
    name="astrix-ai",
    version="1.0.0",
    description="Astrix AI - Local-First AST & Compiler-Backed Deterministic Code Engine",
    author="Astrix AI Team",
    packages=find_packages(),
    python_requires=">=3.8",
    install_requires=[
        "requests>=2.28.0",
        "pyodbc>=5.0.0",
    ],
    entry_points={
        "console_scripts": [
            "astrix=astrix.cli.main:main",
            "astrix-check=astrix.cli.main:run_check_cmd",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Topic :: Software Development :: Compilers",
        "Topic :: Software Development :: Quality Assurance",
    ],
)
