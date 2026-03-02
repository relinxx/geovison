# Backend Setup with venv

## Setup Instructions

### 1. Create Virtual Environment

```cmd
cd backend
python -m venv venv
```

### 2. Activate Virtual Environment

```cmd
venv\Scripts\activate
```

### 3. Install Dependencies

```cmd
pip install -r requirements.txt
```

### 4. Setup Agent Environments (Optional)

If you need to work with specific agents:

#### Zoning Agent
```cmd
cd agent\zoning_agent
pip install -r requirements.txt
```

#### Environment Agent
```cmd
cd agent\environment_agent
pip install -r requirements.txt
```

### 5. Deactivate Virtual Environment

When you're done working:

```cmd
deactivate
```

## Notes

- The virtual environment folder `venv` is gitignored
- Always activate the virtual environment before running the application
- To update dependencies, modify `requirements.txt` and run `pip install -r requirements.txt` again
