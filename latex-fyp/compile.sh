#!/bin/bash
# LaTeX Compilation Script for GeoVision FYP Report

echo "=========================================="
echo "GeoVision LaTeX Report Compilation"
echo "=========================================="
echo ""

# Check if pdflatex is available
if ! command -v pdflatex &> /dev/null; then
    echo "❌ ERROR: pdflatex not found!"
    echo ""
    echo "Please install LaTeX:"
    echo "  Ubuntu/Debian: sudo apt-get install texlive-full"
    echo "  macOS: brew install --cask mactex"
    echo "  Or use Overleaf: https://www.overleaf.com"
    exit 1
fi

echo "✅ pdflatex found"
echo ""

# Step 1: First compilation
echo "Step 1/4: First compilation..."
pdflatex -interaction=nonstopmode main.tex > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "✅ First compilation successful"
else
    echo "❌ First compilation failed - check main.log"
    exit 1
fi

# Step 2: Bibliography
echo "Step 2/4: Generating bibliography..."
bibtex main > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "✅ Bibliography generated"
else
    echo "⚠️  Bibliography generation had issues - check main.blg"
fi

# Step 3: Second compilation
echo "Step 3/4: Second compilation (with references)..."
pdflatex -interaction=nonstopmode main.tex > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "✅ Second compilation successful"
else
    echo "❌ Second compilation failed"
    exit 1
fi

# Step 4: Third compilation
echo "Step 4/4: Final compilation..."
pdflatex -interaction=nonstopmode main.tex > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "✅ Final compilation successful"
else
    echo "❌ Final compilation failed"
    exit 1
fi

echo ""
echo "=========================================="
if [ -f main.pdf ]; then
    echo "✅ SUCCESS: main.pdf generated!"
    echo "   File size: $(du -h main.pdf | cut -f1)"
    echo "   Location: $(pwd)/main.pdf"
else
    echo "❌ ERROR: PDF not generated"
    exit 1
fi
echo "=========================================="
