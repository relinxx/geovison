#!/bin/bash
# LaTeX Installation Script for GeoVision FYP Report
# Run with: sudo bash install_latex.sh

echo "=========================================="
echo "Installing LaTeX for GeoVision Report"
echo "=========================================="
echo ""

# Update package list
echo "Step 1: Updating package list..."
apt-get update -qq

# Install LaTeX base packages
echo "Step 2: Installing LaTeX packages..."
echo "This may take 10-15 minutes..."
apt-get install -y \
    texlive-latex-base \
    texlive-latex-extra \
    texlive-bibtex-extra \
    texlive-fonts-recommended \
    texlive-fonts-extra \
    texlive-latex-recommended \
    texlive-xetex \
    texlive-luatex \
    > /dev/null 2>&1

# Verify installation
if command -v pdflatex &> /dev/null; then
    echo ""
    echo "✅ LaTeX installed successfully!"
    pdflatex --version | head -1
    echo ""
    echo "Now you can compile the document:"
    echo "  cd /home/taha/Code/FYP/geovison/latex-fyp"
    echo "  ./INSTALL_AND_COMPILE.sh"
else
    echo ""
    echo "⚠️  Installation completed but pdflatex not found in PATH"
    echo "   You may need to install texlive-full:"
    echo "   sudo apt-get install -y texlive-full"
fi

echo ""
echo "=========================================="


