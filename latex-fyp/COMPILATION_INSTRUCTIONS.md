# LaTeX Compilation Instructions

## Quick Start

The LaTeX document is ready to compile. Follow these steps:

### Option 1: Install LaTeX Locally (Recommended)

#### Ubuntu/Debian:
```bash
sudo apt-get update
sudo apt-get install texlive-full texlive-latex-extra texlive-bibtex-extra
```

#### macOS (using Homebrew):
```bash
brew install --cask mactex
```

#### Windows:
Download and install MiKTeX from: https://miktex.org/download

### Option 2: Use Online LaTeX Compiler

1. **Overleaf** (Recommended):
   - Go to https://www.overleaf.com
   - Create a new project
   - Upload all files from `latex-fyp/` directory
   - Click "Compile"

2. **ShareLaTeX**: Similar to Overleaf

### Option 3: Docker (if available)

```bash
docker run --rm -v $(pwd):/workdir texlive/texlive:latest pdflatex main.tex
```

## Compilation Steps

Once LaTeX is installed, run these commands in the `latex-fyp/` directory:

```bash
# Step 1: First compilation
pdflatex main.tex

# Step 2: Generate bibliography
bibtex main

# Step 3: Second compilation (includes references)
pdflatex main.tex

# Step 4: Third compilation (finalizes cross-references)
pdflatex main.tex
```

Or use a Makefile (if you create one):

```bash
make
```

## Expected Output

After successful compilation, you should see:
- `main.pdf` - The final PDF document
- `main.aux` - Auxiliary file
- `main.bbl` - Bibliography file
- `main.blg` - Bibliography log
- `main.log` - Compilation log
- `main.toc` - Table of contents
- `main.lof` - List of figures
- `main.lot` - List of tables

## Troubleshooting

### Missing tikz-uml.sty
If you get an error about missing `tikz-uml.sty`:
- Download from: https://ctan.org/pkg/tikz-uml
- Place in same directory as `main.tex`
- Or install via package manager

### Missing FAST Logo
The logo file should be at:
- `ThesisFigs/FASTLogo.jpg` (for title page)
- `figures/FASTLogo.jpg` (backup)

### Bibliography Issues
Make sure `references.bib` is in the same directory as `main.tex`

### Figure Not Found
All figures should be in `figures/` directory:
- arch_diag.png
- architecture_diagram.png
- component_diagram.png
- erd.png
- latest_updated_arch_diag.png
- sequence_diagram.png
- usecase_diagram.png

## Validation Checklist

Before compilation, verify:
- ✅ All `.tex` files present in `chapters/`
- ✅ `main.tex` includes all chapters
- ✅ `references.bib` has entries
- ✅ `fast-nuces-bs.cls` present
- ✅ All figures in `figures/` directory
- ✅ `ThesisFigs/FASTLogo.jpg` present

## Quick Validation Script

Run this to check file structure:

```bash
cd latex-fyp
echo "Checking files..."
[ -f main.tex ] && echo "✅ main.tex" || echo "❌ main.tex missing"
[ -f references.bib ] && echo "✅ references.bib" || echo "❌ references.bib missing"
[ -f fast-nuces-bs.cls ] && echo "✅ fast-nuces-bs.cls" || echo "❌ fast-nuces-bs.cls missing"
[ -d chapters ] && echo "✅ chapters/ directory" || echo "❌ chapters/ missing"
[ -d figures ] && echo "✅ figures/ directory" || echo "❌ figures/ missing"
echo "Checking chapters..."
ls chapters/*.tex | wc -l | xargs echo "Chapter files:"
echo "Checking figures..."
ls figures/*.png figures/*.jpg 2>/dev/null | wc -l | xargs echo "Figure files:"
```


