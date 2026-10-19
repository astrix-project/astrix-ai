from setuptools import setup, find_packages

setup(
    name="astrix-code",
    version="1.1.0",
    description="Astrix Code - Local-First AST & Compiler-Backed Deterministic AI Code Engine (Supported by NVIDIA Inception)",
    author="Astrix AI Team",
    author_email="info@astrix.com.tr",
    packages=find_packages(
        include=["astrix", "astrix.*"],
        exclude=["astrix.public*", "astrix.src*", "astrix.storage*", "astrix.vendor*"]
    ),
    python_requires=">=3.8",
    install_requires=[
        "requests>=2.28.0",
        "rich>=13.0.0",
    ],
    extras_require={
        "database": ["pyodbc>=5.0.0"],
    },
    entry_points={
        "console_scripts": [
            "astrix=astrix.cli.main:main",
            "astrix-code=astrix.cli.main:main",
            "astrix-check=astrix.cli.main:run_check_cmd",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Topic :: Software Development :: Compilers",
        "Topic :: Software Development :: Quality Assurance",
        "Topic :: Security",
    ],
)
