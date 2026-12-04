## Project Setup for Collaborators

### Prerequisites

- Python (install through Software Center)
- Git
- Visual Studio Code
- Access to the shared GitHub repository

### 1. Pull the latest project changes

Open the project folder in VS Code and use the CMD terminal.

```cmd
git checkout main
git pull origin main
```

### 2. Verify Python installation

```cmd
python --version
python -m pip --version
```

### 3. Create a virtual environment

```cmd
python -m venv .venv
```

### 4. Activate the virtual environment

```cmd
.venv\Scripts\activate.bat
```

Ensure that `(.venv)` appears at the beginning of the terminal prompt.

### 5. Install project dependencies

```cmd
python -m pip install -r requirements.txt
```
### SSL Certificate Configuration (Important)

Company laptops may encounter SSL certificate verification errors when connecting to external REST APIs due to corporate certificate or proxy configurations.

The project uses `truststore` to access the Windows certificate store while keeping SSL certificate verification enabled.

The library is included in `requirements.txt` and will be installed automatically when running:

```cmd
python -m pip install -r requirements.txt
```

If `truststore` is missing, install it manually with the virtual environment activated:

```cmd
python -m pip install truststore
```

The required configuration has already been added to `src/app.py`. No additional code changes are necessary.

Do not disable SSL certificate verification using `verify=False`. If certificate errors persist, contact IT support for the approved certificate configuration.


### 6. Configure environment variables

Create a local `.env` file using the provided `.env.example` file.

```cmd
copy .env.example .env
```

Fill in the required API credentials and instance URLs using the approved credential-sharing method.

Do not commit or push the `.env` file to GitHub.

### 7. Create the incident mapping file

If `data/incident-mapping.json` does not exist, create it with the following content:

```json
[]
```

Do not overwrite an existing mapping file.

### 8. Create your feature branch

```cmd
git checkout -b feature/your-feature-name
```

Assigned feature branches:

| Functionality | Branch Name |
|---|---|
| Create Incident | `feature/create-incident` |
| Update Comments | `feature/update-comments` |
| Update Comments + Attachment | `feature/comments-attachment` |
| Escalate Incident | `feature/escalate-incident` |
| Resolve Incident | `feature/resolve-incident` |

### 9. Start the application

Once the shared application code is implemented:

```cmd
python -m src.app
```

### 10. Commit and push your changes

```cmd
git status
git add .
git commit -m "Describe your changes"
git push -u origin feature/your-feature-name
```

Create a Pull Request on GitHub to merge your changes into `main`.

### Important Notes

- Always activate `.venv` before running the application or installing dependencies.
- Do not push credentials, virtual environments or runtime incident mapping data to GitHub.