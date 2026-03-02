# Python Interpreter Setup Guide

## Quick Setup for VS Code/Cursor

### Method 1: Using Command Palette (Easiest)

1. Press `Ctrl+Shift+P` (or `Cmd+Shift+P` on Mac)
2. Type: `Python: Select Interpreter`
3. Choose from the list or enter the path manually

### Method 2: Using Bottom Status Bar

1. Click on the Python version in the bottom-right status bar
2. Select the interpreter from the list

## Poetry Virtual Environment Paths

### Backend (Main)
```
/home/taha/.cache/pypoetry/virtualenvs/geovison-backend-MdJJRJQ9-py3.12/bin/python
```

### Environment Agent
```
/home/taha/.cache/pypoetry/virtualenvs/environment-agent-CddWQNWX-py3.12/bin/python
```

### Zoning Agent
```
/home/taha/.cache/pypoetry/virtualenvs/zoning-agent-tcX3j23u-py3.12/bin/python
```

## Automatic Detection

The workspace settings (`.vscode/settings.json`) are configured to use the backend interpreter by default. 

For workspace-specific interpreters:

### For Backend Files
- Open any file in `backend/` directory
- VS Code should auto-detect the Poetry environment
- If not, manually select using Command Palette

### For Agent-Specific Files
When working in:
- `backend/agent/environment_agent/` → Use environment-agent interpreter
- `backend/agent/zoning_agent/` → Use zoning-agent interpreter
- `backend/` → Use geovison-backend interpreter

## Verify Current Interpreter

In VS Code/Cursor:
1. Open a Python file
2. Check the bottom-right status bar
3. It should show: `Python 3.12.x ('geovison-backend-MdJJRJQ9-py3.12': poetry)`

## Using Poetry to Get Interpreter Path

If you need to find the interpreter path for any project:

```bash
# Backend
cd backend && poetry env info --path

# Environment Agent
cd backend/agent/environment_agent && poetry env info --path

# Zoning Agent
cd backend/agent/zoning_agent && poetry env info --path
```

Then append `/bin/python` to the path shown.

## Manual Configuration

If automatic detection doesn't work, you can manually set it:

1. Open Command Palette (`Ctrl+Shift+P`)
2. Type: `Python: Select Interpreter`
3. Click `Enter interpreter path...`
4. Paste the full path (e.g., `/home/taha/.cache/pypoetry/virtualenvs/geovison-backend-MdJJRJQ9-py3.12/bin/python`)

## Troubleshooting

### Interpreter not detected?
- Make sure Poetry environments are installed: `poetry install`
- Check if virtualenv exists: `poetry env info`
- Reload VS Code window: `Ctrl+Shift+P` → `Developer: Reload Window`

### Wrong interpreter selected?
- VS Code remembers interpreter per workspace
- Use Command Palette to change it anytime
- The workspace settings file sets the default, but you can override per-workspace

