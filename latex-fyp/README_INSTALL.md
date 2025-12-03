# Installation & Compilation Guide

## Quick Install & Compile

### Step 1: Install LaTeX

Run this command (requires sudo password):

```bash
cd /home/taha/Code/FYP/geovison/latex-fyp
sudo bash install_latex.sh
```

**OR** install manually:

```bash
sudo apt-get update
sudo apt-get install -y texlive-latex-base texlive-latex-extra texlive-bibtex-extra texlive-fonts-recommended
```

**OR** install full distribution (recommended, ~3GB):

```bash
sudo apt-get install -y texlive-full
```

### Step 2: Compile the Document

After installation:

```bash
cd /home/taha/Code/FYP/geovison/latex-fyp
./INSTALL_AND_COMPILE.sh
```

The PDF will be generated as `main.pdf`

## Alternative: Use Overleaf (No Installation)

1. Go to https://www.overleaf.com
2. Sign up/login (free)
3. Click "New Project" → "Upload Project"
4. Create a ZIP of the latex-fyp folder:
   ```bash
   cd /home/taha/Code/FYP/geovison
   zip -r latex-fyp.zip latex-fyp/
   ```
5. Upload the ZIP to Overleaf
6. Click "Compile"
7. Download the PDF

## What's Included

✅ All 6 chapters (2146 lines)  
✅ All 8 diagrams  
✅ Bibliography (15 references)  
✅ Code listings  
✅ Algorithms  
✅ All CLO requirements met  

## Troubleshooting

### Missing tikz-uml.sty
The script will try to download it automatically. If it fails:
- Download from: https://ctan.org/pkg/tikz-uml
- Place in latex-fyp directory

### Compilation Errors
Check `compile.log` for detailed error messages.

### Large Installation Size
- Minimal install: ~500MB
- Full install: ~3GB (recommended for all features)

