# GeoVision Final Year Project Report - LaTeX

This directory contains the complete LaTeX source code for the GeoVision Final Year Project report.

## Structure

```
latex-fyp/
├── main.tex              # Main LaTeX document
├── references.bib        # Bibliography references
├── fast-nuces-bs.cls     # FAST-NUCES thesis class file
├── chapters/             # Chapter source files
│   ├── chapter1.tex     # Introduction
│   ├── chapter2.tex     # Review of Literature
│   ├── chapter3.tex     # Project Vision
│   ├── chapter4.tex     # Software Requirements Specifications
│   ├── chapter5.tex     # Iteration Plan
│   └── chapter6.tex     # Iteration 1 (Design & Implementation)
├── figures/              # All diagrams and figures
│   ├── arch_diag.png
│   ├── architecture_diagram.png
│   ├── component_diagram.png
│   ├── erd.png
│   ├── latest_updated_arch_diag.png
│   ├── sequence_diagram.png
│   └── usecase_diagram.png
└── ThesisFigs/           # Additional figures (logo, etc.)
    └── FASTLogo.jpg
```

## Compilation

### Prerequisites

- LaTeX distribution (TeX Live, MiKTeX, or MacTeX)
- Required packages:
  - `fast-nuces-bs.cls` (included)
  - `tikz-uml.sty` (for UML diagrams)
  - Standard packages: `graphicx`, `float`, `hyperref`, `geometry`, `algorithm`, `algorithmic`, `listings`, etc.

### Compilation Steps

1. **First compilation** (generates auxiliary files):
   ```bash
   pdflatex main.tex
   ```

2. **Generate bibliography**:
   ```bash
   bibtex main
   ```

3. **Second compilation** (includes references):
   ```bash
   pdflatex main.tex
   ```

4. **Third compilation** (finalizes cross-references):
   ```bash
   pdflatex main.tex
   ```

### Using Makefile (if available)

```bash
make
```

Or manually:
```bash
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

## Table of Contents

The report follows this structure:

1. **Introduction**
   - Purpose of Investigation
   - Problem Statement
   - Background and Context
   - Thesis and General Approach
   - Criteria for Success

2. **Review of Literature**
   - AI-Powered GIS Systems
   - Machine Learning for Environmental Risk Assessment
   - Retrieval-Augmented Generation (RAG)
   - Web-Based GIS Platforms
   - Urban Planning Decision Support Systems

3. **Project Vision**
   - Problem Statement
   - Business Opportunity
   - Objectives
   - Project Scope
   - Constraints
   - Stakeholders Description

4. **Software Requirements Specifications**
   - List of Features
   - Functional Requirements
   - Quality Attributes
   - Non-Functional Requirements
   - Use Cases / Use Case Diagram
   - Sequence Diagram
   - Test Plan
   - Software Development Plan
   - Wireframes
   - UI Screens

5. **Iteration Plan**
   - Phase Breakdown
   - Risk Management
   - Scheduling and Planning
   - Team Distribution
   - Weekly Meeting Logs
   - Individual Contributions

6. **Iteration 1**
   - Domain Model / Class Diagram
   - Component Diagram
   - Layer Diagram
   - Structure Chart
   - Flow Diagram
   - Data Flow Diagram (DFD)
   - Data Dictionary
   - Activity Diagram
   - Network Automata / State Machine
   - Call Graph / Sequence Diagram
   - Interaction Overview Diagram
   - Schema Design / ER Diagram
   - Data Structure Design
   - Algorithm Design
   - Development Phase
   - Unit Test
   - Test Suites
   - Maintainable Phase (CI/CD, Deployment)
   - Project Demo
   - Technical Issues and Resolutions
   - Efficiency and Performance

## Diagrams Included

All diagrams are in the `figures/` directory:

- **Use Case Diagram** (`usecase_diagram.png`) - Chapter 4
- **Sequence Diagram** (`sequence_diagram.png`) - Chapters 4 & 6
- **Component Diagram** (`component_diagram.png`) - Chapter 6
- **Architecture Diagram** (`architecture_diagram.png`) - Chapter 6
- **ER Diagram** (`erd.png`) - Chapter 6
- **Flow Diagrams** (`arch_diag.png`, `latest_updated_arch_diag.png`) - Chapter 6

## CLO Requirements Coverage

- **CLO2**: All analysis diagrams, design diagrams, DB schema, algorithms, data structures, coding conventions ✓
- **CLO3**: Project demo section, technical issues + resolutions, efficiency & prototype description ✓
- **CLO4**: Gantt chart, risk management, scheduling, planning, forecasting ✓
- **CLO5**: Team distribution, weekly meeting logs, individual contributions ✓

## Notes

- Some diagrams may show as "[TODO: Insert ...]" placeholders where actual screenshots/wireframes are needed
- All code listings use syntax highlighting via the `listings` package
- Algorithms use the `algorithm` and `algorithmic` packages
- All figures are referenced with proper captions and labels

## Troubleshooting

### Missing tikz-uml.sty
If you get an error about missing `tikz-uml.sty`, you may need to:
1. Download it from CTAN
2. Place it in the same directory as `main.tex`
3. Or install via your LaTeX package manager

### Bibliography not showing
Make sure to run `bibtex main` between pdflatex compilations.

### Figures not found
Ensure all PNG files are in the `figures/` directory and paths in `.tex` files are correct.

## Authors

- Syed Muhammad Rehan (22P-9145)
- Muhammad Taha Nafis (22P-9299)
- Yousaf Maaz (22P-9349)

## Supervisor

Mr. Fazl-e-Basit

## Institution

FAST-NUCES Peshawar
Department of Computer Science
Session: 2022-2026


