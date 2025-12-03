#!/bin/bash
# Installation and Compilation Script for GeoVision LaTeX Report

echo "=========================================="
echo "GeoVision LaTeX Report - Install & Compile"
echo "=========================================="
echo ""

# Check if pdflatex exists
if command -v pdflatex &> /dev/null; then
    echo "✅ LaTeX is already installed!"
    pdflatex --version | head -1
    echo ""
else
    echo "⚠️  LaTeX is not installed."
    echo ""
    echo "To install LaTeX, run these commands:"
    echo "  sudo apt-get update"
    echo "  sudo apt-get install -y texlive-latex-base texlive-latex-extra texlive-bibtex-extra"
    echo ""
    echo "Or install the full distribution:"
    echo "  sudo apt-get install -y texlive-full"
    echo ""
    echo "After installation, run this script again to compile."
    echo ""
    echo "Alternatively, use Overleaf (no installation needed):"
    echo "  https://www.overleaf.com"
    exit 1
fi

# Check for tikz-uml
if [ ! -f tikz-uml.sty ]; then
    echo "⚠️  tikz-uml.sty not found in current directory"
    echo "   Downloading from CTAN..."
    wget -q https://mirror.ctan.org/graphics/pgf/contrib/tikz-uml/tikz-uml.sty 2>/dev/null || echo "   Download failed - will try without it"
fi

# Compilation steps
echo "Starting compilation..."
echo ""

# Step 1: First compilation
echo "Step 1/4: First compilation..."
pdflatex -interaction=nonstopmode main.tex > compile.log 2>&1
if [ $? -eq 0 ]; then
    echo "✅ First compilation successful"
else
    echo "❌ First compilation failed"
    echo "   Check compile.log for details"
    tail -20 compile.log
    exit 1
fi

# Step 2: Bibliography
echo "Step 2/4: Generating bibliography..."
bibtex main >> compile.log 2>&1
if [ $? -eq 0 ]; then
    echo "✅ Bibliography generated"
else
    echo "⚠️  Bibliography generation had issues"
fi

# Step 3: Second compilation
echo "Step 3/4: Second compilation (with references)..."
pdflatex -interaction=nonstopmode main.tex >> compile.log 2>&1
if [ $? -eq 0 ]; then
    echo "✅ Second compilation successful"
else
    echo "❌ Second compilation failed"
    tail -20 compile.log
    exit 1
fi

# Step 4: Third compilation
echo "Step 4/4: Final compilation..."
pdflatex -interaction=nonstopmode main.tex >> compile.log 2>&1
if [ $? -eq 0 ]; then
    echo "✅ Final compilation successful"
else
    echo "❌ Final compilation failed"
    tail -20 compile.log
    exit 1
fi

echo ""
echo "=========================================="
if [ -f main.pdf ]; then
    PDF_SIZE=$(du -h main.pdf | cut -f1)
    PDF_PAGES=$(pdfinfo main.pdf 2>/dev/null | grep Pages | awk '{print $2}' || echo "unknown")
    echo "✅ SUCCESS: main.pdf generated!"
    echo "   File: $(pwd)/main.pdf"
    echo "   Size: $PDF_SIZE"
    echo "   Pages: $PDF_PAGES"
    echo ""
    echo "📄 Open with:"
    echo "   xdg-open main.pdf"
    echo "   or"
    echo "   evince main.pdf"
else
    echo "❌ ERROR: PDF not generated"
    echo "   Check compile.log for errors"
    exit 1
fi
echo "=========================================="
